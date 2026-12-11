"""Net balances and simplified settlement transfers for one group."""

from __future__ import annotations

from expense_splitter.storage import Group


class SettlementError(Exception):
    """A stored expense is missing the fields needed to settle the group."""


def net_balances(group: Group) -> dict[str, int]:
    """Return each person's net in cents.

    Positive means the group owes that person. Negative means they owe
    the group. Current members are listed first, then anyone who appears
    only on an older expense.
    """

    totals: dict[str, int] = {}
    for index, expense in enumerate(group.expenses, start=1):
        amount, payer, shares = _expense_parts(expense, index)
        totals[payer] = totals.get(payer, 0) + amount
        for name, share in shares.items():
            totals[name] = totals.get(name, 0) - share

    ordered: dict[str, int] = {}
    for name in group.members:
        ordered[name] = totals.pop(name, 0)
    for name in sorted(totals):
        ordered[name] = totals[name]
    return ordered


def simplified_settlements(group: Group) -> list[dict[str, int | str]]:
    """Return the few direct payments that bring every balance to zero.

    Each item is ``{"from": debtor, "to": creditor, "amount_cents": cents}``.
    Creditors and debtors are matched largest-first, with names breaking ties,
    which collapses pass-through debts into direct payments.
    """

    return settle_balances(net_balances(group))


def settle_balances(balances: dict[str, int]) -> list[dict[str, int | str]]:
    """Match positive and negative balances into direct transfers."""

    creditors: list[list[str | int]] = []
    debtors: list[list[str | int]] = []
    for name, amount in balances.items():
        if isinstance(amount, bool) or not isinstance(amount, int):
            raise SettlementError(f"Balance for {name} must be integer cents.")
        if amount > 0:
            creditors.append([name, amount])
        elif amount < 0:
            debtors.append([name, -amount])

    creditors.sort(key=lambda item: (-int(item[1]), str(item[0]).casefold()))
    debtors.sort(key=lambda item: (-int(item[1]), str(item[0]).casefold()))

    transfers: list[dict[str, int | str]] = []
    debtor_index = 0
    creditor_index = 0
    while debtor_index < len(debtors) and creditor_index < len(creditors):
        debtor, debt = debtors[debtor_index]
        creditor, credit = creditors[creditor_index]
        payment = min(int(debt), int(credit))
        if payment > 0:
            transfers.append(
                {"from": str(debtor), "to": str(creditor), "amount_cents": payment}
            )
        debtors[debtor_index][1] = int(debt) - payment
        creditors[creditor_index][1] = int(credit) - payment
        if debtors[debtor_index][1] == 0:
            debtor_index += 1
        if creditors[creditor_index][1] == 0:
            creditor_index += 1
    return transfers


def _expense_parts(expense: object, index: int) -> tuple[int, str, dict]:
    if not isinstance(expense, dict):
        raise SettlementError(f"Expense {index} must be an object.")
    amount = expense.get("amount_cents")
    payer = expense.get("paid_by")
    shares = expense.get("shares_cents")
    if isinstance(amount, bool) or not isinstance(amount, int):
        raise SettlementError(f"Expense {index} needs an integer amount_cents.")
    if not isinstance(payer, str) or not payer:
        raise SettlementError(f"Expense {index} needs a payer.")
    if not isinstance(shares, dict) or not shares:
        raise SettlementError(f"Expense {index} needs shares_cents.")
    parsed: dict[str, int] = {}
    for name, share in shares.items():
        if not isinstance(name, str) or isinstance(share, bool) or not isinstance(share, int):
            raise SettlementError(f"Expense {index} has an invalid share.")
        parsed[name] = share
    return amount, payer, parsed
