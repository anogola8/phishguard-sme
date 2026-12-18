from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit.models import AuditLog
from apps.audit.services import log as audit_log
from apps.organizations.models import Department, Employee
from apps.templates_engine.models import EmailTemplate

from .models import (
    Campaign, CampaignApproval, CampaignStatusHistory, CampaignTarget,
)

ALLOWED_TRANSITIONS = {
    Campaign.Status.DRAFT:      {Campaign.Status.REVIEW, Campaign.Status.CANCELLED},
    Campaign.Status.REVIEW:     {Campaign.Status.APPROVED, Campaign.Status.DRAFT, Campaign.Status.CANCELLED},
    Campaign.Status.APPROVED:   {Campaign.Status.SCHEDULED, Campaign.Status.CANCELLED},
    Campaign.Status.SCHEDULED:  {Campaign.Status.RUNNING, Campaign.Status.CANCELLED},
    Campaign.Status.RUNNING:    {Campaign.Status.COMPLETED, Campaign.Status.CANCELLED},
    Campaign.Status.COMPLETED:  {Campaign.Status.ANALYZED, Campaign.Status.ARCHIVED},
    Campaign.Status.ANALYZED:   {Campaign.Status.ARCHIVED},
    Campaign.Status.ARCHIVED:   set(),
    Campaign.Status.CANCELLED:  set(),
}

FROZEN_STATUSES = {
    Campaign.Status.APPROVED, Campaign.Status.SCHEDULED,
    Campaign.Status.RUNNING, Campaign.Status.COMPLETED,
    Campaign.Status.ANALYZED, Campaign.Status.ARCHIVED,
    Campaign.Status.CANCELLED,
}


def _transition(campaign, new_status, actor, notes=""):
    old = campaign.status
    if new_status not in ALLOWED_TRANSITIONS.get(old, set()):
        raise ValidationError(f"Cannot transition from '{old}' to '{new_status}'.")
    campaign.status = new_status
    campaign.save(update_fields=["status", "updated_at"])
    CampaignStatusHistory.objects.create(
        campaign=campaign, from_status=old, to_status=new_status,
        changed_by=actor, notes=notes,
    )
    action_map = {
        Campaign.Status.REVIEW: AuditLog.Action.CAMPAIGN_SUBMITTED,
        Campaign.Status.APPROVED: AuditLog.Action.CAMPAIGN_APPROVED,
        Campaign.Status.SCHEDULED: AuditLog.Action.CAMPAIGN_SCHEDULED,
        Campaign.Status.RUNNING: AuditLog.Action.CAMPAIGN_LAUNCHED,
        Campaign.Status.COMPLETED: AuditLog.Action.CAMPAIGN_COMPLETED,
        Campaign.Status.ARCHIVED: AuditLog.Action.CAMPAIGN_ARCHIVED,
        Campaign.Status.CANCELLED: AuditLog.Action.CAMPAIGN_CANCELLED,
    }
    action = action_map.get(new_status)
    if action:
        audit_log(
            organization=campaign.organization, actor=actor, action=action,
            object_type="campaign", object_id=campaign.id,
            metadata={"from": old, "to": new_status, "notes": notes},
        )


@transaction.atomic
def create_campaign(*, organization, actor, data, department_ids=None, employee_ids=None):
    template = data.get("template")
    if template.organization_id != organization.id:
        raise ValidationError("Template does not belong to this organization.")
    if template.status != EmailTemplate.Status.APPROVED:
        raise ValidationError("Only approved templates can be used in a campaign.")
    campaign = Campaign.objects.create(
        organization=organization, created_by=actor, status=Campaign.Status.DRAFT, **data,
    )
    CampaignStatusHistory.objects.create(
        campaign=campaign, from_status="", to_status=campaign.status,
        changed_by=actor, notes="Created",
    )
    if department_ids:
        qs = Department.objects.filter(organization=organization, id__in=department_ids)
        if qs.count() != len(department_ids):
            raise ValidationError("One or more departments do not belong to this organization.")
        campaign.target_departments.set(qs)
    if employee_ids:
        qs = Employee.objects.filter(
            organization=organization, id__in=employee_ids, is_active=True
        )
        if qs.count() != len(employee_ids):
            raise ValidationError("One or more employees are invalid or inactive.")
        _set_targets(campaign, qs, actor)
    audit_log(
        organization=organization, actor=actor,
        action=AuditLog.Action.CAMPAIGN_CREATED,
        object_type="campaign", object_id=campaign.id,
        metadata={"name": campaign.name},
    )
    return campaign


def _set_targets(campaign, employees_qs, actor):
    existing = {t.employee_id for t in campaign.targets.all()}
    new_ids = {e.id for e in employees_qs}
    to_add = new_ids - existing
    to_remove = existing - new_ids
    for e in employees_qs.filter(id__in=to_add):
        CampaignTarget.objects.get_or_create(campaign=campaign, employee=e)
        audit_log(
            organization=campaign.organization, actor=actor,
            action=AuditLog.Action.TARGET_ADDED,
            object_type="campaign_target", object_id=f"{campaign.id}:{e.id}",
        )
    if to_remove:
        campaign.targets.filter(employee_id__in=to_remove).delete()
        for eid in to_remove:
            audit_log(
                organization=campaign.organization, actor=actor,
                action=AuditLog.Action.TARGET_REMOVED,
                object_type="campaign_target", object_id=f"{campaign.id}:{eid}",
            )


@transaction.atomic
def update_campaign(*, campaign, actor, data, department_ids=None, employee_ids=None):
    if campaign.status in FROZEN_STATUSES:
        raise ValidationError(f"Cannot edit a campaign in status '{campaign.status}'.")
    for k, v in data.items():
        setattr(campaign, k, v)
    campaign.save()
    if department_ids is not None:
        qs = Department.objects.filter(
            organization=campaign.organization, id__in=department_ids
        )
        if qs.count() != len(department_ids):
            raise ValidationError("One or more departments do not belong to this organization.")
        campaign.target_departments.set(qs)
    if employee_ids is not None:
        qs = Employee.objects.filter(
            organization=campaign.organization,
            id__in=employee_ids, is_active=True,
        )
        if qs.count() != len(employee_ids):
            raise ValidationError("One or more employees are invalid or inactive.")
        _set_targets(campaign, qs, actor)
    audit_log(
        organization=campaign.organization, actor=actor,
        action=AuditLog.Action.CAMPAIGN_UPDATED,
        object_type="campaign", object_id=campaign.id,
    )
    return campaign


def submit_for_review(*, campaign, actor):
    if campaign.targets.count() == 0 and campaign.target_departments.count() == 0:
        raise ValidationError("Campaign must have at least one target department or employee.")
    _transition(campaign, Campaign.Status.REVIEW, actor)


def decide(*, campaign, actor, decision, notes=""):
    if campaign.status != Campaign.Status.REVIEW:
        raise ValidationError("Only campaigns in review can be approved or rejected.")
    if decision not in CampaignApproval.Decision.values:
        raise ValidationError(f"decision must be one of {CampaignApproval.Decision.values}")
    CampaignApproval.objects.create(
        campaign=campaign, decision=decision, decided_by=actor, notes=notes,
    )
    if decision == CampaignApproval.Decision.APPROVED:
        campaign.approved_by = actor
        campaign.approved_at = timezone.now()
        campaign.save(update_fields=["approved_by", "approved_at", "updated_at"])
        _transition(campaign, Campaign.Status.APPROVED, actor, notes=notes)
    else:
        _transition(campaign, Campaign.Status.DRAFT, actor, notes=notes)
        audit_log(
            organization=campaign.organization, actor=actor,
            action=AuditLog.Action.CAMPAIGN_REJECTED,
            object_type="campaign", object_id=campaign.id,
            metadata={"notes": notes},
        )
    return campaign


def cancel(*, campaign, actor, reason=""):
    if campaign.status in (Campaign.Status.CANCELLED, Campaign.Status.COMPLETED,
                           Campaign.Status.ANALYZED, Campaign.Status.ARCHIVED):
        raise ValidationError(f"Cannot cancel a campaign in status '{campaign.status}'.")
    campaign.cancelled_at = timezone.now()
    campaign.cancel_reason = reason
    campaign.save(update_fields=["cancelled_at", "cancel_reason", "updated_at"])
    _transition(campaign, Campaign.Status.CANCELLED, actor, notes=reason)


def schedule(*, campaign, actor, start, end):
    if campaign.status != Campaign.Status.APPROVED:
        raise ValidationError("Only approved campaigns can be scheduled.")
    if start and end and start >= end:
        raise ValidationError("scheduled_start must be before scheduled_end.")
    campaign.scheduled_start = start
    campaign.scheduled_end = end
    campaign.save(update_fields=["scheduled_start", "scheduled_end", "updated_at"])
    _transition(campaign, Campaign.Status.SCHEDULED, actor)
    return campaign
