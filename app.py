import streamlit as st
from pathlib import Path
from datetime import datetime

from expense_splitter.expenses import ExpenseError, add_expense, list_expenses
from expense_splitter.groups import (
    GroupError,
    add_member,
    create_group,
    list_groups,
    remove_member,
    resolve_group,
    switch_group,
)
from expense_splitter.money import MoneyError, format_cents, format_signed_cents, parse_amount_to_cents
from expense_splitter.settlements import net_balances, simplified_settlements
from expense_splitter.storage import StorageError, load_store, save_store, Store

STORE_PATH = Path("expenses.json")

def load_data():
    try:
        return load_store(STORE_PATH)
    except StorageError as e:
        st.error(f"Error loading store: {e}")
        return Store()

def save_data(store):
    try:
        save_store(STORE_PATH, store)
    except StorageError as e:
        st.error(f"Error saving store: {e}")

def main():
    st.set_page_config(page_title="Expense Splitter", layout="wide")
    st.title("💸 Expense Splitter")

    store = load_data()

    # --- Sidebar: Group Management ---
    st.sidebar.header("Groups")
    
    all_groups = list_groups(store)
    group_options = {f"{g.name} [{g.id}]": g.id for g in all_groups}
    
    current_active_id = store.active_group_id
    default_index = 0
    if current_active_id:
        for i, g in enumerate(all_groups):
            if g.id == current_active_id:
                default_index = i
                break
    
    if all_groups:
        selected_group_label = st.sidebar.selectbox(
            "Switch Group",
            options=list(group_options.keys()),
            index=default_index,
            key="group_selector"
        )
        selected_group_id = group_options[selected_group_label]
        
        if selected_group_id != store.active_group_id:
            try:
                switch_group(store, selected_group_id)
                save_data(store)
                st.rerun()
            except GroupError as e:
                st.sidebar.error(e)
    else:
        st.sidebar.info("No groups created yet.")

    with st.sidebar.expander("Create New Group"):
        new_group_name = st.text_input("Group Name")
        new_group_members = st.text_input("Initial Members (comma-separated)")
        if st.button("Create Group"):
            if new_group_name:
                members = [m.strip() for m in new_group_members.split(",") if m.strip()]
                try:
                    create_group(store, new_group_name, members)
                    save_data(store)
                    st.success(f"Group '{new_group_name}' created!")
                    st.rerun()
                except GroupError as e:
                    st.error(e)
            else:
                st.warning("Group name is required.")

    # --- Main Area ---
    if not store.active_group_id:
        st.info("Please select or create a group in the sidebar to get started.")
        return

    active_group = store.groups[store.active_group_id]
    st.subheader(f"Active Group: {active_group.name}")

    tab1, tab2, tab3, tab4 = st.tabs(["Expenses", "Members", "Balances", "Settlements"])

    # --- Tab 1: Expenses ---
    with tab1:
        st.write("### Record New Expense")
        with st.form("add_expense_form", clear_on_submit=True):
            col1, col2 = st.columns(2)
            with col1:
                desc = st.text_input("Description")
                amount = st.text_input("Amount (e.g. 10.50)")
            with col2:
                payer = st.selectbox("Paid By", options=active_group.members)
                date_str = st.text_input("Date (YYYY-MM-DD, blank for now)")
            
            shared_by = st.multiselect("Shared By (blank for everyone)", options=active_group.members)
            
            submitted = st.form_submit_button("Add Expense")
            if submitted:
                try:
                    cents = parse_amount_to_cents(amount)
                    # if shared_by is empty, add_expense handles it as all members
                    add_expense(
                        store,
                        desc,
                        cents,
                        payer,
                        shared_by if shared_by else None,
                        date_str if date_str.strip() else None
                    )
                    save_data(store)
                    st.success("Expense added!")
                    st.rerun()
                except (ExpenseError, MoneyError, GroupError) as e:
                    st.error(e)

        st.write("### Expense History")
        expenses = list_expenses(store)
        if expenses:
            display_expenses = []
            for e in reversed(expenses):
                display_expenses.append({
                    "ID": e["id"],
                    "Date": e["timestamp"],
                    "Description": e["description"],
                    "Amount": format_cents(e["amount_cents"]),
                    "Payer": e["paid_by"],
                    "Shared By": ", ".join(e["shared_by"])
                })
            st.table(display_expenses)
        else:
            st.info("No expenses yet.")

    # --- Tab 2: Members ---
    with tab2:
        st.write("### Manage Members")
        col1, col2 = st.columns(2)
        with col1:
            new_member = st.text_input("New Member Name")
            if st.button("Add Member"):
                if new_member:
                    try:
                        add_member(store, new_member)
                        save_data(store)
                        st.success(f"Added {new_member}")
                        st.rerun()
                    except GroupError as e:
                        st.error(e)
        
        with col2:
            if active_group.members:
                member_to_remove = st.selectbox("Remove Member", options=active_group.members)
                if st.button("Remove"):
                    try:
                        remove_member(store, member_to_remove)
                        save_data(store)
                        st.success(f"Removed {member_to_remove}")
                        st.rerun()
                    except GroupError as e:
                        st.error(e)
            else:
                st.write("No members to remove.")
        
        st.write("### Current Members")
        if active_group.members:
            st.write(", ".join(active_group.members))
        else:
            st.write("No members in this group.")

    # --- Tab 3: Balances ---
    with tab3:
        st.write("### Net Balances")
        try:
            group = resolve_group(store)
            balances = net_balances(group)
            if balances:
                balance_data = []
                for name, cents in balances.items():
                    balance_data.append({
                        "Member": name,
                        "Balance": format_signed_cents(cents)
                    })
                st.table(balance_data)
            else:
                st.info("No members.")
        except GroupError as e:
            st.error(e)

    # --- Tab 4: Settlements ---
    with tab4:
        st.write("### Suggested Settlements")
        try:
            group = resolve_group(store)
            transfers = simplified_settlements(group)
            if transfers:
                for t in transfers:
                    st.write(f"👉 **{t['from']}** pays **{t['to']}**: `{format_cents(t['amount_cents'])}`")
            else:
                st.success("All settled! No transfers needed.")
        except GroupError as e:
            st.error(e)

if __name__ == "__main__":
    main()
