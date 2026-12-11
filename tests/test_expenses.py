"""Equal-split expense tests."""

from __future__ import annotations

import unittest
from datetime import date

from expense_splitter.expenses import (
    ExpenseError,
    add_expense,
    equal_shares,
    list_expenses,
    normalize_timestamp,
)
from expense_splitter.groups import GroupError, create_group
from expense_splitter.money import MoneyError, parse_amount_to_cents
from expense_splitter.storage import Store


class MoneyTests(unittest.TestCase):
    def test_parse_dot_and_comma_amounts(self) -> None:
        self.assertEqual(parse_amount_to_cents("10.50"), 1050)
        self.assertEqual(parse_amount_to_cents("10,5"), 1050)
        self.assertEqual(parse_amount_to_cents(" 12 "), 1200)
        self.assertEqual(parse_amount_to_cents("0.01"), 1)

    def test_parse_rejects_blank_zero_and_extra_precision(self) -> None:
        for text in ("", "   ", "0", "0.00", "-1.00", "10.555", "1.000", "10.50.1"):
            with self.assertRaises(MoneyError):
                parse_amount_to_cents(text)


class EqualShareTests(unittest.TestCase):
    def test_remainder_goes_entirely_to_the_payer(self) -> None:
        shares = equal_shares(1000, "Alice", ["Bob", "Alice", "Charlie"])
        self.assertEqual(shares, {"Bob": 333, "Alice": 334, "Charlie": 333})
        self.assertEqual(sum(shares.values()), 1000)

    def test_exact_division_has_equal_shares(self) -> None:
        shares = equal_shares(900, "Bob", ["Alice", "Bob", "Charlie"])
        self.assertEqual(shares, {"Alice": 300, "Bob": 300, "Charlie": 300})

    def test_single_member_keeps_the_whole_amount(self) -> None:
        self.assertEqual(equal_shares(1, "Alice", ["Alice"]), {"Alice": 1})

    def test_remainder_property_for_many_amounts(self) -> None:
        names = ["Bob", "Alice", "Cara"]
        for amount in range(1, 40):
            shares = equal_shares(amount, "Alice", names)
            self.assertEqual(sum(shares.values()), amount)
            self.assertEqual(shares["Alice"] - shares["Bob"], amount % 3)
            self.assertEqual(shares["Bob"], shares["Cara"])

    def test_payer_must_be_in_the_split(self) -> None:
        with self.assertRaises(ExpenseError):
            equal_shares(100, "Alice", ["Bob"])


class AddExpenseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store()
        self.group = create_group(self.store, "Rome Trip", ["Alice", "Bob", "Charlie"])

    def test_record_subset_expense_with_canonical_names(self) -> None:
        expense = add_expense(
            self.store,
            "  Museum  tickets ",
            1000,
            " alice ",
            ["Bob", "alice"],
            timestamp="2026-12-11",
        )
        self.assertEqual(expense["id"], "exp_1")
        self.assertEqual(expense["description"], "Museum tickets")
        self.assertEqual(expense["amount_cents"], 1000)
        self.assertEqual(expense["paid_by"], "Alice")
        self.assertEqual(expense["shared_by"], ["Bob", "Alice"])
        self.assertEqual(expense["timestamp"], "2026-12-11T00:00:00")
        self.assertEqual(expense["shares_cents"], {"Bob": 500, "Alice": 500})
        self.assertEqual(list_expenses(self.store), [expense])

    def test_blank_shared_by_means_every_member(self) -> None:
        expense = add_expense(
            self.store,
            "Dinner",
            1000,
            "Alice",
            timestamp=date(2026, 12, 11),
        )
        self.assertEqual(expense["shared_by"], ["Alice", "Bob", "Charlie"])
        self.assertEqual(expense["shares_cents"]["Alice"], 334)
        self.assertEqual(sum(expense["shares_cents"].values()), 1000)

    def test_ids_increase_and_caller_list_is_not_reused(self) -> None:
        shared = ["Alice", "Bob"]
        first = add_expense(self.store, "Lunch", 200, "Bob", shared, timestamp="2026-12-11T09:00:00")
        shared.append("Charlie")
        second = add_expense(self.store, "Taxi", 300, "Alice", ["Alice"], timestamp="2026-12-11")
        self.assertEqual(first["id"], "exp_1")
        self.assertEqual(second["id"], "exp_2")
        self.assertEqual(first["shared_by"], ["Alice", "Bob"])
        self.assertEqual(self.group.expenses[0]["timestamp"], "2026-12-11T09:00:00")

    def test_expense_is_isolated_to_the_chosen_group(self) -> None:
        paris = create_group(self.store, "Paris Trip", ["Dana"])
        add_expense(self.store, "Metro", 250, "Dana", timestamp="2026-12-11")
        self.assertEqual(self.group.expenses, [])
        self.assertEqual(len(paris.expenses), 1)

    def test_explicit_group_does_not_change_the_active_group(self) -> None:
        create_group(self.store, "Paris Trip", ["Dana"])
        add_expense(
            self.store,
            "Dinner",
            300,
            "Bob",
            ["Alice", "Bob"],
            timestamp="2026-12-11",
            group_id="rome-trip",
        )
        self.assertEqual(self.store.active_group_id, "paris-trip")
        self.assertEqual(len(self.store.groups["rome-trip"].expenses), 1)

    def test_reject_payer_outside_the_split(self) -> None:
        with self.assertRaises(ExpenseError):
            add_expense(
                self.store,
                "Gift",
                900,
                "Alice",
                ["Bob", "Charlie"],
                timestamp="2026-12-11",
            )
        self.assertEqual(self.group.expenses, [])

    def test_reject_non_member_duplicate_and_blank_fields(self) -> None:
        with self.assertRaises(ExpenseError):
            add_expense(self.store, "Dinner", 100, "Dana", timestamp="2026-12-11")
        with self.assertRaises(ExpenseError):
            add_expense(
                self.store,
                "Dinner",
                100,
                "Alice",
                ["Alice", "alice"],
                timestamp="2026-12-11",
            )
        with self.assertRaises(ExpenseError):
            add_expense(self.store, "   ", 100, "Alice", timestamp="2026-12-11")
        with self.assertRaises(ExpenseError):
            add_expense(self.store, "Dinner", 0, "Alice", timestamp="2026-12-11")
        with self.assertRaises(ExpenseError):
            add_expense(self.store, "Dinner", 100, "Alice", [], timestamp="2026-12-11")
        with self.assertRaises(ExpenseError):
            add_expense(self.store, "Dinner", True, "Alice", timestamp="2026-12-11")
        self.assertEqual(self.group.expenses, [])

    def test_reject_bad_timestamp_and_missing_group(self) -> None:
        with self.assertRaises(ExpenseError):
            normalize_timestamp("11/12/2026")
        empty = Store()
        with self.assertRaises(GroupError):
            add_expense(empty, "Dinner", 100, "Alice")


if __name__ == "__main__":
    unittest.main()
