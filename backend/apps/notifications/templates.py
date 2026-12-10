"""Texts of notifications. One place, so wording is consistent in-app and in email."""

from apps.shipments.statuses import ShipmentStatus as S

from .models import Event

# Shipment status → event. Other statuses do not notify anyone.
STATUS_EVENTS: dict[str, str] = {
    S.RECEIVED: Event.SHIPMENT_RECEIVED,
    S.IN_WAREHOUSE: Event.SHIPMENT_IN_WAREHOUSE,
    S.ASSIGNED_TO_TRIP: Event.SHIPMENT_ASSIGNED,
    S.IN_TRANSIT: Event.SHIPMENT_DEPARTED,
    S.ARRIVED_AT_DESTINATION: Event.SHIPMENT_ARRIVED,
    S.OUT_FOR_DELIVERY: Event.SHIPMENT_OUT_FOR_DELIVERY,
    S.DELIVERED: Event.SHIPMENT_DELIVERED,
    S.EXCEPTION: Event.SHIPMENT_EXCEPTION,
}

BODIES: dict[str, str] = {
    Event.SHIPMENT_RECEIVED: "Груз {tracking} ({description}) принят компанией {company}.",
    Event.SHIPMENT_IN_WAREHOUSE: "Груз {tracking} поступил на склад.",
    Event.SHIPMENT_ASSIGNED: "Груз {tracking} добавлен в рейс до {destination}.",
    Event.SHIPMENT_DEPARTED: "Рейс с грузом {tracking} отправлен: {origin} → {destination}.",
    Event.SHIPMENT_ARRIVED: "Рейс с грузом {tracking} прибыл в {destination}.",
    Event.SHIPMENT_OUT_FOR_DELIVERY: "Груз {tracking} передан на доставку получателю.",
    Event.SHIPMENT_DELIVERED: "Груз {tracking} доставлен.",
    Event.SHIPMENT_EXCEPTION: "По грузу {tracking} возникла проблема. Компания свяжется с вами.",
}

# Staff see the reason of a problem; clients get the neutral text above.
STAFF_EXCEPTION_BODY = "Проблема с грузом {internal} ({tracking}): {comment}"


def render(event: str, shipment, *, for_staff: bool, comment: str = "") -> tuple[str, str]:
    values = {
        "tracking": shipment.tracking_number,
        "internal": shipment.internal_number,
        "description": shipment.description,
        "company": shipment.organization.name,
        "origin": shipment.origin_city,
        "destination": shipment.destination_city,
        "comment": comment or "без комментария",
    }
    template = STAFF_EXCEPTION_BODY if for_staff and event == Event.SHIPMENT_EXCEPTION else BODIES[event]
    return Event(event).label, template.format(**values)
