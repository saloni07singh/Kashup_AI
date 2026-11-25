import os, tempfile, unittest
from datetime import date
from app.db import init_db, connect
from app.services.finance import cash_position, add_transaction, forecast_cash_flow, mark_invoice_paid

class FinanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".sqlite3")
        self.db = self.tmp.name
        self.tmp.close()
        init_db(self.db)

    def tearDown(self):
        os.unlink(self.db)

    def test_cash_position_adds_income_and_subtracts_expense(self):
        add_transaction(self.db, date.today().isoformat(), "income", "Sales", "Test sale", "1000")
        add_transaction(self.db, date.today().isoformat(), "expense", "Rent", "Test rent", "250")
        self.assertEqual(cash_position(self.db)["cash"], 100750)

    def test_forecast_has_31_points_for_30_days(self):
        result = forecast_cash_flow(self.db, 30)
        self.assertEqual(len(result["points"]), 31)
        self.assertEqual(result["points"][0]["date"], date.today().isoformat())

    def test_invoice_paid_posts_transaction_once(self):
        with connect(self.db) as con:
            con.execute("""INSERT INTO invoices (invoice_number,party_name,direction,amount,issue_date,due_date,status)
                VALUES ('T-1','Test customer','receivable','500','2026-01-01','2026-01-10','unpaid')""")
            invoice_id = con.execute("SELECT id FROM invoices").fetchone()[0]
        mark_invoice_paid(self.db, invoice_id)
        mark_invoice_paid(self.db, invoice_id)
        with connect(self.db) as con:
            count = con.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        self.assertEqual(count, 1)

if __name__ == "__main__":
    unittest.main()
