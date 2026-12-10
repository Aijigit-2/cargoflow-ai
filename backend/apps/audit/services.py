"""record() is the only writer of the audit log. Call it inside the transaction of the action it describes."""

from apps.core.request_context import request_id_var

from .models import Action, AuditLog

__all__ = ["Action", "record"]


def record(organization, actor, action: str, target=None, label: str = "", **data) -> AuditLog:
    user = actor if getattr(actor, "is_authenticated", False) else None
    request_id = request_id_var.get()
    return AuditLog.objects.create(
        organization=organization,
        actor=user,
        actor_email=user.email if user else "",
        action=action,
        target_type=target._meta.model_name if target is not None else "",
        target_id=str(target.pk) if target is not None else "",
        target_label=(label or (str(target) if target is not None else ""))[:200],
        data=data,
        request_id="" if request_id == "-" else request_id,
    )
