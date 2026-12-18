from django.conf import settings
from django.db import models
from django.utils import timezone


class AuditLog(models.Model):
    class Action(models.TextChoices):
        ORG_REGISTERED = "org.registered", "Organization registered"
        DEPT_CREATED = "dept.created", "Department created"
        DEPT_UPDATED = "dept.updated", "Department updated"
        DEPT_DELETED = "dept.deleted", "Department deleted"
        TEMPLATE_CREATED = "template.created", "Template created"
        TEMPLATE_UPDATED = "template.updated", "Template updated"
        TEMPLATE_APPROVED = "template.approved", "Template approved"
        TEMPLATE_ARCHIVED = "template.archived", "Template archived"
        CAMPAIGN_CREATED = "campaign.created", "Campaign created"
        CAMPAIGN_UPDATED = "campaign.updated", "Campaign updated"
        CAMPAIGN_SUBMITTED = "campaign.submitted", "Campaign submitted for approval"
        CAMPAIGN_APPROVED = "campaign.approved", "Campaign approved"
        CAMPAIGN_REJECTED = "campaign.rejected", "Campaign rejected"
        CAMPAIGN_SCHEDULED = "campaign.scheduled", "Campaign scheduled"
        CAMPAIGN_LAUNCHED = "campaign.launched", "Campaign launched"
        CAMPAIGN_CANCELLED = "campaign.cancelled", "Campaign cancelled"
        CAMPAIGN_COMPLETED = "campaign.completed", "Campaign completed"
        CAMPAIGN_ARCHIVED = "campaign.archived", "Campaign archived"
        TARGET_ADDED = "campaign.target_added", "Campaign target added"
        TARGET_REMOVED = "campaign.target_removed", "Campaign target removed"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="audit_logs",
        db_index=True,
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=80, choices=Action.choices)
    object_type = models.CharField(max_length=80, blank=True)
    object_id = models.CharField(max_length=80, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "-created_at"]),
            models.Index(fields=["organization", "action"]),
        ]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action} ({self.object_type}:{self.object_id})"
