"""Create groups, switch the active group, and edit member lists.

These functions mutate a :class:`~expense_splitter.storage.Store` in memory.
Callers decide when to write it to disk.
"""

from __future__ import annotations

import re

from expense_splitter.storage import Group, Store

_SLUG_RE = re.compile(r"[^a-z0-9]+")


class GroupError(Exception):
    """A group or member change was rejected."""


def create_group(
    store: Store,
    name: str,
    members: list[str] | None = None,
) -> Group:
    """Add a group and make it the active group.

    ``members`` is copied. A later change to the caller's list does not
    change the group.
    """

    normalized_name = normalize_group_name(name)
    if find_group_by_name(store, normalized_name) is not None:
        raise GroupError(f"A group named {normalized_name!r} already exists.")

    member_list = normalize_member_list(members)
    group_id = make_group_id(normalized_name, set(store.groups))
    group = Group(id=group_id, name=normalized_name, members=member_list, expenses=[])
    store.groups[group_id] = group
    store.active_group_id = group_id
    return group


def switch_group(store: Store, group_ref: str) -> Group:
    """Select a group by id or by name and return it."""

    if not isinstance(group_ref, str):
        raise GroupError("Group id or name must be a string.")
    ref = " ".join(group_ref.split())
    if not ref:
        raise GroupError("Group id or name cannot be blank.")

    folded = ref.casefold()
    for group in store.groups.values():
        if group.id.casefold() == folded:
            store.active_group_id = group.id
            return group

    matches = [group for group in store.groups.values() if group.name.casefold() == folded]
    if len(matches) == 1:
        store.active_group_id = matches[0].id
        return matches[0]
    if len(matches) > 1:
        raise GroupError(f"Multiple groups match {ref!r}. Switch by id.")
    raise GroupError(f"No group found for {ref!r}.")


def add_member(
    store: Store,
    member_name: str,
    group_id: str | None = None,
) -> Group:
    """Append a member to the active group, or to ``group_id`` when given."""

    group = resolve_group(store, group_id)
    cleaned = normalize_member_name(member_name)
    if any(member_key(existing) == member_key(cleaned) for existing in group.members):
        raise GroupError(f"{cleaned} is already a member of {group.name}.")
    group.members.append(cleaned)
    return group


def remove_member(
    store: Store,
    member_name: str,
    group_id: str | None = None,
) -> Group:
    """Remove a member from the active group, or from ``group_id`` when given."""

    group = resolve_group(store, group_id)
    cleaned = normalize_member_name(member_name)
    target = member_key(cleaned)
    for index, existing in enumerate(group.members):
        if member_key(existing) == target:
            del group.members[index]
            return group
    raise GroupError(f"{cleaned} is not a member of {group.name}.")


def list_groups(store: Store) -> list[Group]:
    """Return groups in insertion order."""

    return list(store.groups.values())


def resolve_group(store: Store, group_id: str | None = None) -> Group:
    """Return an explicit group, or the active group when ``group_id`` is omitted."""

    if group_id is None:
        if store.active_group_id is None:
            raise GroupError("No active group. Create or switch to a group first.")
        group = store.groups.get(store.active_group_id)
        if group is None:
            raise GroupError("Active group is missing from the store.")
        return group

    if not isinstance(group_id, str) or not group_id.strip():
        raise GroupError("Group id cannot be blank.")
    group = store.groups.get(group_id)
    if group is None:
        raise GroupError(f"No group with id {group_id!r}.")
    return group


def normalize_group_name(name: str) -> str:
    if not isinstance(name, str):
        raise GroupError("Group name must be a string.")
    cleaned = " ".join(name.split())
    if not cleaned:
        raise GroupError("Group name cannot be blank.")
    return cleaned


def normalize_member_name(name: str) -> str:
    if not isinstance(name, str):
        raise GroupError("Member name must be a string.")
    cleaned = " ".join(name.split())
    if not cleaned:
        raise GroupError("Member name cannot be blank.")
    return cleaned


def normalize_member_list(members: list[str] | None) -> list[str]:
    if members is None:
        return []
    if isinstance(members, str):
        raise GroupError("Members must be a list of names, not a single string.")
    cleaned_members: list[str] = []
    seen: set[str] = set()
    for raw in members:
        cleaned = normalize_member_name(raw)
        key = member_key(cleaned)
        if key in seen:
            raise GroupError(f"Duplicate member {cleaned!r}.")
        seen.add(key)
        cleaned_members.append(cleaned)
    return cleaned_members


def find_group_by_name(store: Store, name: str) -> Group | None:
    folded = name.casefold()
    for group in store.groups.values():
        if group.name.casefold() == folded:
            return group
    return None


def make_group_id(name: str, existing_ids: set[str]) -> str:
    """Build a lowercase id from ``name``, adding a numeric suffix on collision."""

    base = _SLUG_RE.sub("-", name.casefold()).strip("-")
    if not base:
        base = "group"
    candidate = base
    suffix = 2
    while candidate in existing_ids:
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


def member_key(name: str) -> str:
    return " ".join(name.split()).casefold()
