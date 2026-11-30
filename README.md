# Smart-Expense-Tracker

Helps users understand spending patterns and monitor budgets.

## Module 1: Transactions

Records income and expenses and stores them in `data/transactions.json`
(the file and folder are created automatically on first use).

### Validation rules
- `type` must be `income` or `expense`
- `amount` must be a number greater than zero (rounded to 2 decimals)
- `category` cannot be empty (stored in Title Case)
- `date` must be `YYYY-MM-DD`, and defaults to today if left blank
- Invalid input raises `TransactionValidationError`

### Main functions (`src/transactions.py`)
| Function | Purpose |
|---|---|
| `validate_transaction` | Checks inputs and returns a clean record |
| `add_transaction` / `add_income` / `add_expense` | Validate and save a record |
| `load_transactions` / `save_transactions` | Read and write the JSON file |
| `get_transaction_history` | Newest-first list, filterable by type, category or month (`YYYY-MM`) |
| `format_transaction_table` | Formats records as a text table |

### Run its tests
`python -m pytest tests/test_transactions.py -v`
