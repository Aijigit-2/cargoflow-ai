from apps.organizations.models import Role
from apps.shipments.services import change_status

PATH = [
    ("RECEIVED", False),
    ("IN_WAREHOUSE", False),
    ("READY_FOR_DISPATCH", False),
    ("ASSIGNED_TO_TRIP", True),
    ("IN_TRANSIT", True),
    ("ARRIVED_AT_DESTINATION", True),
    ("OUT_FOR_DELIVERY", False),
    ("DELIVERED", False),
]


def advance(shipment, user, until: str):
    """Move a shipment along the normal route up to `until` (trip steps as the trip service does)."""
    events = []
    for status, via_trip in PATH:
        events.append(change_status(shipment=shipment, to_status=status, user=user, role=Role.OWNER, via_trip=via_trip))
        if status == until:
            return events
    raise ValueError(until)
