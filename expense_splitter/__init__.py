"""Expense splitter backend and CLI.

Group and member operations live in :mod:`expense_splitter.groups` and JSON
persistence in :mod:`expense_splitter.storage`. The interactive loop in
:mod:`expense_splitter.cli` only collects input and prints results.
"""

from expense_splitter.groups import (
    GroupError,
    add_member,
    create_group,
    list_groups,
    remove_member,
    switch_group,
)
from expense_splitter.storage import StorageError, Store, load_store, save_store

__all__ = [
    "GroupError",
    "StorageError",
    "Store",
    "add_member",
    "create_group",
    "list_groups",
    "load_store",
    "remove_member",
    "save_store",
    "switch_group",
]
