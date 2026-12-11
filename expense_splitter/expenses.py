"""Record equal-split expenses on the active group."""

from __future__ import annotations

from datetime import date, datetime

from expense_splitter.groups import (
    GroupError,
    member_key,
    normalize_member_name,
    resolve_group,
)
from expense_splitter.storage import Store

class ExpenseError(Exception):
    """An expense could not be recorded."""


def add_expense(
    store: Store,
    description: str,
    amount_cents: int,
    paid_by: str,
    shared_by: list[str] | None = None,
    timestamp: str | datetime | date | None = None,
    group_id: str | None = None,
) -> dict:
    """Append an equal-split expense and return the stored record.

    The payer's share absorbs the leftover cents so the shares add up to
    ``amount_cents``. ``shared_by`` defaults to every current member.
    ``GroupError`` is raised when no group is selected.
    """

    group = resolve_group(store, group_id)
    cleaned_description = _normalize_description(description)
    cents = _require_positive_cents(amount_cents)
    payer = _canonical_member(group.members, paid_by, group.name)
    split_with = _resolve_shared_by(group.members, group.name, shared_by, payer)
    shares = equal_shares(cents, payer, split_with)
    expense = {
        "id": next_expense_id(group.expenses),
        "description": cleaned_description,
        "amount_cents": cents,
        "paid_by": payer,
        "shared_by": split_with,
        "timestamp": normalize_timestamp(timestamp),
        "shares_cents": shares,
    }
    group.expenses.append(expense)
    return expense


def list_expenses(store: Store, group_id: str | None = None) -> list[dict]:
    """Return the active group's expenses in recorded order."""

    group = resolve_group(store, group_id)
    return list(group.expenses)


def equal_shares(amount_cents: int, paid_by: str, shared_by: list[str]) -> dict[str, int]:
    """Split ``amount_cents`` equally, giving leftover cents to ``paid_by``."""

    count = len(shared_by)
    if count == 0:
        raise ExpenseError("Choose at least one member to share the expense.")
    if paid_by not in shared_by:
        raise ExpenseError(f"{paid_by} must be included in the split.")
    base, remainder = divmod(amount_cents, count)
    shares = {name: base for name in shared_by}
    shares[paid_by] += remainder
    return shares


def next_expense_id(expenses: list[dict]) -> str:
    """Return the next ``exp_N`` id after the highest existing numeric id."""

    highest = 0
    for expense in expenses:
        expense_id = expense.get("id")
        if not isinstance(expense_id, str) or not expense_id.startswith("exp_"):
            continue
        suffix = expense_id[4:]
        if suffix.isdigit():
            highest = max(highest, int(suffix))
    return f"exp_{highest + 1}"


def normalize_timestamp(value: str | datetime | date | None) -> str:
    """Return a timestamp like ``2026-12-11T09:00:00``.

    A missing value uses the current local time. A date uses midnight.
    """

    if value is None or (isinstance(value, str) and not value.strip()):
        return datetime.now().replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%S")
    if isinstance(value, datetime):
        return value.replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%S")
    if isinstance(value, date):
        return f"{value.isoformat()}T00:00:00"
    if not isinstance(value, str):
        raise ExpenseError("Date must be YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS.")
    text = value.strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            parsed = datetime.strptime(text, fmt)
        except ValueError:
            continue
        return parsed.strftime("%Y-%m-%dT%H:%M:%S")
    raise ExpenseError("Date must be YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS.")


def _normalize_description(description: str) -> str:
    if not isinstance(description, str):
        raise ExpenseError("Description must be text.")
    cleaned = " ".join(description.split())
    if not cleaned:
        raise ExpenseError("Description cannot be blank.")
    return cleaned


def _require_positive_cents(amount_cents: int) -> int:
    if isinstance(amount_cents, bool) or not isinstance(amount_cents, int):
        raise ExpenseError("Amount must be a positive number of cents.")
    if amount_cents <= 0:
        raise ExpenseError("Amount must be greater than zero.")
    return amount_cents


def _canonical_member(members: list[str], name: str, group_name: str) -> str:
    try:
        cleaned = normalize_member_name(name)
    except GroupError as exc:
        raise ExpenseError(str(exc)) from exc
    target = member_key(cleaned)
    for member in members:
        if member_key(member) == target:
            return member
    raise ExpenseError(f"{cleaned} is not a member of {group_name}.")


def _resolve_shared_by(
    members: list[str],
    group_name: str,
    shared_by: list[str] | None,
    payer: str,
) -> list[str]:
    if shared_by is None:
        names = list(members)
    else:
        if isinstance(shared_by, str):
            raise ExpenseError("Shared-by must be a list of member names.")
        names = []
        seen: set[str] = set()
        for raw in shared_by:
            member = _canonical_member(members, raw, group_name)
            key = member_key(member)
            if key in seen:
                raise ExpenseError(f"Duplicate member {member!r} in the split.")
            seen.add(key)
            names.append(member)
    if not names:
        raise ExpenseError("Choose at least one member to share the expense.")
    if payer not in names:
        raise ExpenseError(
            f"{payer} must be included in the split so the rounding remainder has a share."
        )
    return names
