import pytest
from src.budget import (
    create_category, display_categories, set_monthly_budget,
    calculate_remaining_budget, check_overspending,
    get_monthly_expenses_by_category, check_budgets_for_month,
)


def test_create_category_adds_and_normalizes():
    assert create_category([], "  food ") == ["Food"]


def test_create_category_duplicate_is_case_insensitive():
    assert create_category(["Food"], "FOOD") == ["Food"]


@pytest.mark.parametrize("bad", ["", "   ", None, 123])
def test_create_category_invalid(bad):
    assert create_category([], bad) == []


def test_display_categories(capsys):
    display_categories([])
    assert "No categories" in capsys.readouterr().out
    display_categories(["Food"])
    assert "Food" in capsys.readouterr().out


def test_set_monthly_budget_valid():
    assert set_monthly_budget({}, "food", "500") == {"Food": 500.0}


@pytest.mark.parametrize("amount", [0, -5, "abc", None, "nan", "inf", True])
def test_set_monthly_budget_invalid_amount(amount):
    assert set_monthly_budget({}, "Food", amount) == {}


@pytest.mark.parametrize("name", ["", "  ", None])
def test_set_monthly_budget_invalid_category(name):
    assert set_monthly_budget({}, name, 100) == {}


def test_remaining_budget_cases():
    assert calculate_remaining_budget(500, 200) == 300
    assert calculate_remaining_budget(500, 500) == 0
    assert calculate_remaining_budget(500, 650) == -150


@pytest.mark.parametrize("b,s", [(-1, 5), (5, -1), ("x", 5), (None, 5), ("nan", 1)])
def test_remaining_budget_invalid(b, s):
    assert calculate_remaining_budget(b, s) is None


def test_check_overspending_detects():
    result = check_overspending({"Food": 100, "Rent": 500}, {"Food": 150, "Rent": 500})
    assert result == {"Food": 50.0}


def test_check_overspending_none(capsys):
    assert check_overspending({"Food": 100}, {}) == {}
    assert "No overspending" in capsys.readouterr().out


def test_check_overspending_skips_bad_values():
    assert check_overspending({"Food": "abc", "Rent": 10}, {"Rent": 20}) == {"Rent": 10.0}


def test_monthly_expenses_by_category():
    tx = [
        {"type": "income", "category": "Salary", "amount": 5000, "date": "2026-11-01"},
        {"type": "expense", "category": "Food", "amount": 120, "date": "2026-11-05"},
        {"type": "expense", "category": "food", "amount": 80, "date": "2026-11-10"},
        {"type": "expense", "category": "Food", "amount": 900, "date": "2026-10-10"},
    ]
    assert get_monthly_expenses_by_category(tx, "2026-11") == {"Food": 200.0}
    assert get_monthly_expenses_by_category(tx) == {"Food": 1100.0}
    budgets = set_monthly_budget({}, "food", 150)
    assert check_budgets_for_month(budgets, tx, "2026-11") == {"Food": 50.0}
