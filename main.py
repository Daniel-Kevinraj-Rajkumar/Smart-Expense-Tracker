"""Smart Expense Tracker - command-line interface (Modules 1 + 2 + 3)."""
import os
from datetime import datetime

from src.reports import (
    ReportError, export_report_csv, format_report_text, format_trend_text,
    generate_report, load_budgets, monthly_trend, update_budget,
)
from src.transactions import (
    TransactionValidationError, add_expense, add_income,
    format_transaction_table, get_transaction_history, load_transactions,
)

MENU = """
===================================
 Smart Expense Tracker
===================================
1. Add income
2. Add expense
3. View transaction history
4. Set monthly budget
5. View budgets
6. Monthly report
7. Monthly trend
8. Export monthly report (CSV)
9. Exit
"""


def _ask_month() -> str:
    default = datetime.now().strftime("%Y-%m")
    return input(f"Month YYYY-MM [{default}]: ").strip() or default


def _add(t_type: str) -> None:
    amount = input("Amount: ").strip()
    category = input("Category: ").strip()
    description = input("Description (optional): ").strip()
    date_str = input("Date YYYY-MM-DD (blank = today): ").strip() or None
    adder = add_income if t_type == "income" else add_expense
    record = adder(amount, category, description, date_str)
    print(f"[Success] Recorded {record['type']} {record['amount']:.2f} in '{record['category']}'.")


def run_cli() -> None:
    while True:
        print(MENU)
        choice = input("Select an option (1-9): ").strip()
        try:
            if choice == "1":
                _add("income")
            elif choice == "2":
                _add("expense")
            elif choice == "3":
                print(format_transaction_table(get_transaction_history()))
            elif choice == "4":
                update_budget(input("Category: "), input("Monthly budget: "))
                print("[Success] Budget saved.")
            elif choice == "5":
                budgets = load_budgets()
                if not budgets:
                    print("No budgets set.")
                for cat, amt in sorted(budgets.items()):
                    print(f"{cat:<20}{amt:>12.2f}")
            elif choice == "6":
                print(format_report_text(generate_report(_ask_month())))
            elif choice == "7":
                print(format_trend_text(monthly_trend(load_transactions())))
            elif choice == "8":
                month = _ask_month()
                path = os.path.join("data", f"report_{month}.csv")
                export_report_csv(generate_report(month), path)
                print(f"[Success] Report saved to {path}")
            elif choice == "9":
                print("Goodbye!")
                break
            else:
                print("Invalid choice. Please enter a number from 1 to 9.")
        except (TransactionValidationError, ReportError) as err:
            print(f"[Error] {err}")


if __name__ == "__main__":
    run_cli()
