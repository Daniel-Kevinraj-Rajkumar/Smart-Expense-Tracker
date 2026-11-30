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
## Module 2: Budget and Category Management

This module manages expense categories and monthly budgets. It helps users track spending, calculate remaining budgets, and identify overspending.

### Features
- Create and display expense categories.
- Set monthly budgets for different categories.
- Calculate remaining budgets.
- Detect overspending.
- Calculate monthly expenses by category.
- Compare monthly expenses with budget limits.

### Main Functions (`src/budget.py`)

| Function | Description |
|---|---|
| `create_category()` | Creates a new expense category. |
| `display_categories()` | Displays available categories. |
| `set_monthly_budget()` | Sets a monthly budget for a category. |
| `calculate_remaining_budget()` | Calculates the remaining budget or overspending amount. |
| `check_overspending()` | Identifies categories that exceed their budgets. |
| `get_monthly_expenses_by_category()` | Calculates monthly expenses for each category. |
| `check_budgets_for_month()` | Compares monthly expenses with budget limits. |


### Testing

The module includes 28 pytest test cases.

Run the tests from the project root:

```bash
python -m pytest tests/test_budget.py -v
```

**Test Result:** All 28 tests passed.
