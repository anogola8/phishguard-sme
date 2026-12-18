import pytest
from django.utils import timezone
from datetime import timedelta

from apps.campaigns.models import Campaign
from apps.organizations.models import Department, Employee
from apps.simulation.models import (
    CampaignMetricsSnapshot, DeliveryEvent, InteractionEvent, SimulationToken,
)
from apps.simulation import services as sim_services
from apps.templates_engine.models import EmailTemplate


@pytest.fixture
def approved_template(org, owner, category):
    return EmailTemplate.objects.create(
        organization=org, category=category, name="T1", slug="t1",
        subject="Action for {{first_name}}",
        sender_display_name="IT",
        body="Hi {{first_name}}, link: {{sim_link}}",
        difficulty=2, status=EmailTemplate.Status.APPROVED,
        current_version=1, created_by=owner,
    )


@pytest.fixture
def dept(org):
    return Department.objects.create(organization=org, name="Finance")


@pytest.fixture
def employees(org, dept):
    return [
        Employee.objects.create(organization=org, department=dept,
                                email=f"emp{i}@test.local",
                                first_name=f"Emp{i}")
        for i in range(3)
    ]


@pytest.fixture
def launched(owner, org, approved_template, dept, employees):
    """
    Returns a dict with:
      campaign     - the Campaign object (now running)
      tokens       - list of SimulationToken rows (hashed)
      raws         - list of raw tokens (in the same order as tokens)
      employees    - the Employee list
    """
    c = Campaign.objects.create(
        organization=org, template=approved_template, name="Sim 1",
        status=Campaign.Status.SCHEDULED,
        scheduled_start=timezone.now(),
        scheduled_end=timezone.now() + timedelta(days=1),
        created_by=owner,
    )
    c.target_departments.add(dept)
    campaign, issued = sim_services.launch_campaign(campaign=c, actor=owner)
    tokens = [row["token"] for row in issued]
    raws = [row["raw_token"] for row in issued]
    return {
        "campaign": campaign,
        "tokens": tokens,
        "raws": raws,
        "employees": employees,
    }


def test_launch_issues_tokens_and_deliveries(launched):
    campaign = launched["campaign"]
    tokens = SimulationToken.objects.filter(campaign=campaign)
    assert tokens.count() == len(launched["employees"])

    for t in tokens:
        assert t.token_hash and len(t.token_hash) == 64

    assert DeliveryEvent.objects.filter(token__campaign=campaign).count() == len(launched["employees"])

    campaign.refresh_from_db()
    assert campaign.status == "running"

    snap = CampaignMetricsSnapshot.objects.get(campaign=campaign)
    assert snap.recipients == len(launched["employees"])
    assert snap.deliveries_attempted == len(launched["employees"])


def test_token_is_single_use_and_expires(launched):
    t = launched["tokens"][0]
    assert t.is_usable()
    assert sim_services.consume_token(t) is True
    t.refresh_from_db()
    assert t.consumed_at is not None
    assert sim_services.consume_token(t) is False


def test_landing_page_records_events(owner_client, launched):
    raw = launched["raws"][0]
    token = launched["tokens"][0]
    r = owner_client.get(f"/sim/{raw}/")
    assert r.status_code == 200
    assert b"controlled simulation" in r.content.lower()
    token.refresh_from_db()
    assert token.consumed_at is not None
    assert InteractionEvent.objects.filter(token=token, type="landing_visit").exists()


def test_landing_page_invalid_token_404(owner_client):
    r = owner_client.get("/sim/not-a-real-token/")
    assert r.status_code == 404


def test_landing_page_expired_token_shows_banner(owner_client, launched):
    token = launched["tokens"][0]
    raw = launched["raws"][0]
    # force expiry
    token.expires_at = timezone.now() - timedelta(minutes=1)
    token.save(update_fields=["expires_at"])

    r = owner_client.get(f"/sim/{raw}/")
    assert r.status_code == 200
    assert b"expired" in r.content.lower()


def test_credential_prompt_never_collects_password(owner_client, launched):
    raw = launched["raws"][0]
    token = launched["tokens"][0]

    r = owner_client.get(f"/sim/{raw}/prompt/")
    assert r.status_code == 200
    html = r.content.decode("utf-8")
    assert "password" in html.lower()
    assert "disabled" in html.lower()
    assert InteractionEvent.objects.filter(
        token=token, type="credential_prompt_shown"
    ).exists()
    for e in InteractionEvent.objects.filter(token=token):
        assert "password" not in (e.metadata or {})


def test_kill_switch_invalidates_tokens(owner, launched):
    campaign = launched["campaign"]
    tokens_before = SimulationToken.objects.filter(
        campaign=campaign, consumed_at__isnull=True
    ).count()
    assert tokens_before > 0
    sim_services.cancel_running_campaign(
        campaign=campaign, actor=owner, reason="test kill"
    )
    campaign.refresh_from_db()
    assert campaign.status == "cancelled"
    still_usable = SimulationToken.objects.filter(
        campaign=campaign, consumed_at__isnull=True,
        expires_at__gt=timezone.now(),
    ).count()
    assert still_usable == 0
