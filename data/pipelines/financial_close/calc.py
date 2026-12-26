"""Herramientas de cálculo deterministas (Decimal). El modelo nunca hace aritmética."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

USD_TO_EUR = Decimal("0.92")
DEVIATION_THRESHOLD = Decimal("5")  # %, a favor o en contra
VALENCIA = ZoneInfo("Europe/Madrid")
CENT = Decimal("0.01")

# ponytail: festivos nacionales de fecha fija; Semana Santa y los locales no están.
# Si el tercer día hábil cae en esos días, añadirlos aquí.
_HOLIDAYS = {(1, 1), (1, 6), (5, 1), (8, 15), (10, 12), (11, 1), (12, 6), (12, 8), (12, 25)}


def total(amounts: Iterable[Decimal]) -> Decimal:
    return sum(amounts, Decimal("0"))


def to_eur(amount: Decimal, currency: str) -> Decimal:
    if currency == "EUR":
        return amount
    if currency == "USD":
        return (amount * USD_TO_EUR).quantize(CENT, ROUND_HALF_UP)
    raise ValueError(f"Moneda no admitida: {currency}")


def absolute_deviation(actual: Decimal, budget: Decimal) -> Decimal:
    return actual - budget


def percentage_deviation(actual: Decimal, budget: Decimal) -> Decimal | None:
    """Desviación en %, sin redondear. None si no hay presupuesto con el que comparar."""
    return None if budget == 0 else (actual - budget) / abs(budget) * 100


def is_relevant(percentage: Decimal | None) -> bool:
    return percentage is not None and abs(percentage) >= DEVIATION_THRESHOLD


def implied_unit_value(amount: Decimal, quantity: Decimal) -> Decimal:
    if quantity == 0:
        raise ValueError("La cantidad es cero")
    return (amount / quantity).quantize(CENT, ROUND_HALF_UP)


def third_business_day(year: int, month: int) -> date:
    day, found = date(year, month, 1), 0
    while True:
        if day.weekday() < 5 and (day.month, day.day) not in _HOLIDAYS:
            found += 1
            if found == 3:
                return day
        day += timedelta(days=1)


def closing_month(today: date) -> str:
    """Último mes completo antes de la fecha dada, como AAAA-MM."""
    return (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")


def close_is_due(now: datetime) -> bool:
    """True desde las 06:00 de Valencia del tercer día hábil.

    Sigue siendo True después: si el servidor estaba apagado ese día, la siguiente
    ejecución recupera el cierre (quien llama comprueba que no exista ya).
    """
    local = now.astimezone(VALENCIA)
    return local >= datetime.combine(third_business_day(local.year, local.month), time(6), VALENCIA)
