import json
import os
import uuid
from datetime import datetime
from typing import List, Dict, Optional

DEFAULT_DATA_FILE = os.path.join("data", "transactions.json")


class TransactionValidationError(ValueError):
    """Custom exception raised when transaction details fail validation."""
    pass


def _ensure_storage_exists(filepath: str) -> None:
    """Creates the directory and empty JSON list if they do not exist."""
    directory = os.path.dirname(filepath)
    if directory and not os.path.exists(directory):
        os.makedirs(directory)
    if not os.path.exists(filepath):
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump([], f)


def load_transactions(filepath: str = DEFAULT_DATA_FILE) -> List[Dict]:
    """Loads all stored transactions from the JSON file."""
    _ensure_storage_exists(filepath)
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except json.JSONDecodeError:
        return []


def save_transactions(transactions: List[Dict], filepath: str = DEFAULT_DATA_FILE) -> None:
    """Writes the list of transactions back to the JSON file."""
    _ensure_storage_exists(filepath)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(transactions, f, indent=4)


def validate_transaction(
    t_type: str,
    amount: float,
    category: str,
    description: str = "",
    date_str: Optional[str] = None,
) -> Dict:
    """
    Validates transaction inputs and returns a clean, standardized dictionary.
    Raises TransactionValidationError if any rule is violated.
    """
    # 1. Validate Type
    if not isinstance(t_type, str) or t_type.strip().lower() not in {"income", "expense"}:
        raise TransactionValidationError("Transaction type must be 'income' or 'expense'.")
    clean_type = t_type.strip().lower()

    # 2. Validate Amount
    try:
        clean_amount = round(float(amount), 2)
    except (TypeError, ValueError):
        raise TransactionValidationError("Amount must be a valid number.")

    if clean_amount <= 0:
        raise TransactionValidationError("Amount must be greater than zero.")

    # 3. Validate Category
    if not isinstance(category, str) or not category.strip():
        raise TransactionValidationError("Category cannot be empty.")
    clean_category = category.strip().title()

    # 4. Validate Description
    if not isinstance(description, str):
        raise TransactionValidationError("Description must be text.")
    clean_desc = description.strip()

    # 5. Validate Date (Defaults to today's date in YYYY-MM-DD format)
    if date_str is None or not str(date_str).strip():
        clean_date = datetime.now().strftime("%Y-%m-%d")
    else:
        try:
            parsed_date = datetime.strptime(date_str.strip(), "%Y-%m-%d")
            clean_date = parsed_date.strftime("%Y-%m-%d")
        except ValueError:
            raise TransactionValidationError("Date must be in YYYY-MM-DD format (e.g., 2026-11-27).")

    return {
        "id": str(uuid.uuid4())[:8],  # Short unique ID for easy tracking/deletion
        "type": clean_type,
        "amount": clean_amount,
        "category": clean_category,
        "description": clean_desc,
        "date": clean_date,
    }


def add_transaction(
    t_type: str,
    amount: float,
    category: str,
    description: str = "",
    date_str: Optional[str] = None,
    filepath: str = DEFAULT_DATA_FILE,
) -> Dict:
    """Validates and appends a new income or expense record to storage."""
    transaction = validate_transaction(t_type, amount, category, description, date_str)
    transactions = load_transactions(filepath)
    transactions.append(transaction)
    save_transactions(transactions, filepath)
    return transaction


def add_income(
    amount: float,
    category: str = "Salary",
    description: str = "",
    date_str: Optional[str] = None,
    filepath: str = DEFAULT_DATA_FILE,
) -> Dict:
    """Helper function specifically for recording income."""
    return add_transaction("income", amount, category, description, date_str, filepath)


def add_expense(
    amount: float,
    category: str,
    description: str = "",
    date_str: Optional[str] = None,
    filepath: str = DEFAULT_DATA_FILE,
) -> Dict:
    """Helper function specifically for recording expenses."""
    return add_transaction("expense", amount, category, description, date_str, filepath)


def get_transaction_history(
    t_type: Optional[str] = None,
    category: Optional[str] = None,
    month: Optional[str] = None,  # Expected format: "YYYY-MM"
    filepath: str = DEFAULT_DATA_FILE,
) -> List[Dict]:
    """
    Retrieves stored transactions sorted newest-first, with optional filters
    that Student 2 and Student 3 can reuse for budgets and monthly reports.
    """
    transactions = load_transactions(filepath)

    if t_type:
        transactions = [t for t in transactions if t["type"] == t_type.strip().lower()]
    if category:
        transactions = [t for t in transactions if t["category"].lower() == category.strip().lower()]
    if month:
        transactions = [t for t in transactions if t["date"].startswith(month.strip())]

    # Sort by date descending
    return sorted(transactions, key=lambda x: x["date"], reverse=True)


def format_transaction_table(transactions: List[Dict]) -> str:
    """Formats a list of transactions into a clean CLI table string."""
    if not transactions:
        return "\nNo transactions found.\n"

    header = f"{'ID':<10} | {'Date':<12} | {'Type':<9} | {'Category':<15} | {'Amount':>10} | {'Description'}"
    separator = "-" * len(header)
    rows = [header, separator]

    for t in transactions:
        sign = "+" if t["type"] == "income" else "-"
        amount_str = f"{sign}{t['amount']:.2f}"
        rows.append(
            f"{t['id']:<10} | {t['date']:<12} | {t['type'].capitalize():<9} | "
            f"{t['category']:<15} | {amount_str:>10} | {t['description']}"
        )

    return "\n" + "\n".join(rows) + "\n"
