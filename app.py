"""Flask web interface for the Smart Expense Tracker."""
import os
from datetime import datetime

from flask import Flask, Response, flash, redirect, render_template, request, url_for

from src.reports import (
    ReportError, delete_budget, delete_transaction, edit_budget, format_inr,
    generate_report, get_transaction, list_months, list_transactions,
    load_budgets, monthly_trend, report_to_csv, update_budget,
    update_transaction, validate_month,
)
from src.transactions import (
    TransactionValidationError, add_transaction, load_transactions,
)

PAGES = {
    "income": {"title": "Income records", "endpoint": "income_page"},
    "expense": {"title": "Expense records", "endpoint": "expense_page"},
}


def create_app(config=None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        DATA_DIR=os.environ.get("DATA_DIR", "data"),
    )
    if config:
        app.config.update(config)
    app.jinja_env.filters["inr"] = format_inr

    def tx_file():
        return os.path.join(app.config["DATA_DIR"], "transactions.json")

    def budget_file():
        return os.path.join(app.config["DATA_DIR"], "budgets.json")

    def safe_next(default):
        """Only follow redirects to pages on this site (prevents open redirects)."""
        target = request.values.get("next", "")
        if target.startswith("/") and not target.startswith("//") and "\\" not in target:
            return target
        return default

    def current_month():
        raw = request.values.get("month") or datetime.now().strftime("%Y-%m")
        try:
            return validate_month(raw)
        except ReportError as err:
            flash(str(err), "error")
            return datetime.now().strftime("%Y-%m")

    # ------------------------------------------------------------ dashboard
    @app.get("/")
    def index():
        month = current_month()
        report = generate_report(month, tx_file(), budget_file())
        return render_template(
            "index.html", report=report, month=month,
            months=list_months(tx_file()),
            trend=monthly_trend(load_transactions(tx_file())),
        )

    # ------------------------------------------------- income / expense pages
    def records_page(kind):
        raw = request.args.get("month", "")
        month = None
        if raw and raw != "all":
            try:
                month = validate_month(raw)
            except ReportError as err:
                flash(str(err), "error")
        data = list_transactions(load_transactions(tx_file()), kind, month)
        return render_template(
            "transactions.html", kind=kind, page=PAGES[kind], data=data,
            month=month, months=list_months(tx_file()),
        )

    @app.get("/income")
    def income_page():
        return records_page("income")

    @app.get("/expenses")
    def expense_page():
        return records_page("expense")

    # ------------------------------------------------------------ transactions
    @app.post("/transactions")
    def add_tx():
        f = request.form
        try:
            record = add_transaction(
                f.get("type", ""), f.get("amount", ""), f.get("category", ""),
                f.get("description", ""), f.get("date") or None, tx_file(),
            )
            flash(f"Recorded {record['type']} of {format_inr(record['amount'])}.", "success")
            return redirect(url_for("index", month=record["date"][:7]))
        except TransactionValidationError as err:
            flash(str(err), "error")
        return redirect(url_for("index"))

    @app.route("/transactions/<tid>/edit", methods=["GET", "POST"])
    def edit_tx(tid):
        back = safe_next(url_for("index"))
        if request.method == "GET":
            try:
                record = get_transaction(tid, tx_file())
            except ReportError as err:
                flash(str(err), "error")
                return redirect(back)
            return render_template("edit_transaction.html", t=record, back=back)

        f = request.form
        try:
            update_transaction(tid, f.get("type", ""), f.get("amount", ""), f.get("category", ""),
                               f.get("description", ""), f.get("date", ""), tx_file())
        except ReportError as err:
            flash(str(err), "error")
            posted = {"id": tid, "type": f.get("type", "expense"), "amount": f.get("amount", ""),
                      "category": f.get("category", ""), "description": f.get("description", ""),
                      "date": f.get("date", "")}
            return render_template("edit_transaction.html", t=posted, back=back), 400
        flash("Transaction updated.", "success")
        return redirect(back)

    @app.post("/transactions/<tid>/delete")
    def delete_tx(tid):
        try:
            delete_transaction(tid, tx_file())
            flash("Transaction deleted.", "success")
        except ReportError as err:
            flash(str(err), "error")
        return redirect(safe_next(url_for("index")))

    # ----------------------------------------------------------------- budgets
    @app.post("/budgets")
    def set_budget():
        month = request.form.get("month", "")
        try:
            update_budget(request.form.get("category", ""), request.form.get("amount", ""), budget_file())
            flash("Budget saved.", "success")
        except ReportError as err:
            flash(str(err), "error")
        return redirect(url_for("index", month=month) if month else url_for("index"))

    @app.route("/budgets/edit", methods=["GET", "POST"])
    def edit_budget_page():
        back = safe_next(url_for("index"))
        if request.method == "GET":
            category = request.args.get("category", "")
            budgets = load_budgets(budget_file())
            key = category.strip().title()
            if key not in budgets:
                flash("Budget not found.", "error")
                return redirect(back)
            return render_template("edit_budget.html", old=key, category=key,
                                   amount=budgets[key], back=back)

        old = request.form.get("old_category", "")
        category = request.form.get("category", "")
        amount = request.form.get("amount", "")
        try:
            edit_budget(old, category, amount, budget_file())
        except ReportError as err:
            flash(str(err), "error")
            return render_template("edit_budget.html", old=old, category=category,
                                   amount=amount, back=back), 400
        flash("Budget updated.", "success")
        return redirect(back)

    @app.post("/budgets/delete")
    def delete_budget_route():
        try:
            delete_budget(request.form.get("category", ""), budget_file())
            flash("Budget deleted.", "success")
        except ReportError as err:
            flash(str(err), "error")
        return redirect(safe_next(url_for("index")))

    # ------------------------------------------------------------------ other
    @app.get("/report.csv")
    def download_csv():
        try:
            month = validate_month(request.args.get("month", ""))
        except ReportError as err:
            return Response(str(err), status=400, mimetype="text/plain")
        csv_text = report_to_csv(generate_report(month, tx_file(), budget_file()))
        return Response(csv_text, mimetype="text/csv",
                        headers={"Content-Disposition": f"attachment; filename=report_{month}.csv"})

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=False)
