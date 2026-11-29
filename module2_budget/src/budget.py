"""Module 2: Budget and Category Management."""
import math
from typing import Dict, List, Optional


def _normalize(name):
    """Match Module 1's formatting (strip + Title Case) so categories line up."""
    if not isinstance(name, str):
        raise AttributeError("name must be text")
    return name.strip().title()


def _to_amount(value):
    """Convert to a finite float; rejects NaN, inf and booleans."""
    if isinstance(value, bool):
        raise ValueError("boolean is not a valid amount")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("amount must be finite")
    return number


def create_category(categories, category_name):
    try:
        category_name = _normalize(category_name)

        if category_name == "":
            print("Category name cannot be empty.")
        elif category_name in categories:
            print("Category already exists.")
        else:
            categories.append(category_name)
            print("Category added successfully.")

    except AttributeError:
        print("Please enter a valid category name.")

    return categories


def display_categories(categories):
    if len(categories) == 0:
        print("No categories available.")
    else:
        print("Available Categories:")
        for category in categories:
            print(category)


def set_monthly_budget(budgets, category_name, amount):
    try:
        category_name = _normalize(category_name)
        amount = _to_amount(amount)

        if category_name == "":
            print("Category name cannot be empty.")
        elif amount <= 0:
            print("Budget amount must be greater than zero.")
        else:
            budgets[category_name] = amount
            print("Monthly budget set successfully.")

    except (ValueError, TypeError):
        print("Please enter a valid budget amount.")
    except AttributeError:
        print("Please enter a valid category name.")

    return budgets


def calculate_remaining_budget(budget, spent):
    try:
        budget = _to_amount(budget)
        spent = _to_amount(spent)

        if budget < 0 or spent < 0:
            print("Budget and spending cannot be negative.")
            return None

        remaining = budget - spent

        if remaining >= 0:
            print("Remaining budget:", remaining)
        else:
            print("Overspending amount:", abs(remaining))

        return remaining

    except (ValueError, TypeError):
        print("Please enter valid numeric values.")
        return None


def check_overspending(budgets, expenses):
    """Prints overspent categories and returns {category: extra_amount}."""
    overspent = {}

    for category in budgets:
        try:
            budget = _to_amount(budgets[category])
            spent = _to_amount(expenses.get(category, 0))

            if budget < 0 or spent < 0:
                print("Invalid amount for category:", category)
                continue

            if spent > budget:
                extra = spent - budget
                print(category, "overspent by:", extra)
                overspent[category] = extra

        except (ValueError, TypeError):
            print("Invalid budget or expense for:", category)

    if not overspent:
        print("No overspending detected.")

    return overspent


# ---- Helpers for Module 3 (work on plain transaction dicts, no Module 1 import) ----

def get_monthly_expenses_by_category(
    transactions: List[Dict], month: Optional[str] = None
) -> Dict[str, float]:
    """Totals expense transactions per category.

    transactions: list of dicts with keys type, category, amount, date
                  (the format Module 1 saves). month: optional 'YYYY-MM'.
    """
    totals: Dict[str, float] = {}
    for t in transactions:
        if t.get("type") != "expense":
            continue
        if month and not str(t.get("date", "")).startswith(month):
            continue
        category = str(t.get("category", "")).strip().title()
        totals[category] = round(totals.get(category, 0) + float(t["amount"]), 2)
    return totals


def check_budgets_for_month(budgets, transactions, month):
    """Compares a month's expenses against budgets; returns overspent dict."""
    return check_overspending(budgets, get_monthly_expenses_by_category(transactions, month))
