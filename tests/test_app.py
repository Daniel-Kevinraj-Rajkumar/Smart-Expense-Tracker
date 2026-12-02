import json
import os
import re

import pytest

from app import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app({"TESTING": True, "DATA_DIR": str(tmp_path), "SECRET_KEY": "t"})
    return app.test_client()


def text(response):
    return response.get_data(as_text=True)


def add(client, t_type, amount, category, date, description=""):
    return client.post("/transactions", data={"type": t_type, "amount": str(amount),
                                              "category": category, "date": date,
                                              "description": description})


def stored_ids(tmp_path):
    with open(os.path.join(str(tmp_path), "transactions.json"), encoding="utf-8") as f:
        return [t["id"] for t in json.load(f)]


@pytest.fixture
def seeded(client):
    add(client, "income", 150000, "Salary", "2026-11-01", "November pay")
    add(client, "expense", 600, "Food", "2026-11-02", "Team lunch")
    add(client, "expense", 1800, "Travel", "2026-11-03", "Train tickets")
    return client


# ---------- basic pages ----------
def test_health(client):
    assert client.get("/health").get_json() == {"status": "ok"}


def test_index_empty_state(client):
    page = client.get("/?month=2026-11")
    assert page.status_code == 200
    assert b"No budgets set yet" in page.data


def test_invalid_month_falls_back_with_error(client):
    resp = client.get("/?month=2026-1")
    assert resp.status_code == 200
    assert b"YYYY-MM" in resp.data


def test_csv_download(client):
    add(client, "income", 100, "Salary", "2026-11-01")
    resp = client.get("/report.csv?month=2026-11")
    assert resp.status_code == 200 and resp.mimetype == "text/csv"
    assert b"Total income,100.0" in resp.data


def test_csv_bad_month_is_400(client):
    assert client.get("/report.csv?month=nope").status_code == 400


# ---------- navigation bar and dark mode toggle ----------
@pytest.mark.parametrize("path", ["/", "/income", "/expenses"])
def test_nav_bar_on_every_page(client, path):
    page = text(client.get(path))
    assert 'href="/income"' in page and 'href="/expenses"' in page
    assert 'id="nav-toggle"' in page          # hamburger button for narrow screens
    assert 'id="theme-toggle"' in page        # dark mode toggle
    assert "data-theme" in page               # theme applied before first paint


def test_current_page_is_marked_in_nav(client):
    assert 'href="/income" aria-current="page"' in text(client.get("/income"))
    assert 'href="/expenses" aria-current="page"' in text(client.get("/expenses"))


def test_stylesheet_has_dark_theme_and_720px_breakpoint(client):
    css = text(client.get("/static/style.css"))
    assert '[data-theme="dark"]' in css
    assert "max-width: 719px" in css


# ---------- income / expense detail pages ----------
def test_income_page_lists_category_and_description(seeded):
    page = text(seeded.get("/income"))
    assert "Salary" in page and "November pay" in page
    assert "Team lunch" not in page            # expenses are not shown here
    assert "₹1,50,000.00" in page


def test_expense_page_lists_category_and_description(seeded):
    page = text(seeded.get("/expenses"))
    assert "Food" in page and "Team lunch" in page
    assert "Travel" in page and "Train tickets" in page
    assert "November pay" not in page
    assert "₹2,400.00" in page                 # total of both expenses


def test_records_page_month_filter(seeded):
    add(seeded, "expense", 99, "Misc", "2026-10-05", "Old purchase")
    assert "Old purchase" not in text(seeded.get("/expenses?month=2026-11"))
    assert "Old purchase" in text(seeded.get("/expenses?month=2026-10"))
    assert "Old purchase" in text(seeded.get("/expenses?month=all"))


def test_records_page_bad_month_shows_error(seeded):
    page = text(seeded.get("/expenses?month=2026-1"))
    assert "YYYY-MM" in page and "Team lunch" in page


def test_records_page_empty_state(client):
    assert "No income records" in text(client.get("/income"))


def test_description_is_escaped(client):
    add(client, "expense", 5, "Food", "2026-11-01", "<script>alert(1)</script>")
    page = text(client.get("/expenses"))
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page


# ---------- rupee symbol ----------
def test_rupee_symbol_on_dashboard(seeded):
    seeded.post("/budgets", data={"category": "Food", "amount": "500", "month": "2026-11"})
    page = text(seeded.get("/?month=2026-11"))
    assert "₹1,50,000.00" in page              # income, Indian digit grouping
    assert "₹2,400.00" in page                 # expenses
    assert "+₹147,600.00" not in page          # not western grouping
    assert "+₹1,47,600.00" in page             # net balance with sign
    assert "Amount (₹)" in page and "Budget (₹)" in page


# ---------- unbudgeted spending table ----------
def test_unbudgeted_table_hidden_when_every_category_has_budget(seeded):
    for cat in ("Food", "Travel"):
        seeded.post("/budgets", data={"category": cat, "amount": "5000"})
    assert 'class="card danger"' not in text(seeded.get("/?month=2026-11"))


def test_unbudgeted_table_shown_with_danger_style(seeded):
    seeded.post("/budgets", data={"category": "Food", "amount": "5000"})
    page = text(seeded.get("/?month=2026-11"))
    assert 'class="card danger"' in page
    assert "Spending with no budget" in page
    assert "Travel" in page and "₹1,800.00" in page


def test_unbudgeted_table_hidden_with_no_expenses(client):
    assert 'class="card danger"' not in text(client.get("/?month=2026-11"))


def test_danger_css_is_red(client):
    css = text(client.get("/static/style.css"))
    assert re.search(r"\.card\.danger\s*\{[^}]*background:\s*var\(--danger-bg\)", css)
    assert re.search(r"--danger-bg:\s*#fecaca", css)


# ---------- trend colours ----------
def test_trend_net_colours(client):
    add(client, "income", 1000, "Salary", "2026-09-01")
    add(client, "expense", 400, "Food", "2026-09-02")      # net +600
    add(client, "expense", 300, "Food", "2026-10-02")      # net -300
    add(client, "income", 100, "Salary", "2026-11-01")
    add(client, "expense", 100, "Food", "2026-11-02")      # net 0
    page = text(client.get("/?month=2026-09"))
    assert re.search(r'class="num net pos">\+₹600\.00', page)
    assert re.search(r'class="num net neg">-₹300\.00', page)
    assert re.search(r'class="num net ">₹0\.00', page)


# ---------- delete transaction ----------
def test_delete_buttons_have_trash_icon_and_confirm(seeded):
    page = text(seeded.get("/expenses"))
    assert "icon-btn delete" in page and "M10 11v6" in page      # trash svg path
    assert "confirm(" in page


def test_delete_transaction(seeded, tmp_path):
    ids = stored_ids(seeded.application.config["DATA_DIR"])
    resp = seeded.post(f"/transactions/{ids[1]}/delete", data={"next": "/expenses"}, follow_redirects=True)
    page = text(resp)
    assert "Transaction deleted." in page
    assert "Team lunch" not in page and "Train tickets" in page


def test_delete_unknown_transaction(seeded):
    resp = seeded.post("/transactions/nope/delete", follow_redirects=True)
    assert "Transaction not found." in text(resp)


# ---------- edit transaction ----------
def test_edit_buttons_have_pencil_icon(seeded):
    page = text(seeded.get("/expenses"))
    assert "icon-btn edit" in page and "M16.5 3.5a2.121" in page  # pencil svg path


def test_edit_form_is_prefilled(seeded):
    tid = stored_ids(seeded.application.config["DATA_DIR"])[1]
    page = text(seeded.get(f"/transactions/{tid}/edit"))
    assert 'value="Food"' in page and 'value="Team lunch"' in page and 'value="2026-11-02"' in page


def test_edit_transaction_saves_changes(seeded):
    tid = stored_ids(seeded.application.config["DATA_DIR"])[1]
    resp = seeded.post(f"/transactions/{tid}/edit", follow_redirects=True, data={
        "type": "expense", "amount": "750", "category": "dining", "description": "Client lunch",
        "date": "2026-11-04", "next": "/expenses"})
    page = text(resp)
    assert "Transaction updated." in page
    assert "Client lunch" in page and "Dining" in page and "₹750.00" in page
    assert "Team lunch" not in page


def test_edit_can_change_type(seeded):
    tid = stored_ids(seeded.application.config["DATA_DIR"])[1]
    seeded.post(f"/transactions/{tid}/edit", data={
        "type": "income", "amount": "600", "category": "Refund", "description": "Returned item",
        "date": "2026-11-02"})
    assert "Returned item" in text(seeded.get("/income"))
    assert "Returned item" not in text(seeded.get("/expenses"))


def test_edit_transaction_invalid_keeps_input_and_shows_error(seeded):
    tid = stored_ids(seeded.application.config["DATA_DIR"])[1]
    resp = seeded.post(f"/transactions/{tid}/edit", data={
        "type": "expense", "amount": "-5", "category": "Food", "description": "Keep me",
        "date": "2026-11-02"})
    assert resp.status_code == 400
    page = text(resp)
    assert "greater than zero" in page and 'value="Keep me"' in page
    assert "Team lunch" in text(seeded.get("/expenses"))       # original untouched


def test_edit_unknown_transaction_redirects_with_error(seeded):
    resp = seeded.get("/transactions/nope/edit", follow_redirects=True)
    assert "Transaction not found." in text(resp)


# ---------- budgets: delete and edit ----------
def test_budget_row_has_edit_and_delete_icons(seeded):
    seeded.post("/budgets", data={"category": "Food", "amount": "500"})
    page = text(seeded.get("/?month=2026-11"))
    assert "icon-btn edit" in page and "icon-btn delete" in page
    assert "/budgets/edit?category=Food" in page


def test_delete_budget(seeded):
    seeded.post("/budgets", data={"category": "Food", "amount": "500"})
    resp = seeded.post("/budgets/delete", data={"category": "Food", "next": "/?month=2026-11"},
                       follow_redirects=True)
    page = text(resp)
    assert "Budget deleted." in page and "No budgets set yet" in page


def test_delete_unknown_budget(client):
    resp = client.post("/budgets/delete", data={"category": "Nothing"}, follow_redirects=True)
    assert "Budget not found." in text(resp)


def test_edit_budget_form_prefilled(seeded):
    seeded.post("/budgets", data={"category": "Food", "amount": "500"})
    page = text(seeded.get("/budgets/edit?category=Food"))
    assert 'value="Food"' in page and 'value="500.0"' in page


def test_edit_budget_amount_and_rename(seeded):
    seeded.post("/budgets", data={"category": "Food", "amount": "500"})
    resp = seeded.post("/budgets/edit", follow_redirects=True, data={
        "old_category": "Food", "category": "Dining", "amount": "900", "next": "/?month=2026-11"})
    page = text(resp)
    assert "Budget updated." in page and "Dining" in page and "₹900.00" in page


def test_edit_budget_invalid_amount(seeded):
    seeded.post("/budgets", data={"category": "Food", "amount": "500"})
    resp = seeded.post("/budgets/edit", data={"old_category": "Food", "category": "Food", "amount": "abc"})
    assert resp.status_code == 400 and "valid budget amount" in text(resp)


def test_edit_budget_rename_clash(seeded):
    seeded.post("/budgets", data={"category": "Food", "amount": "500"})
    seeded.post("/budgets", data={"category": "Travel", "amount": "700"})
    resp = seeded.post("/budgets/edit", data={"old_category": "Food", "category": "Travel", "amount": "500"})
    assert resp.status_code == 400 and "already exists" in text(resp)


def test_edit_unknown_budget_redirects(client):
    resp = client.get("/budgets/edit?category=Nothing", follow_redirects=True)
    assert "Budget not found." in text(resp)


# ---------- safety ----------
@pytest.mark.parametrize("target", ["https://evil.example", "//evil.example", "\\\\evil"])
def test_next_parameter_cannot_redirect_off_site(seeded, target):
    resp = seeded.post("/transactions/nope/delete", data={"next": target})
    assert resp.status_code == 302
    assert "evil" not in resp.headers["Location"]


def test_budget_category_with_special_characters(client):
    client.post("/budgets", data={"category": "Food & Drink/Bars", "amount": "100"})
    page = text(client.get("/?month=2026-11"))
    assert "Food &amp; Drink/Bars" in page                       # escaped in HTML
    href = re.search(r'href="(/budgets/edit[^"]*)"', page).group(1).replace("&amp;", "&")
    edit_page = client.get(href)                                 # the link round-trips
    assert edit_page.status_code == 200
    assert 'value="Food &amp; Drink/Bars"' in text(edit_page)
