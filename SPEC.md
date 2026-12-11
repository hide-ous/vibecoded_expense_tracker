# SPEC.md — CLI Expense Splitter (Google Colab)

## Goal
Provide a Python command-line expense splitter designed to run in Google Colab for a single user managing multiple groups, tracking equal-split expenses across subsets of group members, persisting state to JSON, and computing simplified group settlements—with backend logic cleanly separated from the `input()` CLI loop.

## Core Features
1. **Multi-Group & Member Management:** Create and switch between multiple groups, each with its own list of member names, saved to and loaded from a JSON file.
2. **Equal Subset Expense Tracking:** Record expenses within a group specifying description/item, payer, amount, timestamp/date, and subset of members sharing the cost equally, with rounding remainder absorbed by the payer's share so shares sum to the total.
3. **Simplified Group Settlements:** Calculate net balances per member within a group and output simplified settlement transfers to settle all debts.

## Out of Scope
- Weighted or custom percentage/exact-amount splitting
- Multi-user authentication, accounts, or concurrent editing
- Subcommands / `argparse` flags (interactive `input()` loop only)
- External databases, spreadsheets, or GUI/web interfaces

## Data Structure
JSON store (e.g., `expenses.json`) containing a map or list of groups:
```json
{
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
            "Charlie": 300
          }
        }
      ]
    }
  }
}