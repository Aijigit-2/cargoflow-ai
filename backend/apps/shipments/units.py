from decimal import ROUND_HALF_UP, Decimal

CM3_PER_M3 = Decimal(1_000_000)
_THREE_PLACES = Decimal("0.001")


def volume_m3(length_cm, width_cm, height_cm) -> Decimal | None:
    """Volume in m³ from dimensions in cm, rounded half-up to 3 decimals. None if any dimension is missing."""
    if length_cm is None or width_cm is None or height_cm is None:
        return None
    return (Decimal(length_cm) * Decimal(width_cm) * Decimal(height_cm) / CM3_PER_M3).quantize(
        _THREE_PLACES, rounding=ROUND_HALF_UP
    )
