"""Module 3: Monthly Reports.

Builds on:
  * Module 1 (src.transactions) - loads/filters stored transactions.
  * Module 2 (src.budget)       - category totals and budget validation.

Design: the report logic is *pure* (it takes lists/dicts and returns dicts), so it
is easy to unit-test. Thin wrappers at the bottom read the JSON files.
"""
import contextlib
import csv
import io
import json
import math
import os
from datetime import datetime
from typing import Dict, List, Optional

from src.budget import get_monthly_expenses_by_category, set_monthly_budget
from src.transactions import (
    TransactionValidationError,
    get_transaction_history,
    load_transactions,
    save_transactions,
    validate_transaction,
)

DEFAULT_BUDGET_FILE = os.path.join("data", "budgets.json")
NEAR_LIMIT_RATIO = 0.80  # 80% of a budget used -> "near" warning


class ReportError(ValueError):
    """Raised when report inputs (month, budgets, amounts) are invalid."""


# --------------------------------------------------------------------------- #
# Validation helpers
# --------------------------------------------------------------------------- #
def validate_month(month) -> str:
    """Return a clean 'YYYY-MM' string or raise ReportError.

    Module 1 filters months with str.startswith, so a sloppy value such as
    '2026-1' would silently match 2026-10, -11 and -12. We validate strictly.
    """
    if not isinstance(month, str):
        raise ReportError("Month must be text in YYYY-MM format (e.g., 2026-11).")
    month = month.strip()
    if len(month) != 7:
        raise ReportError("Month must be in YYYY-MM format (e.g., 2026-11).")
    try:
        datetime.strptime(month, "%Y-%m")
    except ValueError:
        raise ReportError("Month must be in YYYY-MM format (e.g., 2026-11).")
    return month


def _clean_transactions(transactions: List[Dict]):
    """Keep only well-formed records; return (valid_list, skipped_count)."""
    valid, skipped = [], 0
    for t in transactions or []:
        try:
            if t["type"] not in ("income", "expense"):
                raise ValueError("bad type")
            amount = float(t["amount"])
            if amount <= 0 or not math.isfinite(amount):
                raise ValueError("bad amount")
            datetime.strptime(str(t["date"]), "%Y-%m-%d")
            category = str(t["category"]).strip().title()
            if not category:
                raise ValueError("empty category")
            valid.append({**t, "amount": amount, "category": category})
        except (KeyError, TypeError, ValueError):
            skipped += 1
    return valid, skipped


def _normalize_budgets(budgets: Dict) -> Dict[str, float]:
    """Title-case category names and require positive, finite numbers."""
    clean = {}
    for name, value in (budgets or {}).items():
        try:
            amount = float(value)
            if isinstance(value, bool) or amount <= 0 or not math.isfinite(amount):
                raise ValueError
            key = str(name).strip().title()
            if not key:
                raise ValueError
            clean[key] = round(amount, 2)
        except (TypeError, ValueError):
            raise ReportError(f"Invalid budget for category {name!r}: {value!r}")
    return clean


# --------------------------------------------------------------------------- #
# Core calculations (pure functions)
# --------------------------------------------------------------------------- #
def _in_month(transactions: List[Dict], month: str) -> List[Dict]:
    return [t for t in transactions if t["date"].startswith(month)]


def total_for_type(transactions: List[Dict], t_type: str) -> float:
    """Sum of amounts for 'income' or 'expense' transactions."""
    return round(sum(t["amount"] for t in transactions if t["type"] == t_type), 2)


def income_by_category(transactions: List[Dict]) -> Dict[str, float]:
    totals: Dict[str, float] = {}
    for t in transactions:
        if t["type"] == "income":
            totals[t["category"]] = round(totals.get(t["category"], 0) + t["amount"], 2)
    return totals


def budget_status(budget: float, spent: float) -> Dict:
    """Compare one category's spending with its budget."""
    if budget <= 0:
        raise ReportError("Budget must be greater than zero.")
    if spent < 0:
        raise ReportError("Spent amount cannot be negative.")
    remaining = round(budget - spent, 2)
    used = round(spent / budget * 100, 1)
    if spent > budget:
        status = "over"
    elif spent >= budget * NEAR_LIMIT_RATIO:
        status = "near"
    else:
        status = "ok"
    return {
        "budget": round(budget, 2),
        "spent": round(spent, 2),
        "remaining": remaining,
        "percent_used": used,
        "status": status,
    }


def build_monthly_report(transactions: List[Dict], budgets: Dict, month: str) -> Dict:
    """Build the full monthly report as a dictionary."""
    month = validate_month(month)
    budgets = _normalize_budgets(budgets)
    valid, skipped = _clean_transactions(transactions)
    month_tx = _in_month(valid, month)

    income = total_for_type(month_tx, "income")
    expenses = total_for_type(month_tx, "expense")
    net = round(income - expenses, 2)
    savings_rate = round(net / income * 100, 1) if income > 0 else None

    # Module 2 helper does the per-category expense totals.
    spent_by_cat = get_monthly_expenses_by_category(valid, month)
    ranked = sorted(spent_by_cat.items(), key=lambda kv: (-kv[1], kv[0]))
    category_rows = [
        {"category": c, "spent": amt,
         "share_percent": round(amt / expenses * 100, 1) if expenses else 0.0}
        for c, amt in ranked
    ]

    budget_rows = []
    for cat in sorted(budgets):
        row = budget_status(budgets[cat], spent_by_cat.get(cat, 0.0))
        row["category"] = cat
        budget_rows.append(row)

    overspent = {r["category"]: round(-r["remaining"], 2) for r in budget_rows if r["status"] == "over"}
    unbudgeted = {c: a for c, a in ranked if c not in budgets}
    total_budget = round(sum(budgets.values()), 2)
    budgeted_spent = round(sum(a for c, a in spent_by_cat.items() if c in budgets), 2)

    return {
        "month": month,
        "transaction_count": len(month_tx),
        "skipped_records": skipped,
        "total_income": income,
        "total_expenses": expenses,
        "net_balance": net,
        "savings_rate": savings_rate,
        "income_by_category": income_by_category(month_tx),
        "expenses_by_category": category_rows,
        "top_expense_category": category_rows[0]["category"] if category_rows else None,
        "budgets": budget_rows,
        "total_budget": total_budget,
        "budget_used_percent": round(budgeted_spent / total_budget * 100, 1) if total_budget else None,
        "overspent": overspent,
        "unbudgeted_spending": unbudgeted,
    }


def monthly_trend(transactions: List[Dict]) -> List[Dict]:
    """Income / expenses / net for every month that has data (oldest first)."""
    valid, _ = _clean_transactions(transactions)
    months: Dict[str, Dict[str, float]] = {}
    for t in valid:
        bucket = months.setdefault(t["date"][:7], {"income": 0.0, "expenses": 0.0})
        key = "income" if t["type"] == "income" else "expenses"
        bucket[key] = round(bucket[key] + t["amount"], 2)
    return [
        {"month": m, "income": v["income"], "expenses": v["expenses"],
         "net": round(v["income"] - v["expenses"], 2)}
        for m, v in sorted(months.items())
    ]


def available_months(transactions: List[Dict]) -> List[str]:
    """Months that contain at least one valid transaction (newest first)."""
    return [row["month"] for row in reversed(monthly_trend(transactions))]


# --------------------------------------------------------------------------- #
# Formatting / export
# --------------------------------------------------------------------------- #
_STATUS_LABEL = {"ok": "OK", "near": "NEAR LIMIT", "over": "OVER BUDGET"}


def format_report_text(report: Dict) -> str:
    """Render a report dict as a readable CLI string."""
    r = report
    lines = [
        "=" * 52,
        f" MONTHLY REPORT - {r['month']}",
        "=" * 52,
        f"Transactions      : {r['transaction_count']}",
        f"Total income      : {r['total_income']:.2f}",
        f"Total expenses    : {r['total_expenses']:.2f}",
        f"Net balance       : {r['net_balance']:+.2f}",
    ]
    if r["savings_rate"] is not None:
        lines.append(f"Savings rate      : {r['savings_rate']:.1f}%")
    if r["top_expense_category"]:
        lines.append(f"Top expense       : {r['top_expense_category']}")

    lines += ["", "Expenses by category", "-" * 52]
    if r["expenses_by_category"]:
        for row in r["expenses_by_category"]:
            lines.append(f"{row['category']:<20}{row['spent']:>12.2f}{row['share_percent']:>10.1f}%")
    else:
        lines.append("No expenses recorded this month.")

    lines += ["", "Budget status", "-" * 52]
    if r["budgets"]:
        for row in r["budgets"]:
            lines.append(
                f"{row['category']:<14}{row['spent']:>9.2f} /{row['budget']:>9.2f}"
                f"{row['percent_used']:>7.1f}%  {_STATUS_LABEL[row['status']]}"
            )
    else:
        lines.append("No budgets set.")

    if r["overspent"]:
        lines += ["", "Overspending"]
        lines += [f"  {c} exceeded budget by {a:.2f}" for c, a in r["overspent"].items()]
    if r["unbudgeted_spending"]:
        lines += ["", "Spending with no budget"]
        lines += [f"  {c}: {a:.2f}" for c, a in r["unbudgeted_spending"].items()]
    if r["skipped_records"]:
        lines += ["", f"Note: {r['skipped_records']} malformed record(s) were ignored."]
    return "\n".join(lines) + "\n"


def format_trend_text(trend: List[Dict]) -> str:
    if not trend:
        return "\nNo data available for a trend.\n"
    lines = [f"{'Month':<10}{'Income':>12}{'Expenses':>12}{'Net':>12}", "-" * 46]
    lines += [f"{t['month']:<10}{t['income']:>12.2f}{t['expenses']:>12.2f}{t['net']:>+12.2f}" for t in trend]
    return "\n" + "\n".join(lines) + "\n"


def format_inr(value, signed: bool = False) -> str:
    """Format a number as rupees with Indian digit grouping, e.g. 150000 -> ₹1,50,000.00.

    signed=True adds a leading '+' for positive numbers (used for net balances).
    Returns an empty string for values that are not finite numbers.
    """
    try:
        number = round(float(value), 2)
    except (TypeError, ValueError):
        return ""
    if not math.isfinite(number):
        return ""
    sign = "-" if number < 0 else ("+" if signed and number > 0 else "")
    whole, fraction = f"{abs(number):.2f}".split(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return f"{sign}₹{whole}.{fraction}"


def report_to_csv(report: Dict) -> str:
    """Flatten a report into CSV text (summary, categories, budgets)."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["Monthly report", report["month"]])
    w.writerow(["Total income", report["total_income"]])
    w.writerow(["Total expenses", report["total_expenses"]])
    w.writerow(["Net balance", report["net_balance"]])
    w.writerow([])
    w.writerow(["Category", "Spent", "Share %"])
    for row in report["expenses_by_category"]:
        w.writerow([row["category"], row["spent"], row["share_percent"]])
    w.writerow([])
    w.writerow(["Budget category", "Budget", "Spent", "Remaining", "Used %", "Status"])
    for row in report["budgets"]:
        w.writerow([row["category"], row["budget"], row["spent"], row["remaining"],
                    row["percent_used"], row["status"]])
    return buf.getvalue()


def export_report_csv(report: Dict, filepath: str) -> str:
    """Write the CSV to disk; returns the path. Raises ReportError on I/O failure."""
    try:
        directory = os.path.dirname(filepath)
        if directory:
            os.makedirs(directory, exist_ok=True)
        with open(filepath, "w", encoding="utf-8", newline="") as f:
            f.write(report_to_csv(report))
    except OSError as err:
        raise ReportError(f"Could not write report file: {err}")
    return filepath


# --------------------------------------------------------------------------- #
# Budget persistence (Module 2 keeps budgets in memory only)
# --------------------------------------------------------------------------- #
def load_budgets(filepath: str = DEFAULT_BUDGET_FILE) -> Dict[str, float]:
    """Load saved budgets; missing or corrupt file -> empty dict."""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}
    if not isinstance(data, dict):
        return {}
    try:
        return _normalize_budgets(data)
    except ReportError:
        return {}


def save_budgets(budgets: Dict[str, float], filepath: str = DEFAULT_BUDGET_FILE) -> None:
    directory = os.path.dirname(filepath)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(budgets, f, indent=4)


def _validate_budget_entry(category, amount):
    """Validate one (category, amount) pair with Module 2 and return (key, value).

    Module 2 reports problems by printing, so we capture that output and turn
    it into a ReportError the CLI / web layer can show.
    """
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        result = set_monthly_budget({}, category, amount)
    message = buffer.getvalue().strip()
    if "successfully" not in message or not result:
        raise ReportError(message or "Could not set budget.")
    ((key, value),) = result.items()
    return key, value


def update_budget(category, amount, filepath: str = DEFAULT_BUDGET_FILE) -> Dict[str, float]:
    """Set (or replace) a category budget and persist it."""
    key, value = _validate_budget_entry(category, amount)
    budgets = load_budgets(filepath)
    budgets[key] = value
    save_budgets(budgets, filepath)
    return budgets


def _budget_key(category) -> str:
    return str(category).strip().title()


def delete_budget(category, filepath: str = DEFAULT_BUDGET_FILE) -> Dict[str, float]:
    """Remove a category budget. Raises ReportError if it does not exist."""
    budgets = load_budgets(filepath)
    key = _budget_key(category)
    if key not in budgets:
        raise ReportError("Budget not found.")
    del budgets[key]
    save_budgets(budgets, filepath)
    return budgets


def edit_budget(old_category, new_category, amount,
                filepath: str = DEFAULT_BUDGET_FILE) -> Dict[str, float]:
    """Change a budget's amount and/or rename its category."""
    budgets = load_budgets(filepath)
    old_key = _budget_key(old_category)
    if old_key not in budgets:
        raise ReportError("Budget not found.")
    new_key, value = _validate_budget_entry(new_category, amount)
    if new_key != old_key and new_key in budgets:
        raise ReportError(f"A budget for {new_key} already exists.")
    del budgets[old_key]
    budgets[new_key] = value
    save_budgets(budgets, filepath)
    return budgets


# --------------------------------------------------------------------------- #
# Transaction listing, editing and deleting (built on Module 1's storage)
# --------------------------------------------------------------------------- #
def list_transactions(transactions: List[Dict], t_type: str, month: Optional[str] = None) -> Dict:
    """Records of one type (newest first) with a total and per-category subtotals."""
    if t_type not in ("income", "expense"):
        raise ReportError("Type must be 'income' or 'expense'.")
    month = validate_month(month) if month else None
    valid, _ = _clean_transactions(transactions)
    rows = [t for t in valid if t["type"] == t_type and (not month or t["date"].startswith(month))]
    rows.sort(key=lambda t: t["date"], reverse=True)
    subtotals: Dict[str, float] = {}
    for t in rows:
        subtotals[t["category"]] = round(subtotals.get(t["category"], 0) + t["amount"], 2)
    return {
        "records": rows,
        "count": len(rows),
        "total": round(sum(t["amount"] for t in rows), 2),
        "by_category": sorted(subtotals.items(), key=lambda kv: (-kv[1], kv[0])),
    }


def _find_index(transactions: List[Dict], transaction_id) -> int:
    for i, t in enumerate(transactions):
        if isinstance(t, dict) and t.get("id") == transaction_id:
            return i
    raise ReportError("Transaction not found.")


def get_transaction(transaction_id, filepath: str) -> Dict:
    transactions = load_transactions(filepath)
    return transactions[_find_index(transactions, transaction_id)]


def delete_transaction(transaction_id, filepath: str) -> Dict:
    """Remove one transaction by id and return the removed record."""
    transactions = load_transactions(filepath)
    removed = transactions.pop(_find_index(transactions, transaction_id))
    save_transactions(transactions, filepath)
    return removed


def update_transaction(transaction_id, t_type, amount, category, description, date_str,
                       filepath: str) -> Dict:
    """Re-validate and replace a transaction, keeping its id."""
    if date_str is not None and not isinstance(date_str, str):
        raise ReportError("Date must be text in YYYY-MM-DD format.")
    transactions = load_transactions(filepath)
    index = _find_index(transactions, transaction_id)
    try:
        clean = validate_transaction(t_type, amount, category, description, date_str)
    except TransactionValidationError as err:
        raise ReportError(str(err)) from err
    clean["id"] = transaction_id
    transactions[index] = clean
    save_transactions(transactions, filepath)
    return clean


# --------------------------------------------------------------------------- #
# File-based entry points (Module 1 + Module 2 + Module 3 together)
# --------------------------------------------------------------------------- #
def generate_report(month: str, transactions_file: Optional[str] = None,
                    budgets_file: str = DEFAULT_BUDGET_FILE) -> Dict:
    """Load stored data and build the report for ``month``."""
    month = validate_month(month)
    kwargs = {"filepath": transactions_file} if transactions_file else {}
    transactions = get_transaction_history(month=month, **kwargs)
    return build_monthly_report(transactions, load_budgets(budgets_file), month)


def list_months(transactions_file: Optional[str] = None) -> List[str]:
    kwargs = {"filepath": transactions_file} if transactions_file else {}
    return available_months(load_transactions(**kwargs))
