"""Reporting period in the company's time zone (Asia/Bishkek): whole local days, end exclusive."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from django.utils import timezone
from rest_framework.exceptions import ValidationError

MAX_DAYS = 366
PRESETS = {"today": 1, "week": 7, "month": 30}


@dataclass(frozen=True)
class Period:
    first_day: date
    last_day: date

    @property
    def start(self) -> datetime:
        return timezone.make_aware(datetime.combine(self.first_day, time.min))

    @property
    def end(self) -> datetime:
        return timezone.make_aware(datetime.combine(self.last_day + timedelta(days=1), time.min))

    @property
    def days(self) -> list[date]:
        return [self.first_day + timedelta(days=i) for i in range((self.last_day - self.first_day).days + 1)]


def _parse(value: str | None, field: str) -> date:
    try:
        return date.fromisoformat(value or "")
    except ValueError:
        raise ValidationError({field: "Дата в формате ГГГГ-ММ-ДД."}, code="invalid_date") from None


def parse_period(params) -> Period:
    name = params.get("period") or "month"
    today = timezone.localdate()
    if name in PRESETS:
        return Period(today - timedelta(days=PRESETS[name] - 1), today)
    if name != "custom":
        raise ValidationError({"period": "today, week, month или custom."}, code="invalid_period")
    first, last = _parse(params.get("date_from"), "date_from"), _parse(params.get("date_to"), "date_to")
    if first > last:
        raise ValidationError({"date_from": "Начало позже конца."}, code="invalid_period")
    if (last - first).days + 1 > MAX_DAYS:
        raise ValidationError({"date_to": f"Не больше {MAX_DAYS} дней."}, code="invalid_period")
    return Period(first, last)
