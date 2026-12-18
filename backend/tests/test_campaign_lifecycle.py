import pytest
from django.utils import timezone
from datetime import timedelta

from apps.campaigns.models import Campaign
from apps.organizations.models import Department
from apps.templates_engine.models import EmailTemplate, TemplateCategory


@pytest.fixture
def approved_template(org, owner, category):
    return EmailTemplate.objects.create(
        organization=org,
        category=category,
        name="T1",
        slug="t1",
        subject="Action required for {{first_name}}",
        sender_display_name="IT",
        body="Hi {{first_name}}, click this.",
        difficulty=2,
        learning_objective="Recognize bad links",
        status=EmailTemplate.Status.APPROVED,
        current_version=1,
        created_by=owner,
    )


@pytest.fixture
def dept(org):
    return Department.objects.create(organization=org, name="Finance")


def _post(client, url, data=None):
    return client.post(url, data or {}, format="json")


def test_create_campaign_with_approved_template(owner_client, org, approved_template, dept):
    resp = _post(owner_client, f"/api/orgs/{org.slug}/campaigns/", {
        "name": "Q1 test",
        "template_id": approved_template.id,
        "objectives": "test",
        "difficulty": 2,
        "target_departments": [dept.id],
    })
    assert resp.status_code == 201, resp.content
    assert resp.data["status"] == "draft"


def test_create_campaign_rejects_unapproved_template(owner_client, org, owner, category, dept):
    draft = EmailTemplate.objects.create(
        organization=org, category=category, name="Draft",
        slug="draft", subject="s", sender_display_name="x",
        body="b", difficulty=2, status=EmailTemplate.Status.DRAFT,
        current_version=1, created_by=owner,
    )
    resp = _post(owner_client, f"/api/orgs/{org.slug}/campaigns/", {
        "name": "Q",
        "template_id": draft.id,
        "target_departments": [dept.id],
    })
    assert resp.status_code == 400
    assert "approved" in str(resp.content).lower()


def test_full_lifecycle(owner_client, org, approved_template, dept):
    r = _post(owner_client, f"/api/orgs/{org.slug}/campaigns/", {
        "name": "Lifecycle",
        "template_id": approved_template.id,
        "target_departments": [dept.id],
    })
    assert r.status_code == 201
    cid = r.data["id"]

    r = _post(owner_client, f"/api/orgs/{org.slug}/campaigns/{cid}/submit/")
    assert r.status_code == 200 and r.data["status"] == "review"

    r = _post(owner_client, f"/api/orgs/{org.slug}/campaigns/{cid}/decide/",
              {"decision": "approved", "notes": "ok"})
    assert r.status_code == 200 and r.data["status"] == "approved"

    start = (timezone.now() + timedelta(days=1)).isoformat()
    end = (timezone.now() + timedelta(days=2)).isoformat()
    r = _post(owner_client, f"/api/orgs/{org.slug}/campaigns/{cid}/schedule/",
              {"scheduled_start": start, "scheduled_end": end})
    assert r.status_code == 200 and r.data["status"] == "scheduled"

    r = _post(owner_client, f"/api/orgs/{org.slug}/campaigns/{cid}/cancel/",
              {"reason": "done"})
    assert r.status_code == 200 and r.data["status"] == "cancelled"

    campaign = Campaign.objects.get(pk=cid)
    transitions = list(campaign.status_history.values_list("to_status", flat=True))
    assert "review" in transitions
    assert "approved" in transitions
    assert "scheduled" in transitions
    assert "cancelled" in transitions


def test_cannot_edit_approved_campaign(owner_client, org, approved_template, dept):
    r = _post(owner_client, f"/api/orgs/{org.slug}/campaigns/", {
        "name": "Frozen",
        "template_id": approved_template.id,
        "target_departments": [dept.id],
    })
    cid = r.data["id"]
    _post(owner_client, f"/api/orgs/{org.slug}/campaigns/{cid}/submit/")
    _post(owner_client, f"/api/orgs/{org.slug}/campaigns/{cid}/decide/",
          {"decision": "approved"})
    r = owner_client.patch(f"/api/orgs/{org.slug}/campaigns/{cid}/",
                           {"name": "Renamed"}, format="json")
    assert r.status_code == 400


def test_submit_requires_targets(owner_client, org, approved_template):
    r = _post(owner_client, f"/api/orgs/{org.slug}/campaigns/", {
        "name": "No targets",
        "template_id": approved_template.id,
    })
    assert r.status_code == 201
    r = _post(owner_client, f"/api/orgs/{org.slug}/campaigns/{r.data['id']}/submit/")
    assert r.status_code == 400
