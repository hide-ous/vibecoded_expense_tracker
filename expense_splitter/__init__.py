"""Expense splitter backend and CLI.

Group and member operations live in :mod:`expense_splitter.groups`, expenses in
:mod:`expense_splitter.expenses`, settlements in :mod:`expense_splitter.settlements`,
and JSON persistence in :mod:`expense_splitter.storage`. The interactive loop in
:mod:`expense_splitter.cli` only collects input and prints results.
"""

from expense_splitter.expenses import ExpenseError, add_expense, equal_shares, list_expenses
from expense_splitter.groups import (
    GroupError,
    add_member,
    create_group,
    list_groups,
    remove_member,
    switch_group,
)
from expense_splitter.money import format_cents, parse_amount_to_cents
from expense_splitter.settlements import net_balances, simplified_settlements
from expense_splitter.storage import StorageError, Store, load_store, save_store

__all__ = [
    "ExpenseError",
    "GroupError",
    "StorageError",
    "Store",
    "add_expense",
    "add_member",
    "create_group",
    "equal_shares",
    "format_cents",
    "list_expenses",
    "list_groups",
    "load_store",
    "net_balances",
    "parse_amount_to_cents",
    "remove_member",
    "save_store",
    "simplified_settlements",
    "switch_group",
]
