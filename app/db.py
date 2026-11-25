import sqlite3
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

def connect(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db(db_path):
    with connect(db_path) as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            business_name TEXT NOT NULL DEFAULT 'Rahul Grocery Store',
            business_type TEXT NOT NULL DEFAULT 'Retail grocery',
            opening_balance TEXT NOT NULL DEFAULT '100000',
            currency TEXT NOT NULL DEFAULT 'INR'
        );
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            txn_date TEXT NOT NULL,
            txn_type TEXT NOT NULL CHECK (txn_type IN ('income','expense')),
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            amount TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT 'manual',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_number TEXT NOT NULL,
            party_name TEXT NOT NULL,
            direction TEXT NOT NULL CHECK (direction IN ('receivable','payable')),
            amount TEXT NOT NULL,
            issue_date TEXT NOT NULL,
            due_date TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'unpaid' CHECK (status IN ('unpaid','paid')),
            notes TEXT DEFAULT ''
        );
        """)
        con.execute("""INSERT OR IGNORE INTO settings
            (id, business_name, business_type, opening_balance, currency)
            VALUES (1, 'Rahul Grocery Store', 'Retail grocery', '100000', 'INR')""")

def seed_demo_data(db_path):
    with connect(db_path) as con:
        count = con.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        if count:
            return
        today = date.today()
        # Illustrative synthetic records only. Dates are relative so the demo always feels current.
        rows = []
        income_pattern = [8200, 9100, 7600, 10400, 8800, 9700, 11200]
        expense_pattern = [2100, 2800, 1900, 3200, 2400, 2600, 3000]
        for offset in range(75, 0, -1):
            d = today - timedelta(days=offset)
            if d.weekday() != 6:
                idx = offset % len(income_pattern)
                rows.append((d.isoformat(), "income", "Sales", "Daily shop sales", str(Decimal(income_pattern[idx])), "demo"))
            if d.day in (3, 10, 17, 24):
                rows.append((d.isoformat(), "expense", "Inventory", "Stock replenishment", str(Decimal(expense_pattern[offset % len(expense_pattern)]) * 8), "demo"))
            if d.day == 5:
                rows.append((d.isoformat(), "expense", "Rent", "Shop rent", "18000", "demo"))
            if d.day == 15:
                rows.append((d.isoformat(), "expense", "Salaries", "Staff salaries", "14000", "demo"))
            if d.day == 20:
                rows.append((d.isoformat(), "expense", "Utilities", "Electricity and utilities", "3500", "demo"))
        con.executemany("""INSERT INTO transactions
            (txn_date, txn_type, category, description, amount, source)
            VALUES (?, ?, ?, ?, ?, ?)""", rows)
        future = [
            ("INV-1042", "Aarav Stores", "receivable", "50000", (today-timedelta(days=4)).isoformat(), (today+timedelta(days=3)).isoformat(), "unpaid", "Expected wholesale payment"),
            ("INV-1043", "Metro Supplies", "payable", "22000", (today-timedelta(days=2)).isoformat(), (today+timedelta(days=5)).isoformat(), "unpaid", "Supplier invoice"),
            ("INV-1044", "City Mart", "receivable", "18000", (today-timedelta(days=1)).isoformat(), (today+timedelta(days=10)).isoformat(), "unpaid", "Retail partner payment"),
            ("INV-1045", "Fresh Produce Co.", "payable", "12500", (today-timedelta(days=1)).isoformat(), (today+timedelta(days=12)).isoformat(), "unpaid", "Produce supplier"),
            ("INV-1046", "Aarav Stores", "receivable", "26000", today.isoformat(), (today+timedelta(days=18)).isoformat(), "unpaid", "Second wholesale payment"),
        ]
        con.executemany("""INSERT INTO invoices
            (invoice_number, party_name, direction, amount, issue_date, due_date, status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""", future)
