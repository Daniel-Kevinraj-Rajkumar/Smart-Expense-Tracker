import json

import pytest

from src.reports import (
    ReportError, available_months, budget_status, build_monthly_report,
    export_report_csv, format_report_text, format_trend_text, generate_report,
    income_by_category, list_months, load_budgets, monthly_trend, report_to_csv,
    save_budgets, total_for_type, update_budget, validate_month,
)
from src.transactions import add_expense, add_income


def tx(t_type, amount, category, date="2026-11-10"):
    return {"id": "x", "type": t_type, "amount": amount, "category": category,
            "description": "", "date": date}


@pytest.fixture
def sample():
    return [
        tx("income", 50000, "Salary", "2026-11-01"),
        tx("income", 2000, "Freelance", "2026-11-15"),
        tx("expense", 9000, "Food", "2026-11-05"),
        tx("expense", 1500.50, "Food", "2026-11-20"),
        tx("expense", 15000, "Rent", "2026-11-02"),
        tx("expense", 3000, "Travel", "2026-11-25"),
        tx("expense", 700, "Food", "2026-10-30"),      # other month
        tx("income", 40000, "Salary", "2026-10-01"),   # other month
    ]


# ---------- validate_month ----------
def test_validate_month_ok():
    assert validate_month(" 2026-11 ") == "2026-11"


@pytest.mark.parametrize("bad", ["", "2026-1", "2026-13", "2026-00", "11-2026",
                                 "2026/11", "2026-11-01", None, 202611, "abcdefg"])
def test_validate_month_invalid(bad):
    with pytest.raises(ReportError):
        validate_month(bad)


# ---------- totals ----------
def test_total_for_type_and_income_by_category(sample):
    nov = [t for t in sample if t["date"].startswith("2026-11")]
    assert total_for_type(nov, "income") == 52000
    assert total_for_type(nov, "expense") == 28500.50
    assert income_by_category(nov) == {"Salary": 50000, "Freelance": 2000}


def test_float_rounding_is_clean():
    data = [tx("expense", 0.1, "Food"), tx("expense", 0.2, "Food")]
    assert total_for_type(data, "expense") == 0.3


# ---------- budget_status ----------
@pytest.mark.parametrize("budget,spent,status,remaining,used", [
    (1000, 0, "ok", 1000, 0.0),
    (1000, 799.99, "ok", 200.01, 80.0),
    (1000, 800, "near", 200, 80.0),       # boundary: exactly 80%
    (1000, 1000, "near", 0, 100.0),       # boundary: exactly at limit is not "over"
    (1000, 1000.01, "over", -0.01, 100.0),
    (1000, 1500, "over", -500, 150.0),
])
def test_budget_status_boundaries(budget, spent, status, remaining, used):
    result = budget_status(budget, spent)
    assert result["status"] == status
    assert result["remaining"] == pytest.approx(remaining)
    assert result["percent_used"] == pytest.approx(used, abs=0.1)


@pytest.mark.parametrize("budget,spent", [(0, 10), (-5, 10), (100, -1)])
def test_budget_status_invalid(budget, spent):
    with pytest.raises(ReportError):
        budget_status(budget, spent)


# ---------- build_monthly_report ----------
def test_report_totals_and_balance(sample):
    r = build_monthly_report(sample, {}, "2026-11")
    assert r["total_income"] == 52000
    assert r["total_expenses"] == 28500.50
    assert r["net_balance"] == 23499.50
    assert r["savings_rate"] == 45.2
    assert r["transaction_count"] == 6


def test_report_excludes_other_months(sample):
    r = build_monthly_report(sample, {}, "2026-10")
    assert r["total_income"] == 40000
    assert r["total_expenses"] == 700


def test_report_categories_sorted_with_shares(sample):
    r = build_monthly_report(sample, {}, "2026-11")
    names = [row["category"] for row in r["expenses_by_category"]]
    assert names == ["Rent", "Food", "Travel"]
    assert r["top_expense_category"] == "Rent"
    assert sum(row["share_percent"] for row in r["expenses_by_category"]) == pytest.approx(100, abs=0.2)


def test_report_budgets_overspending_and_unbudgeted(sample):
    budgets = {"food": 10000, "Rent": 15000, "Entertainment": 2000}
    r = build_monthly_report(sample, budgets, "2026-11")
    rows = {b["category"]: b for b in r["budgets"]}
    assert rows["Food"]["status"] == "over"
    assert r["overspent"] == {"Food": 500.5}
    assert rows["Rent"]["status"] == "near"
    assert rows["Entertainment"]["spent"] == 0 and rows["Entertainment"]["status"] == "ok"
    assert r["unbudgeted_spending"] == {"Travel": 3000}
    assert r["total_budget"] == 27000
    assert r["budget_used_percent"] == 94.4  # (10500.5+15000)/27000


def test_report_empty_month():
    r = build_monthly_report([], {}, "2026-11")
    assert r["total_income"] == 0 and r["total_expenses"] == 0
    assert r["savings_rate"] is None
    assert r["top_expense_category"] is None
    assert r["budget_used_percent"] is None


def test_report_zero_income_negative_balance():
    r = build_monthly_report([tx("expense", 100, "Food")], {}, "2026-11")
    assert r["net_balance"] == -100
    assert r["savings_rate"] is None


def test_report_skips_malformed_records(sample):
    junk = [None, {}, {"type": "expense"}, tx("expense", "abc", "Food"),
            tx("expense", -5, "Food"), tx("transfer", 5, "Food"),
            tx("expense", 5, "Food", "bad-date"), tx("expense", float("inf"), "Food")]
    r = build_monthly_report(sample + junk, {}, "2026-11")
    assert r["skipped_records"] == 8
    assert r["total_expenses"] == 28500.50


@pytest.mark.parametrize("bad_month", ["2026-1", "", None])
def test_report_rejects_bad_month(bad_month):
    with pytest.raises(ReportError):
        build_monthly_report([], {}, bad_month)


@pytest.mark.parametrize("bad_budget", [{"Food": -1}, {"Food": 0}, {"Food": "abc"},
                                         {"": 100}, {"Food": True}, {"Food": float("nan")}])
def test_report_rejects_bad_budgets(bad_budget):
    with pytest.raises(ReportError):
        build_monthly_report([], bad_budget, "2026-11")


# ---------- trend / months ----------
def test_monthly_trend_sorted_oldest_first(sample):
    trend = monthly_trend(sample)
    assert [t["month"] for t in trend] == ["2026-10", "2026-11"]
    assert trend[1] == {"month": "2026-11", "income": 52000, "expenses": 28500.5, "net": 23499.5}


def test_available_months_newest_first(sample):
    assert available_months(sample) == ["2026-11", "2026-10"]
    assert available_months([]) == []


# ---------- formatting / export ----------
def test_format_report_text_contains_key_facts(sample):
    text = format_report_text(build_monthly_report(sample, {"Food": 10000}, "2026-11"))
    assert "MONTHLY REPORT - 2026-11" in text
    assert "OVER BUDGET" in text
    assert "Food exceeded budget by 500.50" in text
    assert "Travel: 3000.00" in text


def test_format_report_empty():
    text = format_report_text(build_monthly_report([], {}, "2026-11"))
    assert "No expenses recorded" in text and "No budgets set" in text


def test_format_trend_text():
    assert "No data" in format_trend_text([])
    assert "2026-11" in format_trend_text([{"month": "2026-11", "income": 1, "expenses": 1, "net": 0}])


def test_report_to_csv_and_export(sample, tmp_path):
    report = build_monthly_report(sample, {"Food": 10000}, "2026-11")
    assert "Total income,52000.0" in report_to_csv(report)
    path = export_report_csv(report, str(tmp_path / "out" / "r.csv"))
    assert "Food,10000.0" in open(path, encoding="utf-8").read()


def test_export_failure_raises_report_error(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    with pytest.raises(ReportError):
        export_report_csv({"month": "2026-11", "total_income": 0, "total_expenses": 0,
                           "net_balance": 0, "expenses_by_category": [], "budgets": []},
                          str(blocker / "r.csv"))


# ---------- budget persistence ----------
def test_load_budgets_missing_and_corrupt(tmp_path):
    assert load_budgets(str(tmp_path / "none.json")) == {}
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert load_budgets(str(bad)) == {}
    bad.write_text("[1, 2]")
    assert load_budgets(str(bad)) == {}
    bad.write_text(json.dumps({"Food": -5}))
    assert load_budgets(str(bad)) == {}


def test_save_and_load_budgets_roundtrip(tmp_path):
    path = str(tmp_path / "d" / "b.json")
    save_budgets({"food": 500}, path)
    assert load_budgets(path) == {"Food": 500.0}


def test_update_budget_valid_and_overwrite(tmp_path):
    path = str(tmp_path / "b.json")
    update_budget(" food ", "500", path)
    update_budget("FOOD", 750, path)
    assert load_budgets(path) == {"Food": 750.0}


@pytest.mark.parametrize("cat,amount", [("", 100), ("Food", "abc"), ("Food", 0),
                                         ("Food", -10), (None, 100), ("Food", float("nan"))])
def test_update_budget_invalid(tmp_path, cat, amount):
    path = str(tmp_path / "b.json")
    with pytest.raises(ReportError):
        update_budget(cat, amount, path)
    assert load_budgets(path) == {}


# ---------- integration with Modules 1 and 2 (real file processing) ----------
def test_generate_report_from_files(tmp_path):
    tx_path = str(tmp_path / "transactions.json")
    b_path = str(tmp_path / "budgets.json")
    add_income(30000, "Salary", "", "2026-11-01", tx_path)
    add_expense(6000, "food", "", "2026-11-03", tx_path)
    add_expense(500, "Food", "", "2026-10-31", tx_path)
    update_budget("Food", 5000, b_path)

    report = generate_report("2026-11", tx_path, b_path)
    assert report["net_balance"] == 24000
    assert report["overspent"] == {"Food": 1000}
    assert list_months(tx_path) == ["2026-11", "2026-10"]


def test_generate_report_no_files_yet(tmp_path):
    report = generate_report("2026-11", str(tmp_path / "t.json"), str(tmp_path / "b.json"))
    assert report["transaction_count"] == 0


def test_generate_report_rejects_month_prefix(tmp_path):
    with pytest.raises(ReportError):
        generate_report("2026-1", str(tmp_path / "t.json"), str(tmp_path / "b.json"))


# ---------- format_inr ----------
from src.reports import (  # noqa: E402
    delete_budget, delete_transaction, edit_budget, format_inr, get_transaction,
    list_transactions, update_transaction,
)


@pytest.mark.parametrize("value,expected", [
    (0, "₹0.00"), (5, "₹5.00"), (999.5, "₹999.50"), (1000, "₹1,000.00"),
    (12345.678, "₹12,345.68"), (100000, "₹1,00,000.00"), (12345678, "₹1,23,45,678.00"),
    (-2500, "-₹2,500.00"), ("42", "₹42.00"),
])
def test_format_inr(value, expected):
    assert format_inr(value) == expected


def test_format_inr_signed():
    assert format_inr(500, signed=True) == "+₹500.00"
    assert format_inr(-500, signed=True) == "-₹500.00"
    assert format_inr(0, signed=True) == "₹0.00"


@pytest.mark.parametrize("bad", [None, "abc", float("nan"), float("inf")])
def test_format_inr_invalid(bad):
    assert format_inr(bad) == ""


# ---------- list_transactions ----------
def test_list_transactions_filters_sorts_and_totals(sample):
    result = list_transactions(sample, "expense", "2026-11")
    assert [t["date"] for t in result["records"]] == ["2026-11-25", "2026-11-20", "2026-11-05", "2026-11-02"]
    assert result["count"] == 4 and result["total"] == 28500.50
    assert result["by_category"][0] == ("Rent", 15000)


def test_list_transactions_all_months_and_income(sample):
    assert list_transactions(sample, "income")["count"] == 3
    assert list_transactions(sample, "income")["total"] == 92000


def test_list_transactions_invalid_inputs(sample):
    with pytest.raises(ReportError):
        list_transactions(sample, "transfer")
    with pytest.raises(ReportError):
        list_transactions(sample, "income", "2026-1")


def test_list_transactions_skips_malformed():
    result = list_transactions([None, {"type": "expense"}, tx("expense", 5, "Food")], "expense")
    assert result["count"] == 1


# ---------- delete / update transactions ----------
def test_delete_transaction(tmp_path):
    path = str(tmp_path / "t.json")
    first = add_expense(10, "Food", "", "2026-11-01", path)
    second = add_expense(20, "Rent", "", "2026-11-02", path)
    removed = delete_transaction(first["id"], path)
    assert removed["amount"] == 10
    with pytest.raises(ReportError):
        get_transaction(first["id"], path)
    assert get_transaction(second["id"], path)["category"] == "Rent"


def test_delete_missing_transaction(tmp_path):
    with pytest.raises(ReportError):
        delete_transaction("missing", str(tmp_path / "t.json"))


def test_update_transaction_keeps_id_and_revalidates(tmp_path):
    path = str(tmp_path / "t.json")
    record = add_expense(10, "Food", "old", "2026-11-01", path)
    updated = update_transaction(record["id"], "income", "55.5", " refund ", "new", "2026-11-09", path)
    assert updated["id"] == record["id"]
    stored = get_transaction(record["id"], path)
    assert (stored["type"], stored["amount"], stored["category"], stored["description"]) == \
        ("income", 55.5, "Refund", "new")


@pytest.mark.parametrize("t_type,amount,category,date", [
    ("expense", "-1", "Food", "2026-11-01"),
    ("expense", "abc", "Food", "2026-11-01"),
    ("expense", "5", "", "2026-11-01"),
    ("transfer", "5", "Food", "2026-11-01"),
    ("expense", "5", "Food", "01-11-2026"),
])
def test_update_transaction_invalid_leaves_original(tmp_path, t_type, amount, category, date):
    path = str(tmp_path / "t.json")
    record = add_expense(10, "Food", "keep", "2026-11-01", path)
    with pytest.raises(ReportError):
        update_transaction(record["id"], t_type, amount, category, "x", date, path)
    assert get_transaction(record["id"], path)["description"] == "keep"


def test_update_transaction_rejects_non_text_date_and_unknown_id(tmp_path):
    path = str(tmp_path / "t.json")
    record = add_expense(10, "Food", "", "2026-11-01", path)
    with pytest.raises(ReportError):
        update_transaction(record["id"], "expense", "5", "Food", "", 20261101, path)
    with pytest.raises(ReportError):
        update_transaction("missing", "expense", "5", "Food", "", "2026-11-01", path)


# ---------- delete / edit budgets ----------
def test_delete_budget(tmp_path):
    path = str(tmp_path / "b.json")
    update_budget("Food", 500, path)
    update_budget("Rent", 900, path)
    assert delete_budget(" food ", path) == {"Rent": 900.0}
    assert load_budgets(path) == {"Rent": 900.0}
    with pytest.raises(ReportError):
        delete_budget("Food", path)


def test_edit_budget_amount_rename_and_clash(tmp_path):
    path = str(tmp_path / "b.json")
    update_budget("Food", 500, path)
    update_budget("Rent", 900, path)
    assert edit_budget("Food", "Food", 650, path)["Food"] == 650.0
    assert edit_budget("Food", "Dining", 650, path) == {"Dining": 650.0, "Rent": 900.0}
    with pytest.raises(ReportError):
        edit_budget("Dining", "Rent", 100, path)
    with pytest.raises(ReportError):
        edit_budget("Nothing", "X", 100, path)
    assert load_budgets(path) == {"Dining": 650.0, "Rent": 900.0}


@pytest.mark.parametrize("category,amount", [("", 10), ("Food", 0), ("Food", -5), ("Food", "abc")])
def test_edit_budget_invalid_leaves_original(tmp_path, category, amount):
    path = str(tmp_path / "b.json")
    update_budget("Food", 500, path)
    with pytest.raises(ReportError):
        edit_budget("Food", category, amount, path)
    assert load_budgets(path) == {"Food": 500.0}
