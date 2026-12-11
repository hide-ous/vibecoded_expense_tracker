"""Convert between currency text and integer cents."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation


class MoneyError(Exception):
    """An amount could not be parsed or formatted."""


def parse_amount_to_cents(text: str) -> int:
    """Parse a major-unit amount such as ``12.50`` or ``12,50`` into cents.

    At most one decimal separator is allowed, and at most two decimal places.
    """

    if not isinstance(text, str):
        raise MoneyError("Amount must be text such as 12.50.")
    cleaned = text.strip().replace(" ", "")
    if not cleaned:
        raise MoneyError("Amount cannot be blank.")
    if cleaned.count(",") + cleaned.count(".") > 1:
        raise MoneyError("Use a single decimal separator, as in 12.50.")
    normalized = cleaned.replace(",", ".")
    try:
        amount = Decimal(normalized)
    except InvalidOperation as exc:
        raise MoneyError("Amount must be a number such as 12.50.") from exc
    if amount != amount.quantize(Decimal("0.01")):
        raise MoneyError("Use at most two decimal places.")
    cents = int((amount * 100).to_integral_value())
    if cents <= 0:
        raise MoneyError("Amount must be greater than zero.")
    return cents


def format_cents(cents: int) -> str:
    """Format integer cents as a major-unit amount, such as ``-3.33``."""

    if isinstance(cents, bool) or not isinstance(cents, int):
        raise MoneyError("Cents must be an integer.")
    sign = "-" if cents < 0 else ""
    amount = abs(cents)
    return f"{sign}{amount // 100}.{amount % 100:02d}"


def format_signed_cents(cents: int) -> str:
    """Format cents with an explicit ``+`` when the balance is positive."""

    text = format_cents(cents)
    if cents > 0:
        return f"+{text}"
    return text
