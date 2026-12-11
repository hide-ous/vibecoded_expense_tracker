"""Interactive ``input()`` loop for groups, expenses, and settlements.

The loop collects input and prints results. Splitting and settlement math
live in the backend modules. The store is written after each successful change.
"""

from __future__ import annotations

from pathlib import Path

from expense_splitter.expenses import ExpenseError, add_expense, list_expenses
from expense_splitter.groups import (
    GroupError,
    add_member,
    create_group,
    list_groups,
    remove_member,
    resolve_group,
    switch_group,
)
from expense_splitter.money import MoneyError, format_cents, format_signed_cents, parse_amount_to_cents
from expense_splitter.settlements import net_balances, simplified_settlements
from expense_splitter.storage import StorageError, Store, load_store, save_store

MENU = """\
1) Create group
2) List groups
3) Switch group
4) Add member
5) Remove member
6) Add expense
7) List expenses
8) Show balances
9) Show settlements
10) Quit"""


def main() -> None:
    """Run the splitter against ``expenses.json`` in the working directory."""

    run_cli(Path("expenses.json"))


def run_cli(
    store_path: Path | str,
    input_fn=input,
    output_fn=print,
) -> None:
    """Load ``store_path`` and handle menu choices until the user quits."""

    path = Path(store_path)
    try:
        store = load_store(path)
    except StorageError as exc:
        output_fn(f"Error: {exc}")
        return

    output_fn(f"Expense splitter. Store: {path}")
    handlers = {
        "1": lambda: _create_group(store, path, input_fn, output_fn),
        "2": lambda: _list_groups(store, output_fn),
        "3": lambda: _switch_group(store, path, input_fn, output_fn),
        "4": lambda: _add_member(store, path, input_fn, output_fn),
        "5": lambda: _remove_member(store, path, input_fn, output_fn),
        "6": lambda: _add_expense(store, path, input_fn, output_fn),
        "7": lambda: _list_expenses(store, output_fn),
        "8": lambda: _show_balances(store, output_fn),
        "9": lambda: _show_settlements(store, output_fn),
    }

    while True:
        output_fn(format_status(store))
        output_fn(MENU)
        try:
            choice = input_fn("> ").strip()
        except EOFError:
            output_fn("Quit.")
            return
        if choice == "10":
            output_fn("Quit.")
            return
        handler = handlers.get(choice)
        if handler is None:
            output_fn("Choose a number from 1 to 10.")
            continue
        handler()


def format_status(store: Store) -> str:
    """Describe the active group and its members."""

    group = None
    if store.active_group_id is not None:
        group = store.groups.get(store.active_group_id)
    if group is None:
        return "No active group."
    members = ", ".join(group.members) if group.members else "(none)"
    return f"Active group: {group.name} [{group.id}]\nMembers: {members}"


def format_group_list(store: Store) -> str:
    """List every group. The active group is marked with ``*``."""

    groups = list_groups(store)
    if not groups:
        return "No groups yet."
    lines = []
    for group in groups:
        marker = "*" if group.id == store.active_group_id else " "
        members = ", ".join(group.members) if group.members else "(none)"
        lines.append(f"{marker} {group.name} [{group.id}]: {members}")
    return "\n".join(lines)


def _create_group(store: Store, path: Path, input_fn, output_fn) -> None:
    try:
        name = input_fn("Group name: ")
        raw_members = input_fn("Members (comma-separated, or blank): ")
    except EOFError:
        output_fn("Cancelled.")
        return
    members = [part for part in raw_members.split(",") if part.strip()]
    try:
        group = create_group(store, name, members)
    except GroupError as exc:
        output_fn(f"Error: {exc}")
        return
    _save(path, store, output_fn)
    output_fn(f"Created group {group.name} [{group.id}] and switched to it.")


def _list_groups(store: Store, output_fn) -> None:
    output_fn(format_group_list(store))


def _switch_group(store: Store, path: Path, input_fn, output_fn) -> None:
    try:
        group_ref = input_fn("Group id or name: ")
    except EOFError:
        output_fn("Cancelled.")
        return
    try:
        group = switch_group(store, group_ref)
    except GroupError as exc:
        output_fn(f"Error: {exc}")
        return
    _save(path, store, output_fn)
    output_fn(f"Switched to {group.name} [{group.id}].")


def _add_member(store: Store, path: Path, input_fn, output_fn) -> None:
    try:
        member_name = input_fn("Member name: ")
    except EOFError:
        output_fn("Cancelled.")
        return
    try:
        group = add_member(store, member_name)
    except GroupError as exc:
        output_fn(f"Error: {exc}")
        return
    _save(path, store, output_fn)
    output_fn(f"Added {group.members[-1]} to {group.name}.")


def _remove_member(store: Store, path: Path, input_fn, output_fn) -> None:
    try:
        member_name = input_fn("Member name: ")
    except EOFError:
        output_fn("Cancelled.")
        return
    try:
        before = _active_members(store)
        group = remove_member(store, member_name)
    except GroupError as exc:
        output_fn(f"Error: {exc}")
        return
    removed = _removed_name(before, group.members, member_name)
    _save(path, store, output_fn)
    output_fn(f"Removed {removed} from {group.name}.")


def _active_members(store: Store) -> list[str]:
    if store.active_group_id is None:
        return []
    group = store.groups.get(store.active_group_id)
    if group is None:
        return []
    return list(group.members)


def _removed_name(before: list[str], after: list[str], fallback: str) -> str:
    after_keys = {" ".join(name.split()).casefold() for name in after}
    for name in before:
        if " ".join(name.split()).casefold() not in after_keys:
            return name
    return " ".join(fallback.split())


def _add_expense(store: Store, path: Path, input_fn, output_fn) -> None:
    try:
        description = input_fn("Description: ")
        amount_text = input_fn("Amount: ")
        payer = input_fn("Payer: ")
        shared_text = input_fn("Shared by (comma-separated, or blank for everyone): ")
        when = input_fn("Date (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS, blank for now): ")
    except EOFError:
        output_fn("Cancelled.")
        return
    shared_by = None
    if shared_text.strip():
        shared_by = [part for part in shared_text.split(",") if part.strip()]
    timestamp = when if when.strip() else None
    try:
        cents = parse_amount_to_cents(amount_text)
        expense = add_expense(
            store,
            description,
            cents,
            payer,
            shared_by,
            timestamp,
        )
    except (ExpenseError, MoneyError, GroupError) as exc:
        output_fn(f"Error: {exc}")
        return
    _save(path, store, output_fn)
    output_fn(
        f"Recorded {expense['id']} {expense['description']}: "
        f"{format_cents(expense['amount_cents'])} paid by {expense['paid_by']}."
    )


def _list_expenses(store: Store, output_fn) -> None:
    try:
        expenses = list_expenses(store)
    except GroupError as exc:
        output_fn(f"Error: {exc}")
        return
    output_fn(format_expense_list(expenses))


def _show_balances(store: Store, output_fn) -> None:
    try:
        group = resolve_group(store)
    except GroupError as exc:
        output_fn(f"Error: {exc}")
        return
    output_fn(format_balances(net_balances(group)))


def _show_settlements(store: Store, output_fn) -> None:
    try:
        group = resolve_group(store)
    except GroupError as exc:
        output_fn(f"Error: {exc}")
        return
    output_fn(format_settlements(simplified_settlements(group)))


def format_expense_list(expenses: list[dict]) -> str:
    if not expenses:
        return "No expenses yet."
    return "\n".join(format_expense(expense) for expense in expenses)


def format_expense(expense: dict) -> str:
    shared = ", ".join(expense["shared_by"])
    return (
        f"{expense['id']}  {expense['timestamp']}  {expense['description']}  "
        f"{format_cents(expense['amount_cents'])} paid by {expense['paid_by']}, "
        f"shared by {shared}"
    )


def format_balances(balances: dict[str, int]) -> str:
    if not balances:
        return "No members."
    lines = ["Balances:"]
    for name, cents in balances.items():
        lines.append(f"  {name}: {format_signed_cents(cents)}")
    return "\n".join(lines)


def format_settlements(transfers: list[dict]) -> str:
    if not transfers:
        return "All settled. No transfers."
    lines = []
    for transfer in transfers:
        lines.append(
            f"{transfer['from']} pays {transfer['to']} {format_cents(transfer['amount_cents'])}"
        )
    return "\n".join(lines)


def _save(path: Path, store: Store, output_fn) -> None:
    try:
        save_store(path, store)
    except StorageError as exc:
        output_fn(f"Error: {exc}")
