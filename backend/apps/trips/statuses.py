from django.db import models


class TripStatus(models.TextChoices):
    PLANNED = "PLANNED", "Запланирован"
    LOADING = "LOADING", "Погрузка"
    IN_TRANSIT = "IN_TRANSIT", "В пути"
    DELAYED = "DELAYED", "Задерживается"
    ARRIVED = "ARRIVED", "Прибыл"
    COMPLETED = "COMPLETED", "Завершён"
    CANCELLED = "CANCELLED", "Отменён"


T = TripStatus

# Composition can change only before departure.
EDITABLE = frozenset({T.PLANNED, T.LOADING})
ON_ROAD = frozenset({T.IN_TRANSIT, T.DELAYED})
FINAL = frozenset({T.COMPLETED, T.CANCELLED})

# Simple transitions done with set_status(); departure, arrival and cancellation have their own services
# because they also move the shipments.
SIMPLE_TRANSITIONS: dict[str, set[str]] = {
    T.PLANNED: {T.LOADING},
    T.LOADING: {T.PLANNED},
    T.IN_TRANSIT: {T.DELAYED},
    T.DELAYED: {T.IN_TRANSIT},
    T.ARRIVED: {T.COMPLETED},
}
