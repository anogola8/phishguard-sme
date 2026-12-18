import re
from django.db import transaction

from apps.audit.models import AuditLog
from apps.audit.services import log as audit_log
from .models import (
    EmailTemplate, TemplateApproval, TemplateVariable, TemplateVersion,
)

VARIABLE_PATTERN = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")


def extract_variables(text):
    return set(VARIABLE_PATTERN.findall(text or ""))


def validate_variables(text):
    used = extract_variables(text)
    known = set(TemplateVariable.objects.values_list("key", flat=True))
    return sorted(used - known)


def render_template(template, context):
    def _sub(text):
        def repl(match):
            key = match.group(1)
            return str(context.get(key, match.group(0)))
        return VARIABLE_PATTERN.sub(repl, text or "")
    return {
        "subject": _sub(template.subject),
        "sender_display_name": _sub(template.sender_display_name),
        "body": _sub(template.body),
    }


@transaction.atomic
def create_template(*, organization, actor, data):
    template = EmailTemplate.objects.create(
        organization=organization,
        created_by=actor,
        current_version=1,
        **data,
    )
    TemplateVersion.objects.create(
        template=template,
        version_number=1,
        subject=template.subject,
        sender_display_name=template.sender_display_name,
        body=template.body,
        difficulty=template.difficulty,
        learning_objective=template.learning_objective,
        expected_warning_signs=template.expected_warning_signs,
        edited_by=actor,
    )
    audit_log(
        organization=organization, actor=actor,
        action=AuditLog.Action.TEMPLATE_CREATED,
        object_type="template", object_id=template.id,
        metadata={"name": template.name},
    )
    return template


@transaction.atomic
def update_template(*, template, actor, data):
    for k, v in data.items():
        setattr(template, k, v)
    template.current_version += 1
    template.status = EmailTemplate.Status.PENDING
    template.save()
    TemplateVersion.objects.create(
        template=template,
        version_number=template.current_version,
        subject=template.subject,
        sender_display_name=template.sender_display_name,
        body=template.body,
        difficulty=template.difficulty,
        learning_objective=template.learning_objective,
        expected_warning_signs=template.expected_warning_signs,
        edited_by=actor,
    )
    audit_log(
        organization=template.organization, actor=actor,
        action=AuditLog.Action.TEMPLATE_UPDATED,
        object_type="template", object_id=template.id,
        metadata={"version": template.current_version},
    )
    return template


@transaction.atomic
def decide_template(*, template, actor, decision, notes=""):
    TemplateApproval.objects.create(
        template=template,
        version_number=template.current_version,
        decision=decision,
        decided_by=actor,
        notes=notes,
    )
    if decision == TemplateApproval.Decision.APPROVED:
        template.status = EmailTemplate.Status.APPROVED
        audit_action = AuditLog.Action.TEMPLATE_APPROVED
    else:
        template.status = EmailTemplate.Status.DRAFT
        audit_action = AuditLog.Action.TEMPLATE_ARCHIVED
    template.save(update_fields=["status", "updated_at"])
    audit_log(
        organization=template.organization, actor=actor,
        action=audit_action,
        object_type="template", object_id=template.id,
        metadata={"decision": decision, "version": template.current_version},
    )
    return template
