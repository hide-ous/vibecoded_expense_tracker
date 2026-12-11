"""Minimal Streamlit UI for the expense splitter.

Run from the project directory:

    streamlit run app.py

Expenses are stored in ``expenses.json`` in the working directory. Set
``EXPENSE_STORE`` to use a different JSON file.
"""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

from expense_splitter.expenses import ExpenseError, add_expense, list_expenses
from expense_splitter.groups import (
    GroupError,
    add_member,
    create_group,
    remove_member,
    switch_group,
)
from expense_splitter.money import MoneyError, format_cents, format_signed_cents, parse_amount_to_cents
from expense_splitter.settlements import SettlementError, net_balances, simplified_settlements
from expense_splitter.storage import StorageError, load_store, save_store


def store_path() -> Path:
    override = os.environ.get("EXPENSE_STORE")
    if override:
        return Path(override)
    return Path("expenses.json")


def main() -> None:
    st.set_page_config(page_title="Expense Splitter", layout="centered")
    path = store_path()
    st.title("Expense splitter")
    st.caption(f"Store: {path}")

    try:
        store = load_store(path)
    except StorageError as exc:
        st.error(str(exc))
        st.stop()

    _render_sidebar(store, path)
    group = store.groups.get(store.active_group_id) if store.active_group_id else None
    if group is None:
        st.info("Create a group in the sidebar to start recording expenses.")
        return

    st.header(group.name)
    members = ", ".join(group.members) if group.members else "(none)"
    st.write(f"Members: {members}")
    _render_member_editor(store, path, group)
    st.divider()
    _render_expense_form(store, path, group)
    st.subheader("Expenses")
    _render_expenses(store, group.id)
    st.divider()
    _render_settlement(group)


def _render_sidebar(store, path: Path) -> None:
    st.sidebar.header("Groups")
    group_ids = list(store.groups)
    if group_ids:
        current = store.active_group_id if store.active_group_id in store.groups else group_ids[0]
        selected = st.sidebar.selectbox(
            "Active group",
            group_ids,
            index=group_ids.index(current),
            format_func=lambda group_id: store.groups[group_id].name,
        )
        if selected != store.active_group_id:
            switch_group(store, selected)
            if _persist(path, store):
                st.rerun()

    with st.sidebar.form("create_group"):
        name = st.text_input("New group name")
        raw_members = st.text_input("Members (comma-separated)")
        create_submitted = st.form_submit_button("Create group")
    if create_submitted:
        members = [part for part in raw_members.split(",") if part.strip()]
        try:
            create_group(store, name, members)
        except GroupError as exc:
            st.sidebar.error(str(exc))
        elif _persist(path, store):
            st.rerun()

    group = store.groups.get(store.active_group_id) if store.active_group_id else None
    if group is None:
        return
    with st.sidebar.form("add_member"):
        member_name = st.text_input("Add member")
        add_submitted = st.form_submit_button("Add member")
    if add_submitted:
        try:
            add_member(store, member_name)
        except GroupError as exc:
            st.sidebar.error(str(exc))
        elif _persist(path, store):
            st.rerun()


def _render_member_editor(store, path: Path, group) -> None:
    if not group.members:
        return
    selected = st.selectbox("Remove member", group.members, key=f"remove-{group.id}")
    if st.button("Remove member"):
        try:
            remove_member(store, selected)
        except GroupError as exc:
            st.error(str(exc))
        elif _persist(path, store):
            st.rerun()


def _render_expense_form(store, path: Path, group) -> None:
    st.subheader("Add expense")
    if not group.members:
        st.info("Add a member before recording an expense.")
        return
    with st.form("add_expense"):
        description = st.text_input("Description")
        amount_text = st.text_input("Amount", placeholder="12.50")
        payer = st.selectbox("Paid by", group.members)
        shared_by = st.multiselect(
            "Shared by",
            group.members,
            default=list(group.members),
        )
        when = st.date_input("Date")
        submitted = st.form_submit_button("Record expense")
    if not submitted:
        return
    try:
        cents = parse_amount_to_cents(amount_text)
        expense = add_expense(
            store,
            description,
            cents,
            payer,
            shared_by,
            when,
        )
    except (ExpenseError, MoneyError, GroupError) as exc:
        st.error(str(exc))
        return
    if _persist(path, store):
        st.rerun()


def _render_expenses(store, group_id: str) -> None:
    expenses = list_expenses(store, group_id)
    if not expenses:
        st.write("No expenses yet.")
        return
    rows = []
    for expense in expenses:
        shares = ", ".join(
            f"{name} {format_cents(share)}" for name, share in expense["shares_cents"].items()
        )
        rows.append(
            {
                "Date": expense["timestamp"][:10],
                "Description": expense["description"],
                "Amount": format_cents(expense["amount_cents"]),
                "Paid by": expense["paid_by"],
                "Shared by": ", ".join(expense["shared_by"]),
                "Shares": shares,
            }
        )
    st.dataframe(rows, hide_index=True, use_container_width=True)


def _render_settlement(group) -> None:
    left, right = st.columns(2)
    try:
        balances = net_balances(group)
        transfers = simplified_settlements(group)
    except SettlementError as exc:
        st.error(str(exc))
        return
    with left:
        st.subheader("Balances")
        st.caption("Positive means the group owes this person.")
        balance_rows = [
            {"Member": name, "Balance": format_signed_cents(cents)}
            for name, cents in balances.items()
        ]
        st.dataframe(balance_rows, hide_index=True, use_container_width=True)
    with right:
        st.subheader("Settlements")
        if not transfers:
            st.write("All settled. No transfers.")
            return
        for transfer in transfers:
            st.write(
                f"{transfer['from']} pays {transfer['to']} "
                f"{format_cents(transfer['amount_cents'])}"
            )


def _persist(path: Path, store) -> bool:
    try:
        save_store(path, store)
    except StorageError as exc:
        st.error(str(exc))
        return False
    return True


if __name__ == "__main__":
    main()
else:
    main()
