"""Interactive ``input()`` loop for groups and members.

The loop does not interpret balances or expenses. It calls the group API and
persists the store after each successful change.
"""

from __future__ import annotations

from pathlib import Path

from expense_splitter.groups import (
    GroupError,
    add_member,
    create_group,
    list_groups,
    remove_member,
    switch_group,
)
from expense_splitter.storage import StorageError, Store, load_store, save_store

MENU = """\
1) Create group
2) List groups
3) Switch group
4) Add member
5) Remove member
6) Quit"""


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
    }

    while True:
        output_fn(format_status(store))
        output_fn(MENU)
        try:
            choice = input_fn("> ").strip()
        except EOFError:
            output_fn("Quit.")
            return
        if choice == "6":
            output_fn("Quit.")
            return
        handler = handlers.get(choice)
        if handler is None:
            output_fn("Choose a number from 1 to 6.")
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


def _save(path: Path, store: Store, output_fn) -> None:
    try:
        save_store(path, store)
    except StorageError as exc:
        output_fn(f"Error: {exc}")
