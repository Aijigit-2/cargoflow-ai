"""Shipment status machine: allowed transitions and who may perform them.

Transitions marked TRIP_ONLY happen only through trip operations (PHASE 4: dispatch/arrival/unassign),
never through the manual status endpoint.
"""

from django.db import models

from apps.organizations.models import Role


class ShipmentStatus(models.TextChoices):
    CREATED = "CREATED", "Создан"
    RECEIVED = "RECEIVED", "Принят"
    IN_WAREHOUSE = "IN_WAREHOUSE", "На складе"
    READY_FOR_DISPATCH = "READY_FOR_DISPATCH", "Готов к отправке"
    ASSIGNED_TO_TRIP = "ASSIGNED_TO_TRIP", "Назначен в рейс"
    IN_TRANSIT = "IN_TRANSIT", "В пути"
    ARRIVED_AT_DESTINATION = "ARRIVED_AT_DESTINATION", "Прибыл в пункт назначения"
    OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY", "Передан на доставку"
    DELIVERED = "DELIVERED", "Доставлен"
    CANCELLED = "CANCELLED", "Отменён"
    EXCEPTION = "EXCEPTION", "Проблема"


S = ShipmentStatus

TRANSITIONS: dict[str, set[str]] = {
    S.CREATED: {S.RECEIVED, S.CANCELLED},
    S.RECEIVED: {S.IN_WAREHOUSE, S.EXCEPTION, S.CANCELLED},
    S.IN_WAREHOUSE: {S.READY_FOR_DISPATCH, S.EXCEPTION, S.CANCELLED},
    S.READY_FOR_DISPATCH: {S.ASSIGNED_TO_TRIP, S.IN_WAREHOUSE, S.EXCEPTION, S.CANCELLED},
    S.ASSIGNED_TO_TRIP: {S.IN_TRANSIT, S.READY_FOR_DISPATCH},
    S.IN_TRANSIT: {S.ARRIVED_AT_DESTINATION, S.EXCEPTION},
    S.ARRIVED_AT_DESTINATION: {S.OUT_FOR_DELIVERY, S.IN_WAREHOUSE, S.EXCEPTION},
    S.OUT_FOR_DELIVERY: {S.DELIVERED, S.EXCEPTION},
    S.EXCEPTION: set(),  # resolved back to the status before the exception, or cancelled (see services)
    S.DELIVERED: set(),
    S.CANCELLED: set(),
}

FINAL_STATUSES = frozenset({S.DELIVERED, S.CANCELLED})

# (from, to) pairs that only trip operations may perform.
TRIP_ONLY = frozenset(
    {
        (S.READY_FOR_DISPATCH, S.ASSIGNED_TO_TRIP),
        (S.ASSIGNED_TO_TRIP, S.IN_TRANSIT),
        (S.ASSIGNED_TO_TRIP, S.READY_FOR_DISPATCH),
        (S.IN_TRANSIT, S.ARRIVED_AT_DESTINATION),
    }
)

_MANAGEMENT = {Role.OWNER, Role.MANAGER}
# Which roles may manually move a shipment INTO a status.
TARGET_ROLES: dict[str, set[str]] = {
    S.RECEIVED: _MANAGEMENT | {Role.WAREHOUSE},
    S.IN_WAREHOUSE: _MANAGEMENT | {Role.WAREHOUSE, Role.DISPATCHER},
    S.READY_FOR_DISPATCH: _MANAGEMENT | {Role.WAREHOUSE, Role.DISPATCHER},
    S.OUT_FOR_DELIVERY: _MANAGEMENT | {Role.DISPATCHER},
    S.DELIVERED: _MANAGEMENT | {Role.DISPATCHER},
    S.EXCEPTION: _MANAGEMENT | {Role.WAREHOUSE, Role.DISPATCHER},
    S.CANCELLED: _MANAGEMENT,
}
