from datetime import timedelta
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.template import Context, Template
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.audit.services import log as audit_log
from apps.campaigns.models import Campaign, CampaignTarget
from apps.organizations.models import Employee

from .models import (
    CampaignMetricsSnapshot, DeliveryEvent, InteractionEvent, SimulationToken,
)


# ---------- token / link ----------

def _base_url(request=None):
    if request is not None:
        return request.build_absolute_uri("/").rstrip("/")
    return getattr(settings, "SIMULATION_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


def build_link(raw_token: str, request=None) -> str:
    return f"{_base_url(request)}{reverse('simulation-landing', kwargs={'token': raw_token})}"


def _resolve_targets(campaign: Campaign):
    qs = Employee.objects.filter(
        organization=campaign.organization, is_active=True
    )
    direct_ids = set(
        CampaignTarget.objects.filter(campaign=campaign).values_list("employee_id", flat=True)
    )
    dept_ids = set(campaign.target_departments.values_list("id", flat=True))
    if direct_ids:
        return list(qs.filter(id__in=direct_ids))
    if dept_ids:
        return list(qs.filter(department_id__in=dept_ids))
    return []


# ---------- rendering ----------

def _render(template, context: dict):
    def sub(text):
        t = Template(text or "")
        return t.render(Context(context, autoescape=False))
    return {
        "subject": sub(template.subject),
        "sender_display_name": sub(template.sender_display_name),
        "body": sub(template.body),
    }


def _build_context(campaign: Campaign, employee: Employee, raw_token: str, request=None):
    return {
        "first_name": employee.first_name or employee.email.split("@")[0],
        "organization_name": campaign.organization.name,
        "department": employee.department.name if employee.department else "",
        "campaign_ref": f"CAMP-{campaign.id}",
        "tracking_token": raw_token,
        "sim_link": build_link(raw_token, request=request),
    }


# ---------- lifecycle: launch ----------

@transaction.atomic
def launch_campaign(*, campaign: Campaign, actor, request=None):
    """
    Dispatch a scheduled (or approved) campaign.

    Returns (campaign, issued) where `issued` is a list of dicts:
      {"employee": Employee, "raw_token": str, "token": SimulationToken}

    The raw tokens are returned ONLY to the caller; they are never stored.
    """
    from apps.campaigns import services as campaign_services

    if campaign.status == Campaign.Status.APPROVED:
        now = timezone.now()
        campaign.scheduled_start = campaign.scheduled_start or now
        campaign.scheduled_end = campaign.scheduled_end or (now + timedelta(days=7))
        campaign.save(update_fields=["scheduled_start", "scheduled_end", "updated_at"])
        campaign_services._transition(campaign, Campaign.Status.SCHEDULED, actor)
    if campaign.status != Campaign.Status.SCHEDULED:
        from rest_framework.exceptions import ValidationError
        raise ValidationError("Only scheduled campaigns can be launched.")

    if campaign.template.status != "approved":
        from rest_framework.exceptions import ValidationError
        raise ValidationError("Campaign template must be approved.")

    employees = _resolve_targets(campaign)
    if not employees:
        from rest_framework.exceptions import ValidationError
        raise ValidationError("Campaign has no eligible recipients.")

    expires_at = (campaign.scheduled_end or (timezone.now() + timedelta(days=7)))

    delivered = failed = 0
    issued = []

    for emp in employees:
        token, raw = SimulationToken.issue(campaign=campaign, employee=emp, expires_at=expires_at)
        issued.append({"employee": emp, "raw_token": raw, "token": token})
        success, err = _send_simulation_email(
            campaign=campaign, employee=emp, raw_token=raw, request=request,
        )
        DeliveryEvent.objects.create(
            token=token,
            status=DeliveryEvent.Status.DELIVERED if success else DeliveryEvent.Status.FAILED,
            backend=getattr(settings, "EMAIL_BACKEND", ""),
            error=err or "",
        )
        if success:
            delivered += 1
        else:
            failed += 1

    campaign_services._transition(campaign, Campaign.Status.RUNNING, actor)
    campaign.launched_at = timezone.now()
    campaign.save(update_fields=["launched_at", "updated_at"])

    CampaignMetricsSnapshot.objects.update_or_create(
        campaign=campaign,
        defaults={"recipients": len(employees),
                  "deliveries_attempted": len(employees),
                  "deliveries_delivered": delivered,
                  "deliveries_failed": failed},
    )

    audit_log(
        organization=campaign.organization, actor=actor,
        action=AuditLog.Action.CAMPAIGN_LAUNCHED,
        object_type="campaign", object_id=campaign.id,
        metadata={"recipients": len(employees), "delivered": delivered, "failed": failed},
    )
    return campaign, issued


def _send_simulation_email(*, campaign, employee, raw_token, request=None):
    tpl = campaign.template
    ctx = _build_context(campaign, employee, raw_token, request=request)
    rendered = _render(tpl, ctx)

    body = rendered["body"] + f"\n\n[Simulation link: {ctx['sim_link']}]\n"
    sender = f"{rendered['sender_display_name']} <no-reply@phishguard.local>"
    try:
        send_mail(
            subject=rendered["subject"],
            message=body,
            from_email=sender,
            recipient_list=[employee.email],
            fail_silently=False,
        )
        return True, ""
    except Exception as exc:
        return False, str(exc)


# ---------- event recording ----------

@transaction.atomic
def record_interaction(*, token: SimulationToken, event_type: str, metadata=None):
    return InteractionEvent.objects.create(token=token, type=event_type, metadata=metadata or {})


@transaction.atomic
def consume_token(token: SimulationToken):
    if token.consumed_at is not None:
        return False
    token.consumed_at = timezone.now()
    token.save(update_fields=["consumed_at"])
    return True


# ---------- kill switch ----------

@transaction.atomic
def cancel_running_campaign(*, campaign: Campaign, actor, reason=""):
    from apps.campaigns import services as campaign_services
    from rest_framework.exceptions import ValidationError

    if campaign.status not in (Campaign.Status.RUNNING, Campaign.Status.SCHEDULED):
        raise ValidationError(f"Cannot cancel campaign in status '{campaign.status}'.")

    now = timezone.now()
    SimulationToken.objects.filter(campaign=campaign, consumed_at__isnull=True).update(
        expires_at=now
    )
    campaign_services.cancel(campaign=campaign, actor=actor, reason=reason or "kill switch")
    return campaign
