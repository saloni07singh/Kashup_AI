import csv, io, os
from datetime import date
from flask import Blueprint, current_app, render_template, request, redirect, url_for, flash, jsonify, make_response
from .services.finance import (cash_position, get_transactions, get_invoices, forecast_cash_flow,
    risk_alerts, add_transaction, add_invoice, import_csv, mark_invoice_paid, settings)
from .services.assistant import answer_question

bp = Blueprint("main", __name__)

def db_path():
    return current_app.config["DATABASE"]

@bp.route("/")
def dashboard():
    pos = cash_position(db_path())
    forecast = forecast_cash_flow(db_path(), 30)
    alerts = risk_alerts(db_path())
    txns = get_transactions(db_path(), 8)
    invoices = get_invoices(db_path())
    open_receivables = sum(float(i["amount"]) for i in invoices if i["status"]=="unpaid" and i["direction"]=="receivable")
    open_payables = sum(float(i["amount"]) for i in invoices if i["status"]=="unpaid" and i["direction"]=="payable")
    return render_template("dashboard.html", pos=pos, forecast=forecast, alerts=alerts, txns=txns,
        receivables=open_receivables, payables=open_payables, business=settings(db_path()), today=date.today())

@bp.route("/transactions", methods=["GET","POST"])
def transactions():
    if request.method == "POST":
        try:
            add_transaction(db_path(), request.form["txn_date"], request.form["txn_type"],
                request.form["category"], request.form["description"], request.form["amount"])
            flash("Transaction saved.", "success")
        except Exception as e:
            flash(str(e), "error")
        return redirect(url_for("main.transactions"))
    return render_template("transactions.html", txns=get_transactions(db_path(), 500), today=date.today().isoformat())

@bp.route("/upload-csv", methods=["POST"])
def upload_csv():
    file = request.files.get("csv_file")
    if not file or not file.filename.lower().endswith(".csv"):
        flash("Choose a CSV file.", "error")
    else:
        try:
            count = import_csv(db_path(), file)
            flash(f"Imported {count} transactions.", "success")
        except Exception as e:
            flash(f"CSV import stopped: {e}", "error")
    return redirect(url_for("main.transactions"))

@bp.route("/invoices", methods=["GET","POST"])
def invoices():
    if request.method == "POST":
        try:
            add_invoice(db_path(), request.form["invoice_number"], request.form["party_name"],
                request.form["direction"], request.form["amount"], request.form["issue_date"], request.form["due_date"])
            flash("Invoice saved.", "success")
        except Exception as e:
            flash(str(e), "error")
        return redirect(url_for("main.invoices"))
    return render_template("invoices.html", invoices=get_invoices(db_path()), today=date.today().isoformat())

@bp.route("/invoices/<int:invoice_id>/paid", methods=["POST"])
def invoice_paid(invoice_id):
    try:
        mark_invoice_paid(db_path(), invoice_id)
        flash("Invoice marked as paid and settlement posted to transactions.", "success")
    except Exception as e:
        flash(str(e), "error")
    return redirect(url_for("main.invoices"))

@bp.route("/cash-flow")
def cash_flow():
    return render_template("cashflow.html", forecast=forecast_cash_flow(db_path(), 30))

@bp.route("/api/forecast")
def api_forecast():
    try:
        days = int(request.args.get("days", 30))
        result = forecast_cash_flow(db_path(), days)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error":str(e)}), 400

@bp.route("/simulator")
def simulator():
    baseline = forecast_cash_flow(db_path(), 30)
    return render_template("simulator.html", baseline=baseline)

@bp.route("/api/simulate", methods=["POST"])
def api_simulate():
    try:
        data = request.get_json(force=True)
        delay = int(data.get("delay_days", 0))
        purchase = float(data.get("inventory_purchase", 0))
        increase = float(data.get("expense_increase_pct", 0))
        baseline = forecast_cash_flow(db_path(), 30)
        scenario = forecast_cash_flow(db_path(), 30, delay_days=delay, inventory_purchase=purchase, expense_increase_pct=increase)
        return jsonify({"baseline":baseline, "scenario":scenario,
            "ending_change":round(scenario["ending_cash"]-baseline["ending_cash"],2),
            "minimum_change":round(scenario["minimum_cash"]-baseline["minimum_cash"],2)})
    except Exception as e:
        return jsonify({"error":str(e)}), 400

@bp.route("/assistant", methods=["GET","POST"])
def assistant():
    return render_template("assistant.html")

@bp.route("/api/assistant", methods=["POST"])
def api_assistant():
    data = request.get_json(force=True)
    question = (data.get("question") or "").strip()
    if not question or len(question) > 1000:
        return jsonify({"error":"Enter a question of up to 1,000 characters."}), 400
    return jsonify(answer_question(db_path(), question))

@bp.route("/reports")
def reports():
    pos = cash_position(db_path())
    forecast = forecast_cash_flow(db_path(), 30)
    return render_template("reports.html", pos=pos, forecast=forecast, alerts=risk_alerts(db_path()))

@bp.route("/reports/download")
def download_report():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Kashup AI financial snapshot"])
    writer.writerow(["Generated on", date.today().isoformat()])
    pos = cash_position(db_path())
    writer.writerow(["Opening balance", str(pos["opening_balance"])])
    writer.writerow(["Recorded income", str(pos["income"])])
    writer.writerow(["Recorded expenses", str(pos["expenses"])])
    writer.writerow(["Current cash", str(pos["cash"])])
    writer.writerow([])
    writer.writerow(["Date","Type","Category","Description","Amount","Source"])
    for t in get_transactions(db_path(), 10000):
        writer.writerow([t["txn_date"],t["txn_type"],t["category"],t["description"],t["amount"],t["source"]])
    response = make_response(output.getvalue())
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = "attachment; filename=kashup-financial-report.csv"
    return response

@bp.route("/settings", methods=["GET","POST"])
def app_settings():
    if request.method == "POST":
        from .db import connect
        name = request.form.get("business_name","").strip()
        typ = request.form.get("business_type","").strip()
        opening = request.form.get("opening_balance","").strip()
        try:
            from decimal import Decimal
            value = Decimal(opening)
            if not name or not typ or value < 0:
                raise ValueError("Enter a business name, type and non-negative opening balance.")
            with connect(db_path()) as con:
                con.execute("UPDATE settings SET business_name=?, business_type=?, opening_balance=? WHERE id=1",
                    (name, typ, str(value)))
            flash("Business settings updated.", "success")
        except Exception as e:
            flash(str(e), "error")
        return redirect(url_for("main.app_settings"))
    return render_template("settings.html", business=settings(db_path()), gemini_configured=bool(os.environ.get("GEMINI_API_KEY")))
