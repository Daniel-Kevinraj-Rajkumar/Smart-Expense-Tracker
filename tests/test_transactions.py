import pytest
from src.transactions import (
    add_income,
    add_expense,
    get_transaction_history,
    validate_transaction,
    TransactionValidationError,
)


def test_validate_transaction_success():
    record = validate_transaction("expense", 250.5, "food", "Lunch", "2026-11-27")
    assert record["type"] == "expense"
    assert record["amount"] == 250.50
    assert record["category"] == "Food"
    assert record["description"] == "Lunch"
    assert record["date"] == "2026-11-27"
    assert len(record["id"]) == 8


@pytest.mark.parametrize(
    "t_type,amount,category,date_str",
    [
        ("transfer", 100, "Bank", "2026-11-27"),   # Invalid type
        ("expense", -50, "Food", "2026-11-27"),     # Negative amount
        ("expense", 0, "Food", "2026-11-27"),       # Zero amount
        ("income", "abc", "Salary", "2026-11-27"),  # Non-numeric amount
        ("expense", 100, "", "2026-11-27"),         # Empty category
        ("expense", 100, "Food", "27-11-2026"),     # Wrong date format
    ],
)
def test_validate_transaction_failures(t_type, amount, category, date_str):
    with pytest.raises(TransactionValidationError):
        validate_transaction(t_type, amount, category, "Test", date_str)


def test_add_and_retrieve_transactions(tmp_path):
    test_file = str(tmp_path / "test_tx.json")

    add_income(5000, "Salary", "Monthly stipend", "2026-11-01", filepath=test_file)
    add_expense(120, "Food", "Groceries", "2026-11-05", filepath=test_file)
    add_expense(300, "Transport", "Metro pass", "2026-10-15", filepath=test_file)

    all_tx = get_transaction_history(filepath=test_file)
    assert len(all_tx) == 3
    # Verify newest-first sorting
    assert all_tx[0]["date"] == "2026-11-05"

    # Verify filtering by type and month
    nov_expenses = get_transaction_history(t_type="expense", month="2026-11", filepath=test_file)
    assert len(nov_expenses) == 1
    assert nov_expenses[0]["category"] == "Food"
