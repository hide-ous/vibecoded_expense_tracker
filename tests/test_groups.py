"""In-memory tests for creating groups, switching, and editing members."""

from __future__ import annotations

import unittest

from expense_splitter.groups import (
    GroupError,
    add_member,
    create_group,
    list_groups,
    make_group_id,
    remove_member,
    switch_group,
)
from expense_splitter.storage import Store


class GroupManagementTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store()

    def test_create_group_stores_normalized_members_and_activates_it(self) -> None:
        provided = [" Alice ", "Bob"]
        group = create_group(self.store, "  Rome   Trip ", provided)
        provided.append("Charlie")

        self.assertEqual(group.id, "rome-trip")
        self.assertEqual(group.name, "Rome Trip")
        self.assertEqual(group.members, ["Alice", "Bob"])
        self.assertEqual(group.expenses, [])
        self.assertEqual(self.store.active_group_id, "rome-trip")
        self.assertEqual(list_groups(self.store), [group])

    def test_create_group_without_members(self) -> None:
        group = create_group(self.store, "Solo")
        self.assertEqual(group.members, [])
        self.assertEqual(self.store.active_group_id, "solo")

    def test_second_group_becomes_active_without_changing_the_first(self) -> None:
        first = create_group(self.store, "Rome Trip", ["Alice"])
        second = create_group(self.store, "Paris Trip", ["Dana"])

        self.assertEqual(self.store.active_group_id, second.id)
        self.assertEqual(first.members, ["Alice"])
        self.assertEqual(second.members, ["Dana"])

    def test_slug_collision_gets_numeric_suffix(self) -> None:
        create_group(self.store, "Rome Trip")
        other = create_group(self.store, "Rome-Trip")
        self.assertEqual(other.id, "rome-trip-2")

    def test_punctuation_only_name_uses_group_id(self) -> None:
        first = create_group(self.store, "!!!")
        second = create_group(self.store, "???")
        self.assertEqual(first.id, "group")
        self.assertEqual(second.id, "group-2")

    def test_make_group_id_avoids_existing_ids(self) -> None:
        self.assertEqual(make_group_id("Trip", {"trip", "trip-2"}), "trip-3")

    def test_reject_blank_group_name(self) -> None:
        with self.assertRaises(GroupError):
            create_group(self.store, "   ")
        self.assertEqual(self.store.groups, {})

    def test_reject_duplicate_group_name(self) -> None:
        create_group(self.store, "Rome Trip")
        with self.assertRaises(GroupError):
            create_group(self.store, "rome trip")
        self.assertEqual(len(self.store.groups), 1)

    def test_reject_duplicate_members_on_create(self) -> None:
        with self.assertRaises(GroupError):
            create_group(self.store, "Rome Trip", ["Alice", " alice "])
        self.assertEqual(self.store.groups, {})

    def test_reject_members_passed_as_string(self) -> None:
        with self.assertRaises(GroupError):
            create_group(self.store, "Rome Trip", "Alice")  # type: ignore[arg-type]

    def test_switch_by_id_and_by_name(self) -> None:
        rome = create_group(self.store, "Rome Trip", ["Alice"])
        paris = create_group(self.store, "Paris Trip", ["Dana"])

        switched = switch_group(self.store, "rome-trip")
        self.assertIs(switched, rome)
        self.assertEqual(self.store.active_group_id, rome.id)

        switched = switch_group(self.store, "  paris trip ")
        self.assertIs(switched, paris)
        self.assertEqual(self.store.active_group_id, paris.id)

    def test_switch_unknown_group(self) -> None:
        create_group(self.store, "Rome Trip")
        with self.assertRaises(GroupError):
            switch_group(self.store, "Lisbon")
        self.assertEqual(self.store.active_group_id, "rome-trip")

    def test_switch_blank_reference(self) -> None:
        with self.assertRaises(GroupError):
            switch_group(self.store, "  ")

    def test_add_member_to_active_group(self) -> None:
        create_group(self.store, "Rome Trip", ["Alice"])
        create_group(self.store, "Paris Trip", ["Dana"])
        switch_group(self.store, "Rome Trip")

        group = add_member(self.store, "  Charlie  ")
        self.assertEqual(group.members, ["Alice", "Charlie"])
        self.assertEqual(self.store.groups["paris-trip"].members, ["Dana"])

    def test_add_member_to_explicit_group_does_not_change_active_group(self) -> None:
        create_group(self.store, "Rome Trip", ["Alice"])
        create_group(self.store, "Paris Trip", ["Dana"])

        add_member(self.store, "Bob", group_id="rome-trip")
        self.assertEqual(self.store.active_group_id, "paris-trip")
        self.assertEqual(self.store.groups["rome-trip"].members, ["Alice", "Bob"])

    def test_add_duplicate_member_is_rejected(self) -> None:
        create_group(self.store, "Rome Trip", ["Alice"])
        with self.assertRaises(GroupError):
            add_member(self.store, "ALICE")
        self.assertEqual(self.store.groups["rome-trip"].members, ["Alice"])

    def test_add_blank_member_is_rejected(self) -> None:
        create_group(self.store, "Rome Trip")
        with self.assertRaises(GroupError):
            add_member(self.store, "   ")
        self.assertEqual(self.store.groups["rome-trip"].members, [])

    def test_add_member_without_active_group(self) -> None:
        with self.assertRaises(GroupError):
            add_member(self.store, "Alice")

    def test_remove_member_matches_case_insensitively(self) -> None:
        create_group(self.store, "Rome Trip", ["Alice", "Bob"])
        group = remove_member(self.store, " bob ")
        self.assertEqual(group.members, ["Alice"])

    def test_remove_unknown_member(self) -> None:
        create_group(self.store, "Rome Trip", ["Alice"])
        with self.assertRaises(GroupError):
            remove_member(self.store, "Bob")
        self.assertEqual(self.store.groups["rome-trip"].members, ["Alice"])

    def test_remove_from_one_group_leaves_the_other_intact(self) -> None:
        create_group(self.store, "Rome Trip", ["Alice", "Bob"])
        create_group(self.store, "Paris Trip", ["Alice"])
        remove_member(self.store, "Alice")
        self.assertEqual(self.store.groups["paris-trip"].members, [])
        self.assertEqual(self.store.groups["rome-trip"].members, ["Alice", "Bob"])

    def test_member_order_follows_insertion(self) -> None:
        create_group(self.store, "Rome Trip", ["Charlie", "Alice"])
        add_member(self.store, "Bob")
        self.assertEqual(
            self.store.groups["rome-trip"].members,
            ["Charlie", "Alice", "Bob"],
        )

    def test_remove_from_missing_explicit_group(self) -> None:
        with self.assertRaises(GroupError):
            remove_member(self.store, "Alice", group_id="nope")


if __name__ == "__main__":
    unittest.main()
