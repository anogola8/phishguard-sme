import hashlib
import secrets
from django.conf import settings
from django.db import models
from django.utils import timezone


class SimulationToken(models.Model):
    """
    One token per (campaign, employee) recipient. Stored hashed; the raw token
    is only ever sent in the simulation email. Use `hash_token(raw)` to look up.

    Lifecycle:
      * created when a campaign is launched (delivery)
      * consumed at most once (single-use)
      * expires at `expires_at`
      * hashed at rest so a DB dump does not reveal live links
    """
    campaign = models.ForeignKey(
        "campaigns.Campaign", on_delete=models.CASCADE, related_name="simulation_tokens"
    )
    employee = models.ForeignKey(
        "organizations.Employee", on_delete=models.CASCADE, related_name="simulation_tokens"
    )
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    expires_at = models.DateTimeField(db_index=True)
    consumed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        unique_together = [("campaign", "employee")]
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["campaign", "employee"])]

    def __str__(self):
        return f"Token<{self.campaign_id}:{self.employee_id}>"

    @staticmethod
    def hash_token(raw: str) -> str:
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @classmethod
    def issue(cls, *, campaign, employee, expires_at):
        raw = secrets.token_urlsafe(32)
        obj = cls.objects.create(
            campaign=campaign,
            employee=employee,
            token_hash=cls.hash_token(raw),
            expires_at=expires_at,
        )
        return obj, raw

    def is_usable(self) -> bool:
        if self.consumed_at is not None:
            return False
        if self.expires_at <= timezone.now():
            return False
        return True


class DeliveryEvent(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        ATTEMPTED = "attempted", "Attempted"
        DELIVERED = "delivered", "Delivered"
        FAILED = "failed", "Failed"

    token = models.ForeignKey(
        SimulationToken, on_delete=models.CASCADE, related_name="delivery_events"
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED)
    backend = models.CharField(max_length=80, blank=True)     # "console", "smtp", ...
    error = models.TextField(blank=True)
    attempt = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["token", "-created_at"])]

    def __str__(self):
        return f"Delivery<{self.token_id} {self.status}>"


class InteractionEvent(models.Model):
    """
    Every meaningful event on a simulation recipient. Typed so analytics can
    distinguish confirmed vs estimated signals.

    Types:
      - estimated_open           pixel-based, unreliable; never treated as human read
      - link_click               confirmed click on the simulation link
      - landing_visit            confirmed arrival at the safe landing page
      - credential_prompt_shown  the safe credential prompt was rendered
      - credential_prompt_interaction  user clicked the safe "continue" button
                                        (NO password is ever submitted or stored)
      - reported                 employee reported the simulation message
    """
    class Type(models.TextChoices):
        ESTIMATED_OPEN = "estimated_open", "Estimated open"
        LINK_CLICK = "link_click", "Link click"
        LANDING_VISIT = "landing_visit", "Landing page visit"
        CREDENTIAL_PROMPT_SHOWN = "credential_prompt_shown", "Credential prompt shown"
        CREDENTIAL_PROMPT_INTERACTION = "credential_prompt_interaction", "Credential prompt interaction (no credentials captured)"
        REPORTED = "reported", "Reported"

    token = models.ForeignKey(
        SimulationToken, on_delete=models.CASCADE, related_name="interaction_events"
    )
    type = models.CharField(max_length=40, choices=Type.choices)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["token", "type"]),
            models.Index(fields=["type", "-created_at"]),
        ]

    def __str__(self):
        return f"Interaction<{self.token_id} {self.type}>"


class CampaignMetricsSnapshot(models.Model):
    """
    Cached summary per campaign, recomputed on demand. Phase 5 will use this
    for fast dashboards. Phase 3 writes an initial empty snapshot on launch.
    """
    campaign = models.OneToOneField(
        "campaigns.Campaign", on_delete=models.CASCADE, related_name="metrics_snapshot"
    )
    recipients = models.PositiveIntegerField(default=0)
    deliveries_attempted = models.PositiveIntegerField(default=0)
    deliveries_delivered = models.PositiveIntegerField(default=0)
    deliveries_failed = models.PositiveIntegerField(default=0)
    unique_estimated_opens = models.PositiveIntegerField(default=0)
    unique_link_clicks = models.PositiveIntegerField(default=0)
    unique_landing_visits = models.PositiveIntegerField(default=0)
    unique_credential_prompt_interactions = models.PositiveIntegerField(default=0)
    unique_reports = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Metrics<{self.campaign_id}>"
