"""Shipment business rules. All status changes MUST go through change_status()."""

from django.db import transaction
from django.db.models import Max, Sum
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.audit.services import Action, record
from apps.billing import services as billing
from apps.notifications import services as notifications
from apps.organizations.services import next_number

from .models import Package, Shipment, StatusEvent
from .statuses import FINAL_STATUSES, TARGET_ROLES, TRANSITIONS, TRIP_ONLY, ShipmentStatus
from .units import volume_m3

PACKAGE_MANAGED_FIELDS = {"weight_kg", "length_cm", "width_cm", "height_cm", "pieces"}


def _format_internal_number(number: int) -> str:
    return f"S-{number:06d}"


@transaction.atomic
def create_shipment(*, organization, user, **data) -> Shipment:
    customer = data.get("customer")
    if customer is not None and customer.organization_id != organization.id:
        raise ValidationError({"customer": "Клиент не найден."})
    billing.check_shipment_limit(organization)
    shipment = Shipment(organization=organization, created_by=user, **data)
    shipment.internal_number = _format_internal_number(next_number(organization, "shipment"))
    shipment.volume_m3 = volume_m3(shipment.length_cm, shipment.width_cm, shipment.height_cm)
    shipment.save()
    StatusEvent.objects.create(
        organization=organization,
        shipment=shipment,
        from_status="",
        to_status=ShipmentStatus.CREATED,
        user=user,
        comment="Груз создан",
    )
    return shipment


@transaction.atomic
def update_shipment(*, shipment: Shipment, **data) -> Shipment:
    if shipment.status in FINAL_STATUSES:
        raise ValidationError({"detail": "Завершённый или отменённый груз нельзя изменить."}, code="shipment_closed")
    if "customer" in data and data["customer"].organization_id != shipment.organization_id:
        raise ValidationError({"customer": "Клиент не найден."})
    if shipment.packages.exists():
        changed = {f for f in PACKAGE_MANAGED_FIELDS & data.keys() if data[f] != getattr(shipment, f)}
        if changed:
            raise ValidationError(
                {f: "Задаётся местами груза — измените места." for f in sorted(changed)}, code="managed_by_packages"
            )
    for field, value in data.items():
        setattr(shipment, field, value)
    shipment.volume_m3 = volume_m3(shipment.length_cm, shipment.width_cm, shipment.height_cm)
    shipment.save()
    return shipment


def delete_shipment(shipment: Shipment, actor=None) -> None:
    """Only a freshly created shipment (no operations yet) can be deleted; otherwise it must be cancelled."""
    if shipment.status != ShipmentStatus.CREATED or shipment.status_events.count() > 1:
        raise ValidationError(
            {"detail": "Груз уже в работе. Удалить нельзя — отмените его, чтобы сохранить историю."},
            code="shipment_in_progress",
        )
    record(shipment.organization, actor, Action.SHIPMENT_DELETED, shipment, label=shipment.internal_number)
    shipment.delete()


def _status_before_exception(shipment: Shipment) -> str | None:
    event = shipment.status_events.filter(to_status=ShipmentStatus.EXCEPTION).order_by("-created_at", "-id").first()
    return event.from_status if event else None


def possible_targets(shipment: Shipment) -> set[str]:
    if shipment.status == ShipmentStatus.EXCEPTION:
        previous = _status_before_exception(shipment)
        return {s for s in (previous, ShipmentStatus.CANCELLED) if s}
    return set(TRANSITIONS.get(shipment.status, set()))


def manual_targets(shipment: Shipment, role: str) -> list[str]:
    """Statuses this role may set by hand from the current status (used by the API and the UI)."""
    return [
        target
        for target in ShipmentStatus.values
        if target in possible_targets(shipment)
        and (shipment.status, target) not in TRIP_ONLY
        and role in TARGET_ROLES.get(target, set())
    ]


@transaction.atomic
def change_status(
    *,
    shipment: Shipment,
    to_status: str,
    user,
    role: str | None = None,
    comment: str = "",
    metadata=None,
    via_trip=False,
) -> StatusEvent:
    """Validate and apply a status transition, writing a StatusEvent in the same transaction.

    `role` is required for manual changes; trip operations pass via_trip=True instead.
    """
    shipment = Shipment.objects.select_for_update().get(pk=shipment.pk)
    from_status = shipment.status

    if to_status not in ShipmentStatus.values:
        raise ValidationError({"status": "Неизвестный статус."}, code="invalid_status")
    if to_status not in possible_targets(shipment):
        from_label, to_label = ShipmentStatus(from_status).label, ShipmentStatus(to_status).label
        raise ValidationError(
            {"status": f"Переход «{from_label}» → «{to_label}» запрещён."},
            code="invalid_transition",
        )
    is_trip_transition = (from_status, to_status) in TRIP_ONLY
    if is_trip_transition and not via_trip:
        raise ValidationError({"status": "Этот статус меняется только через рейс."}, code="trip_only_transition")
    if not via_trip and role not in TARGET_ROLES.get(to_status, set()):
        raise PermissionDenied("Ваша роль не может установить этот статус.")
    if to_status in (ShipmentStatus.EXCEPTION, ShipmentStatus.CANCELLED) and not comment.strip():
        raise ValidationError({"comment": "Укажите причину."}, code="comment_required")

    shipment.status = to_status
    shipment.status_changed_at = timezone.now()
    shipment.save(update_fields=["status", "status_changed_at", "updated_at"])
    event = StatusEvent.objects.create(
        organization_id=shipment.organization_id,
        shipment=shipment,
        from_status=from_status,
        to_status=to_status,
        user=user,
        comment=comment.strip(),
        metadata=metadata or {},
    )
    notifications.on_status_event(event)
    return event


def _recalculate_from_packages(shipment: Shipment) -> None:
    totals = shipment.packages.aggregate(weight=Sum("weight_kg"), volume=Sum("volume_m3"))
    count = shipment.packages.count()
    if count == 0:
        return
    shipment.pieces = count
    shipment.weight_kg = totals["weight"] or 0
    shipment.volume_m3 = totals["volume"]
    shipment.length_cm = shipment.width_cm = shipment.height_cm = None
    shipment.save(
        update_fields=["pieces", "weight_kg", "volume_m3", "length_cm", "width_cm", "height_cm", "updated_at"]
    )


@transaction.atomic
def add_package(*, shipment: Shipment, **data) -> Package:
    shipment = Shipment.objects.select_for_update().get(pk=shipment.pk)
    if shipment.status in FINAL_STATUSES:
        raise ValidationError({"detail": "Груз закрыт."}, code="shipment_closed")
    seq = (shipment.packages.aggregate(m=Max("seq"))["m"] or 0) + 1
    package = Package(organization_id=shipment.organization_id, shipment=shipment, seq=seq, **data)
    package.volume_m3 = volume_m3(package.length_cm, package.width_cm, package.height_cm)
    package.save()
    _recalculate_from_packages(shipment)
    return package


@transaction.atomic
def delete_package(package: Package) -> None:
    shipment = Shipment.objects.select_for_update().get(pk=package.shipment_id)
    if shipment.status in FINAL_STATUSES:
        raise ValidationError({"detail": "Груз закрыт."}, code="shipment_closed")
    package.delete()
    _recalculate_from_packages(shipment)
