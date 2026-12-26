"""Cálculos deterministas (Decimal) de precios, impacto y plazos. El modelo no hace aritmética."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

USD_TO_EUR = Decimal("0.92")
US_CPI = Decimal("2.9")
PRICE_ALERT = Decimal("3")  # %, frente al mes anterior
EXPIRY_LEADS = (90, 30)
NOTICE_LEAD = 15
DOUBLE_APPROVAL_EUR = Decimal("150000")
CENT = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, ROUND_HALF_UP)


def to_eur(amount: Decimal, currency: str) -> Decimal:
    if currency not in {"EUR", "USD"}:
        raise ValueError(f"Moneda no admitida: {currency}")
    return amount if currency == "EUR" else money(amount * USD_TO_EUR)


def change_percentage(previous: Decimal, current: Decimal) -> Decimal:
    if previous <= 0:
        raise ValueError("El precio anterior debe ser mayor que cero")
    return (current - previous) / previous * 100


def exceeds_threshold(change: Decimal) -> bool:
    return change > PRICE_ALERT


def annual_impact(previous: Decimal, current: Decimal, monthly_volume: Decimal) -> Decimal:
    return money((current - previous) * monthly_volume * 12)


def capped_price(previous: Decimal, maximum: Decimal) -> Decimal:
    return money(previous * (1 + maximum / 100))


def notice_deadline(expiry: date, days: int) -> date:
    return expiry - timedelta(days=days)


def expiry_alert_level(expiry: date, today: date) -> int | None:
    """Aviso más próximo que corresponde (30 o 90 días), o None."""
    left = (expiry - today).days
    return min((lead for lead in EXPIRY_LEADS if 0 <= left <= lead), default=None)


def notice_alert_due(deadline: date, today: date) -> bool:
    return 0 <= (deadline - today).days <= NOTICE_LEAD


def number(value: Decimal, signed: bool = False) -> str:
    text = f"{value:+,.2f}" if signed else f"{value:,.2f}"
    if signed or value == value.to_integral_value():
        text = text.rstrip("0").rstrip(".")
    return text.replace(",", "_").replace(".", ",").replace("_", ".").replace("-", "−")


def percent(value: Decimal) -> str:
    return f"{number(value.quantize(Decimal('0.1'), ROUND_HALF_UP), signed=True)} %"
