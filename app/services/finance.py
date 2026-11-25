from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from collections import defaultdict
from ..db import connect

ZERO = Decimal("0.00")

def money(value):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError):
        raise ValueError("Enter a valid amount.")
    if not result.is_finite() or result <= 0:
        raise ValueError("Amount must be greater than zero.")
    return result.quantize(Decimal("0.01"))

def settings(db_path):
    with connect(db_path) as con:
        row = con.execute("SELECT * FROM settings WHERE id=1").fetchone()
    return dict(row)

def get_transactions(db_path, limit=500):
    with connect(db_path) as con:
        rows = con.execute("SELECT * FROM transactions ORDER BY txn_date DESC, id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]

def get_invoices(db_path):
    with connect(db_path) as con:
        rows = con.execute("SELECT * FROM invoices ORDER BY due_date ASC, id DESC").fetchall()
    return [dict(r) for r in rows]

def cash_position(db_path):
    s = settings(db_path)
    txns = get_transactions(db_path, 10000)
    opening = Decimal(s["opening_balance"])
    income = sum((Decimal(t["amount"]) for t in txns if t["txn_type"] == "income"), ZERO)
    expenses = sum((Decimal(t["amount"]) for t in txns if t["txn_type"] == "expense"), ZERO)
    return {
        "opening_balance": opening,
        "income": income,
        "expenses": expenses,
        "cash": opening + income - expenses,
    }

def _average_daily_operating_expense(db_path):
    txns = get_transactions(db_path, 10000)
    cutoff = date.today() - timedelta(days=60)
    recent = [t for t in txns if t["txn_type"] == "expense" and date.fromisoformat(t["txn_date"]) >= cutoff]
    total = sum((Decimal(t["amount"]) for t in recent), ZERO)
    # This is a simple historical run-rate estimate, not a trained ML prediction.
    return total / Decimal("60")

def forecast_cash_flow(db_path, days=30, delay_days=0, inventory_purchase=0, expense_increase_pct=0):
    if days not in (7, 30, 90):
        days = max(1, min(int(days), 90))
    delay_days = max(0, min(int(delay_days), 90))
    purchase = Decimal(str(inventory_purchase or 0))
    increase = Decimal(str(expense_increase_pct or 0))
    if purchase < 0 or increase < -100 or increase > 500:
        raise ValueError("Scenario values are outside the supported range.")
    current = cash_position(db_path)["cash"]
    invoices = [i for i in get_invoices(db_path) if i["status"] == "unpaid"]
    start = date.today()
    daily_expense = _average_daily_operating_expense(db_path) * (Decimal("1") + increase / Decimal("100"))
    events = defaultdict(lambda: ZERO)
    event_notes = defaultdict(list)
    for inv in invoices:
        due = date.fromisoformat(inv["due_date"])
        if inv["direction"] == "receivable":
            due += timedelta(days=delay_days)
            amount = Decimal(inv["amount"])
        else:
            amount = -Decimal(inv["amount"])
        if start <= due <= start + timedelta(days=days):
            events[due] += amount
            event_notes[due].append(("Receipt" if amount >= 0 else "Supplier payment") + ": " + inv["party_name"])
    purchase_date = start + timedelta(days=1)
    if purchase > 0 and purchase_date <= start + timedelta(days=days):
        events[purchase_date] -= purchase
        event_notes[purchase_date].append("Scenario inventory purchase")
    balance = current
    points = []
    for n in range(days + 1):
        d = start + timedelta(days=n)
        if n > 0:
            balance -= daily_expense
            events_today = events[d]
            balance += events_today
        else:
            events_today = ZERO
        points.append({
            "date": d.isoformat(),
            "balance": round(float(balance), 2),
            "event": round(float(events_today), 2),
            "notes": event_notes[d],
        })
    min_point = min(points, key=lambda p: p["balance"])
    return {
        "current_cash": round(float(current), 2),
        "daily_operating_expense_estimate": round(float(daily_expense), 2),
        "ending_cash": points[-1]["balance"],
        "minimum_cash": min_point["balance"],
        "minimum_cash_date": min_point["date"],
        "shortage_date": next((p["date"] for p in points if p["balance"] < 0), None),
        "points": points,
        "assumptions": {
            "open_invoices_included": len(invoices),
            "receivable_delay_days": delay_days,
            "inventory_purchase": float(purchase),
            "operating_expense_increase_pct": float(increase),
            "expense_method": "Average recorded expenses over the last 60 calendar days, spread daily",
        }
    }

def risk_alerts(db_path):
    today = date.today()
    alerts = []
    for inv in get_invoices(db_path):
        if inv["status"] == "unpaid":
            due = date.fromisoformat(inv["due_date"])
            amount = float(Decimal(inv["amount"]))
            if inv["direction"] == "receivable" and due < today:
                alerts.append({"level":"high","title":"Overdue customer payment","detail":f'{inv["party_name"]} has an overdue receivable of ₹{amount:,.0f}.'})
            elif inv["direction"] == "payable" and due <= today + timedelta(days=3):
                alerts.append({"level":"medium","title":"Supplier payment approaching","detail":f'{inv["party_name"]} has ₹{amount:,.0f} due by {due.strftime("%d %b")}.'})
    forecast = forecast_cash_flow(db_path, 30)
    if forecast["shortage_date"]:
        alerts.append({"level":"high","title":"Potential cash shortfall","detail":f'Projected cash may fall below zero on {forecast["shortage_date"]}. This is an estimate based on recorded data.'})
    if not alerts:
        alerts.append({"level":"low","title":"No critical alerts","detail":"No overdue receivables or near-term cash shortfalls were detected from the records currently entered."})
    return alerts

def add_transaction(db_path, txn_date, txn_type, category, description, amount, source="manual"):
    if txn_type not in ("income", "expense"):
        raise ValueError("Transaction type must be income or expense.")
    parsed_date = date.fromisoformat(txn_date)
    amt = money(amount)
    if not category.strip() or not description.strip():
        raise ValueError("Category and description are required.")
    with connect(db_path) as con:
        con.execute("""INSERT INTO transactions
            (txn_date, txn_type, category, description, amount, source)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (parsed_date.isoformat(), txn_type, category.strip(), description.strip(), str(amt), source))
    return True

def add_invoice(db_path, invoice_number, party_name, direction, amount, issue_date, due_date):
    if direction not in ("receivable", "payable"):
        raise ValueError("Choose receivable or payable.")
    amt = money(amount)
    issue = date.fromisoformat(issue_date)
    due = date.fromisoformat(due_date)
    if due < issue:
        raise ValueError("Due date cannot be before issue date.")
    with connect(db_path) as con:
        con.execute("""INSERT INTO invoices
            (invoice_number, party_name, direction, amount, issue_date, due_date, status)
            VALUES (?, ?, ?, ?, ?, ?, 'unpaid')""",
            (invoice_number.strip(), party_name.strip(), direction, str(amt), issue.isoformat(), due.isoformat()))
    return True

def mark_invoice_paid(db_path, invoice_id):
    with connect(db_path) as con:
        row = con.execute("SELECT * FROM invoices WHERE id=?", (invoice_id,)).fetchone()
        if not row:
            raise ValueError("Invoice not found.")
        if row["status"] == "paid":
            return
        con.execute("UPDATE invoices SET status='paid' WHERE id=?", (invoice_id,))
        # Payment/receipt is posted as a transaction exactly once.
        txn_type = "income" if row["direction"] == "receivable" else "expense"
        con.execute("""INSERT INTO transactions (txn_date, txn_type, category, description, amount, source)
            VALUES (?, ?, ?, ?, ?, 'invoice')""",
            (date.today().isoformat(), txn_type, "Invoice settlement", f'{row["invoice_number"]} · {row["party_name"]}', row["amount"]))

def import_csv(db_path, file_storage):
    import csv, io
    raw = file_storage.stream.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    reader = csv.DictReader(io.StringIO(text))
    required = {"date", "type", "category", "description", "amount"}
    headers = {h.strip().lower() for h in (reader.fieldnames or [])}
    if not required.issubset(headers):
        raise ValueError("CSV must contain these columns: date, type, category, description, amount.")
    normalized = [{(k or "").strip().lower(): v for k, v in row.items()} for row in reader]
    if not normalized:
        raise ValueError("The CSV has no transaction rows.")
    if len(normalized) > 5000:
        raise ValueError("Please upload no more than 5,000 rows at once.")
    inserted = 0
    for row in normalized:
        add_transaction(db_path, row.get("date",""), row.get("type","").lower(), row.get("category",""), row.get("description",""), row.get("amount",""), "csv")
        inserted += 1
    return inserted
