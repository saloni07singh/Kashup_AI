import os
import requests
from .finance import cash_position, forecast_cash_flow, risk_alerts, get_invoices

def answer_question(db_path, question):
    q = question.lower()
    # Controlled tool routing: calculations and record retrieval happen in Python.
    if any(k in q for k in ("overdue", "late invoice", "customer owe", "receivable")):
        invoices = [i for i in get_invoices(db_path) if i["status"] == "unpaid" and i["direction"] == "receivable"]
        tool_result = {"tool":"get_overdue_invoices", "records":invoices}
    elif any(k in q for k in ("forecast", "future", "cash flow", "cashflow", "next 7", "next 30")):
        days = 7 if "7" in q else (90 if "90" in q else 30)
        tool_result = {"tool":"forecast_cash_flow", "result":forecast_cash_flow(db_path, days)}
    elif any(k in q for k in ("risk", "alert", "warning", "problem")):
        tool_result = {"tool":"analyse_financial_risk", "alerts":risk_alerts(db_path)}
    else:
        tool_result = {"tool":"get_cash_position", "result":{k:float(v) for k,v in cash_position(db_path).items()}}
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return {
            "answer": _local_explanation(question, tool_result),
            "mode":"Financial tools (Gemini not configured)",
            "tool":tool_result["tool"]
        }
    prompt = (
        "You are Kashup AI, a careful small-business cash-flow assistant. "
        "Use only the verified tool result below for financial facts. Never invent amounts. "
        "If data is insufficient, say so. Explain assumptions and do not present forecasts as guarantees. "
        f"\nUser question: {question}\nVerified Python tool result: {tool_result}"
    )
    try:
        model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        response = requests.post(url, json={"contents":[{"parts":[{"text":prompt}]}],
                                            "generationConfig":{"temperature":0.2}}, timeout=25)
        response.raise_for_status()
        data = response.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return {"answer":text, "mode":"Gemini + verified Python tools", "tool":tool_result["tool"]}
    except Exception:
        return {"answer":_local_explanation(question, tool_result) + "\n\nGemini could not be reached, so this answer uses the local financial tools.", "mode":"Local fallback", "tool":tool_result["tool"]}

def _local_explanation(question, result):
    if result["tool"] == "get_cash_position":
        r = result["result"]
        return (f"Your recorded cash position is ₹{r['cash']:,.2f}. "
                f"This starts from ₹{r['opening_balance']:,.2f}, adds recorded income of ₹{r['income']:,.2f}, "
                f"and subtracts recorded expenses of ₹{r['expenses']:,.2f}. "
                "Check that your opening balance and transactions are complete.")
    if result["tool"] == "forecast_cash_flow":
        r = result["result"]
        return (f"The {len(r['points'])-1}-day estimated ending cash is ₹{r['ending_cash']:,.2f}. "
                f"The lowest projected balance is ₹{r['minimum_cash']:,.2f} on {r['minimum_cash_date']}. "
                f"The estimate includes {r['assumptions']['open_invoices_included']} unpaid invoices and a daily expense run-rate "
                f"of about ₹{r['daily_operating_expense_estimate']:,.2f}. This is a planning estimate, not a guarantee.")
    if result["tool"] == "get_overdue_invoices":
        rows = result["records"]
        if not rows:
            return "I found no unpaid customer receivables in the invoice records. Add invoices to improve this analysis."
        total = sum(float(x["amount"]) for x in rows)
        return f"There are {len(rows)} unpaid customer receivable records totalling ₹{total:,.2f}. Review their due dates to identify which are overdue."
    alerts = result["alerts"]
    return "\n".join(f"• {a['title']}: {a['detail']}" for a in alerts)
