"""Cálculo de duración de pruebas promocionales."""

from datetime import datetime, timedelta, timezone
import calendar


UNITS = {"days", "weeks", "months", "years"}


def add_duration(start, amount, unit):
    if not isinstance(start, datetime):
        raise TypeError("start debe ser datetime")

    if not isinstance(amount, int) or amount < 1:
        raise ValueError("La duración debe ser un entero positivo.")

    if unit not in UNITS:
        raise ValueError("Unidad de duración no válida.")

    if unit == "days":
        return start + timedelta(days=amount)

    if unit == "weeks":
        return start + timedelta(weeks=amount)

    months = amount * (12 if unit == "years" else 1)
    month_index = start.month - 1 + months
    year = start.year + month_index // 12
    month = month_index % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])

    return start.replace(year=year, month=month, day=day)


def trial_expiration(amount=2, unit="months", start=None):
    start = start or datetime.now(timezone.utc)

    if start.tzinfo is None:
        raise ValueError("La fecha debe incluir zona horaria.")

    return add_duration(start, amount, unit)
