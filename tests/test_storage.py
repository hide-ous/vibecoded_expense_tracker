"""JSON load/save tests for groups and members."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from expense_splitter.storage import StorageError, load_store, save_store


SPEC_EXAMPLE = {
    "groups": {
        "trip-rome": {
            "id": "trip-rome",
            "name": "Rome Trip",
            "members": ["Alice", "Bob", "Charlie"],
            "expenses": [
                {
                    "id": "exp_1",
                    "description": "Dinner",
                    "amount_cents": 1000,
                    "paid_by": "Alice",
                    "shared_by": ["Alice", "Bob", "Charlie"],
                    "timestamp": "2026-12-11T09:00:00",
                    "shares_cents": {
                        "Alice": 400,
                        "Bob": 300,
                        "Charlie": 300,
                    },
                }
            ],
        }
    }
}


class StorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "expenses.json"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_missing_file_returns_empty_store(self) -> None:
        store = load_store(self.path)
        self.assertEqual(store.groups, {})
        self.assertIsNone(store.active_group_id)

    def test_load_spec_example_keeps_members_and_expenses(self) -> None:
        self.path.write_text(json.dumps(SPEC_EXAMPLE), encoding="utf-8")
        store = load_store(self.path)
        group = store.groups["trip-rome"]
        self.assertIsNone(store.active_group_id)
        self.assertEqual(group.name, "Rome Trip")
        self.assertEqual(group.members, ["Alice", "Bob", "Charlie"])
        self.assertEqual(group.expenses, SPEC_EXAMPLE["groups"]["trip-rome"]["expenses"])

    def test_roundtrip_persists_groups_members_and_active_group(self) -> None:
        self.path.write_text(json.dumps(SPEC_EXAMPLE), encoding="utf-8")
        store = load_store(self.path)
        store.active_group_id = "trip-rome"
        save_store(self.path, store)

        reloaded = load_store(self.path)
        self.assertEqual(reloaded.active_group_id, "trip-rome")
        group = reloaded.groups["trip-rome"]
        self.assertEqual(group.members, ["Alice", "Bob", "Charlie"])
        self.assertEqual(group.expenses[0]["amount_cents"], 1000)
        self.assertEqual(group.expenses[0]["shares_cents"]["Alice"], 400)

        text = self.path.read_text(encoding="utf-8")
        self.assertTrue(text.endswith("\n"))
        self.assertIn('"active_group_id"', text)

    def test_save_creates_parent_directory(self) -> None:
        nested = Path(self.tmp.name) / "nested" / "expenses.json"
        store = load_store(nested)
        save_store(nested, store)
        self.assertTrue(nested.exists())
        self.assertEqual(load_store(nested).groups, {})

    def test_load_rejects_invalid_json(self) -> None:
        self.path.write_text("{", encoding="utf-8")
        with self.assertRaises(StorageError):
            load_store(self.path)

    def test_load_rejects_non_object(self) -> None:
        self.path.write_text("[]", encoding="utf-8")
        with self.assertRaises(StorageError):
            load_store(self.path)

    def test_load_rejects_unknown_active_group(self) -> None:
        self.path.write_text(
            json.dumps({"active_group_id": "missing", "groups": {}}),
            encoding="utf-8",
        )
        with self.assertRaises(StorageError):
            load_store(self.path)

    def test_load_rejects_duplicate_members(self) -> None:
        payload = {
            "groups": {
                "trip": {
                    "id": "trip",
                    "name": "Trip",
                    "members": ["Alice", "alice"],
                    "expenses": [],
                }
            }
        }
        self.path.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaises(StorageError):
            load_store(self.path)

    def test_load_rejects_mismatched_group_id(self) -> None:
        payload = {
            "groups": {
                "trip": {
                    "id": "other",
                    "name": "Trip",
                    "members": [],
                    "expenses": [],
                }
            }
        }
        self.path.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaises(StorageError):
            load_store(self.path)

    def test_load_does_not_share_expense_objects_with_file_parse(self) -> None:
        self.path.write_text(json.dumps(SPEC_EXAMPLE), encoding="utf-8")
        store = load_store(self.path)
        store.groups["trip-rome"].expenses[0]["amount_cents"] = 5
        fresh = load_store(self.path)
        self.assertEqual(fresh.groups["trip-rome"].expenses[0]["amount_cents"], 1000)

    def test_member_lists_stay_isolated_across_groups(self) -> None:
        payload = {
            "active_group_id": "rome",
            "groups": {
                "rome": {
                    "id": "rome",
                    "name": "Rome",
                    "members": ["Alice"],
                    "expenses": [],
                },
                "paris": {
                    "id": "paris",
                    "name": "Paris",
                    "members": ["Dana"],
                    "expenses": [],
                },
            },
        }
        self.path.write_text(json.dumps(payload), encoding="utf-8")
        store = load_store(self.path)
        store.groups["rome"].members.append("Bob")
        save_store(self.path, store)
        reloaded = load_store(self.path)
        self.assertEqual(reloaded.groups["rome"].members, ["Alice", "Bob"])
        self.assertEqual(reloaded.groups["paris"].members, ["Dana"])


if __name__ == "__main__":
    unittest.main()
