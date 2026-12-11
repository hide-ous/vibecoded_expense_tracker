"""Net balance and simplified settlement tests."""

from __future__ import annotations

import unittest

from expense_splitter.expenses import add_expense
from expense_splitter.groups import create_group, remove_member
from expense_splitter.settlements import (
    SettlementError,
    net_balances,
    settle_balances,
    simplified_settlements,
)
from expense_splitter.storage import Store


def _cleared(balances: dict[str, int], transfers: list[dict]) -> dict[str, int]:
    result = dict(balances)
    for transfer in transfers:
        result[transfer["from"]] += transfer["amount_cents"]
        result[transfer["to"]] -= transfer["amount_cents"]
    return result


class SettlementTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store()

    def test_equal_split_remainder_settles_with_two_payments(self) -> None:
        group = create_group(self.store, "Rome Trip", ["Alice", "Bob", "Charlie"])
        add_expense(self.store, "Dinner", 1000, "Alice", timestamp="2026-12-11T09:00:00")

        balances = net_balances(group)
        self.assertEqual(balances, {"Alice": 666, "Bob": -333, "Charlie": -333})
        transfers = simplified_settlements(group)
        self.assertEqual(
            transfers,
            [
                {"from": "Bob", "to": "Alice", "amount_cents": 333},
                {"from": "Charlie", "to": "Alice", "amount_cents": 333},
            ],
        )
        self.assertTrue(all(amount == 0 for amount in _cleared(balances, transfers).values()))

    def test_subset_split_leaves_uninvolved_member_at_zero(self) -> None:
        group = create_group(self.store, "Rome Trip", ["Alice", "Bob", "Charlie"])
        add_expense(
            self.store,
            "Taxi",
            1000,
            "Alice",
            ["Alice", "Bob"],
            timestamp="2026-12-11",
        )
        self.assertEqual(net_balances(group), {"Alice": 500, "Bob": -500, "Charlie": 0})
        self.assertEqual(
            simplified_settlements(group),
            [{"from": "Bob", "to": "Alice", "amount_cents": 500}],
        )

    def test_pass_through_debt_collapses_to_one_payment(self) -> None:
        group = create_group(self.store, "Rome Trip", ["Alice", "Bob", "Charlie"])
        add_expense(self.store, "Lunch", 3000, "Alice", ["Alice", "Bob"], timestamp="2026-12-11")
        add_expense(self.store, "Taxi", 3000, "Bob", ["Bob", "Charlie"], timestamp="2026-12-11")

        self.assertEqual(net_balances(group), {"Alice": 1500, "Bob": 0, "Charlie": -1500})
        self.assertEqual(
            simplified_settlements(group),
            [{"from": "Charlie", "to": "Alice", "amount_cents": 1500}],
        )

    def test_one_debtor_pays_each_creditor(self) -> None:
        balances = {"Alice": 100, "Bob": 100, "Charlie": -200}
        transfers = settle_balances(balances)
        self.assertEqual(
            transfers,
            [
                {"from": "Charlie", "to": "Alice", "amount_cents": 100},
                {"from": "Charlie", "to": "Bob", "amount_cents": 100},
            ],
        )
        self.assertTrue(all(amount == 0 for amount in _cleared(balances, transfers).values()))

    def test_stored_unequal_shares_are_used_as_written(self) -> None:
        group = create_group(self.store, "Rome Trip", ["Alice", "Bob", "Charlie"])
        group.expenses.append(
            {
                "id": "exp_1",
                "description": "Dinner",
                "amount_cents": 1000,
                "paid_by": "Alice",
                "shared_by": ["Alice", "Bob", "Charlie"],
                "timestamp": "2026-12-11T09:00:00",
                "shares_cents": {"Alice": 400, "Bob": 300, "Charlie": 300},
            }
        )
        self.assertEqual(net_balances(group), {"Alice": 600, "Bob": -300, "Charlie": -300})
        self.assertEqual(
            simplified_settlements(group),
            [
                {"from": "Bob", "to": "Alice", "amount_cents": 300},
                {"from": "Charlie", "to": "Alice", "amount_cents": 300},
            ],
        )

    def test_removed_member_remains_in_the_balance(self) -> None:
        group = create_group(self.store, "Rome Trip", ["Alice", "Bob"])
        add_expense(self.store, "Dinner", 1000, "Alice", timestamp="2026-12-11")
        remove_member(self.store, "Bob")
        self.assertEqual(net_balances(group), {"Alice": 500, "Bob": -500})

    def test_no_expenses_means_nothing_to_settle(self) -> None:
        group = create_group(self.store, "Rome Trip", ["Alice", "Bob"])
        self.assertEqual(net_balances(group), {"Alice": 0, "Bob": 0})
        self.assertEqual(simplified_settlements(group), [])

    def test_solo_expense_is_already_settled(self) -> None:
        group = create_group(self.store, "Rome Trip", ["Alice"])
        add_expense(self.store, "Coffee", 250, "Alice", timestamp="2026-12-11")
        self.assertEqual(net_balances(group), {"Alice": 0})
        self.assertEqual(simplified_settlements(group), [])

    def test_groups_settle_independently(self) -> None:
        rome = create_group(self.store, "Rome Trip", ["Alice", "Bob"])
        add_expense(self.store, "Dinner", 1000, "Alice", timestamp="2026-12-11")
        paris = create_group(self.store, "Paris Trip", ["Dana", "Eve"])
        add_expense(self.store, "Metro", 400, "Dana", timestamp="2026-12-11")

        self.assertEqual(
            simplified_settlements(rome),
            [{"from": "Bob", "to": "Alice", "amount_cents": 500}],
        )
        self.assertEqual(
            simplified_settlements(paris),
            [{"from": "Eve", "to": "Dana", "amount_cents": 200}],
        )

    def test_malformed_expense_is_rejected(self) -> None:
        group = create_group(self.store, "Rome Trip", ["Alice"])
        group.expenses.append({"id": "exp_1", "description": "Broken"})
        with self.assertRaises(SettlementError):
            net_balances(group)


if __name__ == "__main__":
    unittest.main()
