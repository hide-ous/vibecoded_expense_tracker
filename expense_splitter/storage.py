"""Load and save the expense-splitter JSON store."""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from pathlib import Path


class StorageError(Exception):
    """The JSON store is missing required structure or cannot be read."""


@dataclass
class Group:
    """One expense group and the member names that belong to it.

    ``expenses`` is preserved so later features can record charges without
    this layer dropping them. Group management does not interpret expenses.
    """

    id: str
    name: str
    members: list[str] = field(default_factory=list)
    expenses: list[dict] = field(default_factory=list)


@dataclass
class Store:
    """All groups plus which group is currently selected."""

    groups: dict[str, Group] = field(default_factory=dict)
    active_group_id: str | None = None


def load_store(path: Path | str) -> Store:
    """Return the store at ``path``, or an empty store if the file is absent."""

    store_path = Path(path)
    if not store_path.exists():
        return Store()

    try:
        raw_text = store_path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise StorageError(f"Could not read {store_path}: {exc}") from exc

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise StorageError(f"Invalid JSON in {store_path}: {exc}") from exc

    return store_from_dict(data)


def save_store(path: Path | str, store: Store) -> None:
    """Write ``store`` as pretty-printed JSON, replacing ``path`` atomically."""

    store_path = Path(path)
    payload = store_to_dict(store)
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    store_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = store_path.with_suffix(store_path.suffix + ".tmp")
    try:
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(store_path)
    except OSError as exc:
        raise StorageError(f"Could not write {store_path}: {exc}") from exc


def store_to_dict(store: Store) -> dict:
    """Serialize ``store`` to the on-disk object shape."""

    groups: dict[str, dict] = {}
    for group_id, group in store.groups.items():
        if group.id != group_id:
            raise StorageError(
                f"Group key {group_id!r} does not match group id {group.id!r}."
            )
        groups[group_id] = {
            "id": group.id,
            "name": group.name,
            "members": list(group.members),
            "expenses": copy.deepcopy(group.expenses),
        }
    return {
        "active_group_id": store.active_group_id,
        "groups": groups,
    }


def store_from_dict(data: object) -> Store:
    """Build a :class:`Store` from decoded JSON."""

    if not isinstance(data, dict):
        raise StorageError("Store must be a JSON object.")

    raw_groups = data.get("groups", {})
    if not isinstance(raw_groups, dict):
        raise StorageError("'groups' must be a JSON object.")

    groups: dict[str, Group] = {}
    for key, raw_group in raw_groups.items():
        if not isinstance(key, str) or not key:
            raise StorageError("Group ids must be non-empty strings.")
        groups[key] = _group_from_dict(key, raw_group)

    active = data.get("active_group_id")
    if active is None:
        active_group_id = None
    elif isinstance(active, str) and active:
        if active not in groups:
            raise StorageError(
                f"active_group_id {active!r} does not match any group."
            )
        active_group_id = active
    else:
        raise StorageError("'active_group_id' must be a group id or null.")

    return Store(groups=groups, active_group_id=active_group_id)


def _group_from_dict(key: str, raw: object) -> Group:
    if not isinstance(raw, dict):
        raise StorageError(f"Group {key!r} must be a JSON object.")

    group_id = raw.get("id")
    if group_id != key:
        raise StorageError(
            f"Group key {key!r} does not match id field {group_id!r}."
        )

    name = raw.get("name")
    if not isinstance(name, str) or not name.strip():
        raise StorageError(f"Group {key!r} needs a non-blank name.")

    members = raw.get("members", [])
    if not isinstance(members, list) or not all(isinstance(m, str) for m in members):
        raise StorageError(f"Group {key!r} members must be a list of strings.")
    _reject_blank_or_duplicate_members(key, members)

    expenses = raw.get("expenses", [])
    if not isinstance(expenses, list) or not all(isinstance(item, dict) for item in expenses):
        raise StorageError(f"Group {key!r} expenses must be a list of objects.")

    return Group(
        id=group_id,
        name=name,
        members=list(members),
        expenses=copy.deepcopy(expenses),
    )


def _reject_blank_or_duplicate_members(group_id: str, members: list[str]) -> None:
    seen: set[str] = set()
    for member in members:
        key = " ".join(member.split()).casefold()
        if not key:
            raise StorageError(f"Group {group_id!r} contains a blank member name.")
        if key in seen:
            raise StorageError(
                f"Group {group_id!r} contains duplicate member {member!r}."
            )
        seen.add(key)
