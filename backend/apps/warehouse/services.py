"""Warehouse operations. Status changes go through shipments.services.change_status."""

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.core.uploads import validate_image
from apps.shipments.models import Shipment
from apps.shipments.services import change_status
from apps.shipments.statuses import ShipmentStatus
from apps.shipments.units import volume_m3

from .models import ShipmentPhoto, WarehouseEvent, WarehouseEventType, WarehouseLocation

S = ShipmentStatus
# Statuses in which the shipment physically sits in our warehouse.
ON_SITE = {S.RECEIVED, S.IN_WAREHOUSE, S.READY_FOR_DISPATCH}
RECEIVABLE = {S.CREATED, S.ARRIVED_AT_DESTINATION}
MEASURABLE = {S.CREATED, *ON_SITE}


def _check_location(shipment: Shipment, location: WarehouseLocation | None) -> None:
    if location is None:
        return
    if location.organization_id != shipment.organization_id or not location.is_active:
        raise ValidationError({"location": "Ячейка не найдена или отключена."}, code="invalid_location")


def _log(shipment, user, type_, **fields) -> WarehouseEvent:
    return WarehouseEvent.objects.create(
        organization_id=shipment.organization_id, shipment=shipment, type=type_, user=user, **fields
    )


def _lock(shipment: Shipment) -> Shipment:
    return Shipment.objects.select_for_update().get(pk=shipment.pk)


def _apply_measurement(shipment: Shipment, weight_kg, dims) -> dict:
    """Update the shipment's weight/dimensions. With packages, measurements belong to the packages."""
    fields = {}
    if weight_kg is None and dims is None:
        return fields
    if shipment.packages.exists():
        raise ValidationError(
            {"weight_kg": "У груза есть места — замерьте каждое место отдельно."}, code="managed_by_packages"
        )
    if weight_kg is not None:
        shipment.weight_kg = weight_kg
        fields["weight_kg"] = weight_kg
    if dims is not None:
        shipment.length_cm, shipment.width_cm, shipment.height_cm = dims
        fields.update(length_cm=dims[0], width_cm=dims[1], height_cm=dims[2])
    shipment.volume_m3 = volume_m3(shipment.length_cm, shipment.width_cm, shipment.height_cm)
    shipment.save(update_fields=["weight_kg", "length_cm", "width_cm", "height_cm", "volume_m3", "updated_at"])
    return fields


@transaction.atomic
def receive_shipment(
    *, shipment, user, role, location=None, weight_kg=None, dims=None, is_damaged=False, comment=""
) -> Shipment:
    """Accept cargo at the warehouse: CREATED → RECEIVED → IN_WAREHOUSE (or arrival from a trip → IN_WAREHOUSE)."""
    shipment = _lock(shipment)
    if shipment.status not in RECEIVABLE:
        raise ValidationError(
            {"detail": f"Груз в статусе «{shipment.get_status_display()}» нельзя принять на склад."},
            code="not_receivable",
        )
    _check_location(shipment, location)
    if is_damaged and not comment.strip():
        raise ValidationError({"comment": "Опишите повреждение."}, code="comment_required")
    measured = _apply_measurement(shipment, weight_kg, dims)

    metadata = {"location": location.code if location else None}
    if shipment.status == S.CREATED:
        change_status(shipment=shipment, to_status=S.RECEIVED, user=user, role=role, comment=comment, metadata=metadata)
    change_status(shipment=shipment, to_status=S.IN_WAREHOUSE, user=user, role=role, metadata=metadata)

    shipment.refresh_from_db()
    shipment.current_location = location
    shipment.received_at = timezone.now()
    shipment.damage_reported = shipment.damage_reported or is_damaged
    shipment.save(update_fields=["current_location", "received_at", "damage_reported", "updated_at"])
    _log(
        shipment,
        user,
        WarehouseEventType.RECEIVED,
        location=location,
        is_damaged=is_damaged,
        comment=comment.strip(),
        **measured,
    )
    return shipment


@transaction.atomic
def move_shipment(*, shipment, user, location, comment="") -> Shipment:
    shipment = _lock(shipment)
    if shipment.status not in ON_SITE:
        raise ValidationError({"detail": "Груза нет на складе."}, code="not_on_site")
    _check_location(shipment, location)
    if shipment.current_location_id == location.id:
        raise ValidationError({"location": "Груз уже в этой ячейке."}, code="same_location")
    previous = shipment.current_location.code if shipment.current_location else "—"
    shipment.current_location = location
    shipment.save(update_fields=["current_location", "updated_at"])
    _log(
        shipment,
        user,
        WarehouseEventType.MOVED,
        location=location,
        comment=(comment.strip() or f"{previous} → {location.code}"),
    )
    return shipment


@transaction.atomic
def record_measurement(*, shipment, user, weight_kg=None, dims=None, comment="") -> Shipment:
    shipment = _lock(shipment)
    if shipment.status not in MEASURABLE:
        raise ValidationError({"detail": "Замер возможен только до отправки."}, code="not_measurable")
    if weight_kg is None and dims is None:
        raise ValidationError({"weight_kg": "Укажите вес или размеры."}, code="empty_measurement")
    measured = _apply_measurement(shipment, weight_kg, dims)
    _log(shipment, user, WarehouseEventType.MEASURED, comment=comment.strip(), **measured)
    return shipment


@transaction.atomic
def report_damage(*, shipment, user, comment) -> Shipment:
    shipment = _lock(shipment)
    if not comment.strip():
        raise ValidationError({"comment": "Опишите повреждение."}, code="comment_required")
    shipment.damage_reported = True
    shipment.save(update_fields=["damage_reported", "updated_at"])
    _log(shipment, user, WarehouseEventType.DAMAGE, is_damaged=True, comment=comment.strip())
    return shipment


@transaction.atomic
def upload_photo(*, shipment, user, upload, caption="") -> ShipmentPhoto:
    if shipment.status in (S.DELIVERED, S.CANCELLED):
        raise ValidationError({"detail": "Груз закрыт."}, code="shipment_closed")
    content_type, extension = validate_image(upload)
    event = _log(shipment, user, WarehouseEventType.PHOTO, comment=caption.strip())
    photo = ShipmentPhoto(
        organization_id=shipment.organization_id,
        shipment=shipment,
        event=event,
        content_type=content_type,
        extension=extension,
        size=upload.size,
        caption=caption.strip(),
        uploaded_by=user,
    )
    photo.file.save("upload", upload, save=False)  # name comes from photo_path(), not the client
    photo.save()
    return photo
