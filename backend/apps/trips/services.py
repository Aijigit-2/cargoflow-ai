"""Trip business rules. Shipment statuses change only through shipments.services.change_status(via_trip=True)."""

from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.audit.services import Action, record
from apps.organizations.services import next_number
from apps.shipments.models import Shipment
from apps.shipments.services import change_status
from apps.shipments.statuses import ShipmentStatus

from .models import Trip, TripShipment, TripStatusEvent
from .statuses import EDITABLE, FINAL, ON_ROAD, SIMPLE_TRANSITIONS, TripStatus

S = ShipmentStatus
T = TripStatus
CURRENT = Q(items__removed_at__isnull=True)


def with_totals(queryset):
    """Annotate trips with composition totals (shipments that were not removed before departure)."""
    return queryset.annotate(
        shipments_count=Count("items", filter=CURRENT),
        total_weight_kg=Sum("items__shipment__weight_kg", filter=CURRENT),
        total_volume_m3=Sum("items__shipment__volume_m3", filter=CURRENT),
        total_pieces=Sum("items__shipment__pieces", filter=CURRENT),
    )


def current_items(trip: Trip):
    return trip.items.filter(removed_at__isnull=True).select_related("shipment", "shipment__customer")


def _lock(trip: Trip) -> Trip:
    return Trip.objects.select_for_update().get(pk=trip.pk)


def _set_status(trip: Trip, to_status: str, user, comment: str = "") -> None:
    TripStatusEvent.objects.create(
        organization_id=trip.organization_id,
        trip=trip,
        from_status=trip.status,
        to_status=to_status,
        user=user,
        comment=comment.strip(),
    )
    trip.status = to_status


def _closed_error(trip: Trip) -> ValidationError:
    return ValidationError(
        {"detail": f"Рейс в статусе «{trip.get_status_display()}» — состав менять нельзя."}, code="trip_locked"
    )


@transaction.atomic
def create_trip(*, organization, user, **data) -> Trip:
    trip = Trip(organization=organization, created_by=user, **data)
    trip.number = f"T-{next_number(organization, 'trip'):06d}"
    trip.save()
    TripStatusEvent.objects.create(
        organization=organization, trip=trip, from_status="", to_status=T.PLANNED, user=user, comment="Рейс создан"
    )
    return trip


@transaction.atomic
def update_trip(*, trip: Trip, **data) -> Trip:
    trip = _lock(trip)
    if trip.status in FINAL:
        raise ValidationError({"detail": "Завершённый или отменённый рейс нельзя изменить."}, code="trip_closed")
    for field, value in data.items():
        setattr(trip, field, value)
    _check_capacity(trip, Decimal(0), Decimal(0))
    trip.save()
    return trip


def _check_capacity(trip: Trip, extra_weight: Decimal, extra_volume: Decimal) -> None:
    totals = trip.items.filter(removed_at__isnull=True).aggregate(
        weight=Sum("shipment__weight_kg"), volume=Sum("shipment__volume_m3")
    )
    weight = (totals["weight"] or 0) + extra_weight
    volume = (totals["volume"] or 0) + extra_volume
    errors = {}
    if trip.max_weight_kg is not None and weight > trip.max_weight_kg:
        errors["max_weight_kg"] = f"Перегруз: {weight} кг при лимите {trip.max_weight_kg} кг."
    if trip.max_volume_m3 is not None and volume > trip.max_volume_m3:
        errors["max_volume_m3"] = f"Не помещается: {volume} м³ при лимите {trip.max_volume_m3} м³."
    if errors:
        raise ValidationError(errors, code="capacity_exceeded")


@transaction.atomic
def add_shipments(*, trip: Trip, shipment_ids: list[int], user) -> list[TripShipment]:
    """Assign shipments to the trip (READY_FOR_DISPATCH → ASSIGNED_TO_TRIP). All or nothing."""
    trip = _lock(trip)
    if trip.status not in EDITABLE:
        raise _closed_error(trip)
    ids = list(dict.fromkeys(shipment_ids))
    shipments = list(
        Shipment.objects.select_for_update()
        .filter(organization_id=trip.organization_id, pk__in=ids)
        .order_by("pk")  # stable lock order prevents deadlocks between concurrent assignments
    )
    found = {s.pk for s in shipments}
    missing = [i for i in ids if i not in found]
    if missing:
        raise ValidationError({"shipment_ids": f"Грузы не найдены: {', '.join(map(str, missing))}."}, "not_found")
    not_ready = [s.internal_number for s in shipments if s.status != S.READY_FOR_DISPATCH]
    if not_ready:
        raise ValidationError(
            {"shipment_ids": f"Не готовы к отправке или уже в рейсе: {', '.join(not_ready)}."}, code="not_ready"
        )
    _check_capacity(
        trip,
        sum((s.weight_kg for s in shipments), Decimal(0)),
        sum((s.volume_m3 or Decimal(0) for s in shipments), Decimal(0)),
    )
    items = []
    for shipment in shipments:
        try:
            with transaction.atomic():
                items.append(
                    TripShipment.objects.create(
                        organization_id=trip.organization_id, trip=trip, shipment=shipment, added_by=user
                    )
                )
        except IntegrityError:
            raise ValidationError(
                {"shipment_ids": f"Груз {shipment.internal_number} уже назначен в другой рейс."},
                code="already_assigned",
            ) from None
        change_status(
            shipment=shipment,
            to_status=S.ASSIGNED_TO_TRIP,
            user=user,
            via_trip=True,
            comment=f"Рейс {trip.number}",
            metadata={"trip": trip.number},
        )
    return items


@transaction.atomic
def remove_shipment(*, trip: Trip, shipment: Shipment, user) -> None:
    trip = _lock(trip)
    if trip.status not in EDITABLE:
        raise _closed_error(trip)
    item = trip.items.filter(shipment=shipment, is_active=True).first()
    if item is None:
        raise ValidationError({"detail": "Груза нет в этом рейсе."}, code="not_in_trip")
    item.is_active = False
    item.removed_at = timezone.now()
    item.removed_by = user
    item.save(update_fields=["is_active", "removed_at", "removed_by", "updated_at"])
    change_status(
        shipment=shipment,
        to_status=S.READY_FOR_DISPATCH,
        user=user,
        via_trip=True,
        comment=f"Снят с рейса {trip.number}",
        metadata={"trip": trip.number},
    )


@transaction.atomic
def depart(*, trip: Trip, user, comment: str = "") -> Trip:
    trip = _lock(trip)
    if trip.status not in EDITABLE:
        raise ValidationError({"detail": "Отправить можно только запланированный рейс."}, code="invalid_trip_status")
    items = list(current_items(trip))
    if not items:
        raise ValidationError({"detail": "В рейсе нет грузов."}, code="empty_trip")
    for item in items:
        change_status(
            shipment=item.shipment,
            to_status=S.IN_TRANSIT,
            user=user,
            via_trip=True,
            comment=f"Отправлен рейсом {trip.number}",
            metadata={"trip": trip.number},
        )
    Shipment.objects.filter(pk__in=[i.shipment_id for i in items]).update(current_location=None)
    _set_status(trip, T.IN_TRANSIT, user, comment)
    trip.departed_at = timezone.now()
    trip.save(update_fields=["status", "departed_at", "updated_at"])
    return trip


@transaction.atomic
def arrive(*, trip: Trip, user, comment: str = "") -> Trip:
    """Mark the trip arrived: shipments still IN_TRANSIT become ARRIVED_AT_DESTINATION and are released."""
    trip = _lock(trip)
    if trip.status not in ON_ROAD:
        raise ValidationError({"detail": "Прибыть может только рейс в пути."}, code="invalid_trip_status")
    items = list(current_items(trip))
    for item in items:
        if item.shipment.status == S.IN_TRANSIT:  # shipments with a reported problem keep their status
            change_status(
                shipment=item.shipment,
                to_status=S.ARRIVED_AT_DESTINATION,
                user=user,
                via_trip=True,
                comment=f"Рейс {trip.number} прибыл",
                metadata={"trip": trip.number},
            )
    trip.items.filter(is_active=True).update(is_active=False)
    _set_status(trip, T.ARRIVED, user, comment)
    trip.arrived_at = timezone.now()
    trip.save(update_fields=["status", "arrived_at", "updated_at"])
    return trip


@transaction.atomic
def cancel(*, trip: Trip, user, comment: str) -> Trip:
    trip = _lock(trip)
    if trip.status not in EDITABLE:
        raise ValidationError({"detail": "Отменить можно только рейс до отправки."}, code="invalid_trip_status")
    if not comment.strip():
        raise ValidationError({"comment": "Укажите причину."}, code="comment_required")
    for item in list(current_items(trip)):
        remove_shipment(trip=trip, shipment=item.shipment, user=user)
    _set_status(trip, T.CANCELLED, user, comment)
    trip.save(update_fields=["status", "updated_at"])
    record(trip.organization, user, Action.TRIP_CANCELLED, trip, comment=comment.strip())
    return trip


@transaction.atomic
def set_status(*, trip: Trip, to_status: str, user, comment: str = "") -> Trip:
    trip = _lock(trip)
    if to_status not in SIMPLE_TRANSITIONS.get(trip.status, set()):
        raise ValidationError(
            {"status": f"Переход «{trip.get_status_display()}» → «{TripStatus(to_status).label}» запрещён."},
            code="invalid_transition",
        )
    if to_status == T.DELAYED and not comment.strip():
        raise ValidationError({"comment": "Укажите причину задержки."}, code="comment_required")
    _set_status(trip, to_status, user, comment)
    trip.save(update_fields=["status", "updated_at"])
    return trip


def allowed_actions(trip: Trip) -> list[str]:
    actions = sorted(SIMPLE_TRANSITIONS.get(trip.status, set()))
    if trip.status in EDITABLE:
        actions += ["DEPART", "CANCEL"]
    if trip.status in ON_ROAD:
        actions.append("ARRIVE")
    return actions
