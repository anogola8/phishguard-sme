from django.conf import settings
from django.db import models
from django.utils import timezone


class TemplateCategory(models.Model):
    slug = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    difficulty = models.PositiveSmallIntegerField(default=2)
    learning_objective = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Template categories"

    def __str__(self):
        return self.name


class EmailTemplate(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PENDING = "pending", "Pending approval"
        APPROVED = "approved", "Approved"
        ARCHIVED = "archived", "Archived"

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="email_templates",
    )
    category = models.ForeignKey(
        TemplateCategory,
        on_delete=models.PROTECT,
        related_name="templates",
    )
    name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180)
    subject = models.CharField(max_length=255)
    sender_display_name = models.CharField(max_length=160)
    body = models.TextField()
    difficulty = models.PositiveSmallIntegerField(default=2)
    learning_objective = models.TextField(blank=True)
    expected_warning_signs = models.TextField(blank=True)
    audience_note = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    current_version = models.PositiveIntegerField(default=1)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="created_templates",
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("organization", "slug")]
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["organization", "status"])]

    def __str__(self):
        return f"{self.name} [{self.status}]"


class TemplateVersion(models.Model):
    template = models.ForeignKey(
        EmailTemplate, on_delete=models.CASCADE, related_name="versions"
    )
    version_number = models.PositiveIntegerField()
    subject = models.CharField(max_length=255)
    sender_display_name = models.CharField(max_length=160)
    body = models.TextField()
    difficulty = models.PositiveSmallIntegerField()
    learning_objective = models.TextField(blank=True)
    expected_warning_signs = models.TextField(blank=True)
    edited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="template_versions",
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        unique_together = [("template", "version_number")]
        ordering = ["template", "-version_number"]

    def __str__(self):
        return f"{self.template.name} v{self.version_number}"


class TemplateApproval(models.Model):
    class Decision(models.TextChoices):
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    template = models.ForeignKey(
        EmailTemplate, on_delete=models.CASCADE, related_name="approvals"
    )
    version_number = models.PositiveIntegerField()
    decision = models.CharField(max_length=20, choices=Decision.choices)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="template_approvals",
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.template.name} v{self.version_number} -> {self.decision}"


class TemplateVariable(models.Model):
    key = models.CharField(max_length=60, unique=True)
    label = models.CharField(max_length=120)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["key"]

    def __str__(self):
        return f"{{{{{self.key}}}}} - {self.label}"
