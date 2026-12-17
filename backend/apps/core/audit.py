from typing import Any
from .models import AuditLog


def _get_client_ip(request) -> str | None:
    if not request:
        return None
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_audit_event(
    *,
    user=None,
    action: str,
    model_name: str,
    object_id: str | int = "",
    object_repr: str = "",
    changes: dict[str, Any] | None = None,
    request=None,
) -> AuditLog:
    """Record an immutable audit log entry for sensitive operations."""
    actor = user if (user and getattr(user, "is_authenticated", False)) else None
    return AuditLog.objects.create(
        user=actor,
        action=action,
        model_name=model_name,
        object_id=str(object_id) if object_id is not None else "",
        object_repr=object_repr[:255],
        changes=changes or {},
        ip_address=_get_client_ip(request),
    )
