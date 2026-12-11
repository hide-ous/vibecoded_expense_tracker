"""CLI tests for the group and member menu."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from expense_splitter.cli import run_cli


def scripted_input(responses: list[str]):
    remaining = iter(responses)

    def _input(prompt: str = "") -> str:
        try:
            return next(remaining)
        except StopIteration as exc:
            raise EOFError from exc

    return _input


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "expenses.json"
        self.output: list[str] = []

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run(self, responses: list[str]) -> str:
        run_cli(self.path, input_fn=scripted_input(responses), output_fn=self.output.append)
        return "\n".join(self.output)

    def test_create_switch_add_and_remove_persist_to_json(self) -> None:
        transcript = self._run(
            [
                "1",
                "Rome Trip",
                "Alice, Bob",
                "1",
                "Paris Trip",
                "Dana",
                "3",
                "Rome Trip",
                "4",
                "Charlie",
                "5",
                "bob",
                "2",
                "6",
            ]
        )

        self.assertIn("Created group Rome Trip [rome-trip]", transcript)
        self.assertIn("Created group Paris Trip [paris-trip]", transcript)
        self.assertIn("Switched to Rome Trip [rome-trip].", transcript)
        self.assertIn("Added Charlie to Rome Trip.", transcript)
        self.assertIn("Removed Bob from Rome Trip.", transcript)
        self.assertIn("* Rome Trip [rome-trip]: Alice, Charlie", transcript)
        self.assertIn("  Paris Trip [paris-trip]: Dana", transcript)

        saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(saved["active_group_id"], "rome-trip")
        self.assertEqual(saved["groups"]["rome-trip"]["members"], ["Alice", "Charlie"])
        self.assertEqual(saved["groups"]["paris-trip"]["members"], ["Dana"])
        self.assertEqual(saved["groups"]["rome-trip"]["expenses"], [])

    def test_reload_keeps_active_group_and_members(self) -> None:
        self._run(["1", "Rome Trip", "Alice", "6"])
        self.output.clear()

        transcript = self._run(["6"])
        self.assertIn("Active group: Rome Trip [rome-trip]", transcript)
        self.assertIn("Members: Alice", transcript)

    def test_add_member_with_no_group_reports_error_and_does_not_write(self) -> None:
        transcript = self._run(["4", "Alice", "6"])
        self.assertIn("No active group", transcript)
        self.assertFalse(self.path.exists())

    def test_invalid_choice_then_quit(self) -> None:
        transcript = self._run(["9", "6"])
        self.assertIn("Choose a number from 1 to 6.", transcript)
        self.assertIn("Quit.", transcript)

    def test_duplicate_member_is_reported_without_changing_file(self) -> None:
        self._run(["1", "Rome Trip", "Alice", "6"])
        original = self.path.read_text(encoding="utf-8")
        self.output.clear()

        transcript = self._run(["4", "alice", "6"])
        self.assertIn("already a member", transcript)
        self.assertEqual(self.path.read_text(encoding="utf-8"), original)

    def test_invalid_store_is_not_replaced(self) -> None:
        self.path.write_text("{", encoding="utf-8")
        transcript = self._run([])
        self.assertIn("Invalid JSON", transcript)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{")

    def test_existing_expenses_survive_member_edits(self) -> None:
        payload = {
            "active_group_id": "trip-rome",
            "groups": {
                "trip-rome": {
                    "id": "trip-rome",
                    "name": "Rome Trip",
                    "members": ["Alice"],
                    "expenses": [
                        {
                            "id": "exp_1",
                            "description": "Dinner",
                            "amount_cents": 1000,
                            "paid_by": "Alice",
                            "shared_by": ["Alice"],
                            "timestamp": "2026-12-11T09:00:00",
                            "shares_cents": {"Alice": 1000},
                        }
                    ],
                }
            },
        }
        self.path.write_text(json.dumps(payload), encoding="utf-8")
        self._run(["4", "Bob", "6"])
        saved = json.loads(self.path.read_text(encoding="utf-8"))
        group = saved["groups"]["trip-rome"]
        self.assertEqual(group["members"], ["Alice", "Bob"])
        self.assertEqual(group["expenses"][0]["description"], "Dinner")
        self.assertEqual(group["expenses"][0]["amount_cents"], 1000)


if __name__ == "__main__":
    unittest.main()
