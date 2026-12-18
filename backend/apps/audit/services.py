from .models import AuditLog


def log(*, organization, actor, action, object_type="", object_id="", metadata=None):
    try:
        return AuditLog.objects.create(
            organization=organization,
            actor=actor if getattr(actor, "is_authenticated", False) else None,
            action=action,
            object_type=object_type,
            object_id=str(object_id or ""),
            metadata=metadata or {},
        )
    except Exception:
        return None
