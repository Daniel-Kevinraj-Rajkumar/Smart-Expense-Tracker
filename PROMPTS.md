# Prompt engineering log

Every prompt follows one structure: **Role → Context → Task → Constraints → Output format.**
AI output is never pasted blindly; each row in the log records how it was verified.

## Templates

### 1. Plan a feature
```
Role: Senior Python developer mentoring students.
Context: Smart Expense Tracker. Module 1 saves transactions as dicts {id,type,amount,category,description,date}
in JSON. Module 2 has get_monthly_expenses_by_category(transactions, month).
Task: Plan a "monthly report" module that uses both.
Constraints: Pure functions, input validation, custom exceptions, no new dependencies.
Output: Numbered list of functions with signatures, inputs/outputs, and edge cases.
```

### 2. Explain an error
```
Role: Python debugging tutor.
Context: <paste code> and the full traceback.
Task: Explain the root cause in plain English and suggest the smallest fix.
Constraints: Do not rewrite unrelated code. Show before/after for changed lines only.
Output: Cause (2 sentences) -> Fix (diff) -> How I can confirm it is fixed.
```

### 3. Generate test ideas
```
Role: QA engineer using pytest.
Context: <paste function>.
Task: List test cases: normal, boundary, invalid input, empty data, file errors.
Constraints: One line per case, with expected result.
Output: Table: case | input | expected.
```

### 4. Review code
```
Role: Strict code reviewer.
Context: <paste diff>.
Task: Find bugs, unhandled exceptions, unclear names, missing validation.
Constraints: Rank by severity; quote the line; do not praise.
Output: Bulleted findings with a suggested fix each.
```

## Verification log (add a row for every AI-assisted change)

| # | Prompt type | What AI produced | How it was verified | Result |
|---|---|---|---|---|
| 1 | Plan | Report function list | Compared with Module 1/2 real signatures | Adjusted: Module 2 helpers print, so reports compute status itself |
| 2 | Review | Month filter check | Read `get_transaction_history`: it uses `startswith`, so `"2026-1"` matches 2026-10/11/12 | Added strict `validate_month` + test |
| 3 | Tests | Boundary cases for budget status | Ran pytest; 80% and 100% boundaries checked by hand | Pass |
| 4 | Review | Malformed JSON records | Wrote tests feeding bad types/dates/inf | Report skips and counts them |
| 5 | | | | |
