# Kashup AI

**Know your cash. Predict your future.**

Kashup AI is a small-business cash-flow planning prototype. It combines transaction tracking, invoice management, a transparent cash-flow estimate, an interactive scenario simulator and an optional Gemini-powered explanation layer.

This is a prototype using synthetic demo data. It is not a bank-connected product, audited accounting system or financial adviser.

## 1. What is included

- Business dashboard with current recorded cash, receivables, payables and a 30-day outlook
- Manual income and expense entry
- CSV transaction import
- Customer receivable and supplier payable register
- Invoice settlement that posts a corresponding transaction
- 7/30/90-day cash-flow forecast endpoint and 30-day chart
- FutureCash Simulator for payment delays, inventory purchases and expense increases
- Financial alerts
- AI assistant with controlled Python tool routing and optional Gemini explanations
- CSV financial report download
- Business settings
- Synthetic demo data generated automatically on first launch
- Basic automated tests

## 2. Requirements

- Windows 10/11, macOS or Linux
- Python 3.10 or newer (Python 3.11 recommended)
- Internet connection for first-time package installation and external fonts/Chart.js
- Modern browser

## 3. Windows quick start

1. Extract the ZIP to a folder you can find, such as `Documents\kashup-ai`.
2. Open the extracted `kashup-ai` folder.
3. Double-click `run.bat`.
4. Wait while dependencies install.
5. Open `http://127.0.0.1:5000` in Chrome.

If Windows does not recognise `py`, install Python from https://www.python.org/downloads/ and select **Add Python to PATH** during setup. Then reopen the terminal and try again.

### Manual setup (alternative)

Open a terminal in the project folder and run:

```powershell
py -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
python run.py
```

Then visit `http://127.0.0.1:5000`.

## 4. Gemini API setup (optional)

The app's financial engine, dashboard and simulator work without Gemini.

1. Open the project folder.
2. Copy `.env.example` and rename the copy to `.env`.
3. Open `.env` in VS Code.
4. Paste your Gemini API key after `GEMINI_API_KEY=`.
5. Save the file and restart the server.

Example:

```env
GEMINI_API_KEY=your_actual_key_goes_here
GEMINI_MODEL=gemini-2.5-flash
FLASK_SECRET_KEY=replace-with-a-long-random-secret
```

Do not paste the key into HTML or JavaScript. Do not commit `.env` to GitHub. If you accidentally publish a key, revoke it and generate a replacement.

Gemini is used to explain verified results returned by Python tools. A small controlled router chooses the approved Python analysis function based on the question. The model is instructed not to invent financial figures. If the Gemini API is unavailable, the assistant falls back to local explanations.

## 5. Synthetic demo data

On first launch, the app seeds a fictional grocery business with illustrative transactions and invoices. No real bank or customer information is used.

The database is created at `instance/kashup.sqlite3`. Keep this folder private. To reset the demo dataset, stop the server and delete the database file; the next launch recreates the synthetic demo records.

## 6. CSV format

Required headers (case-insensitive):

```csv
date,type,category,description,amount
2026-11-01,income,Sales,Sample retail sales,8500
2026-11-02,expense,Inventory,Sample stock purchase,3200
```

- `date`: YYYY-MM-DD
- `type`: `income` or `expense`
- `category`: category name
- `description`: transaction description
- `amount`: positive numeric amount in INR

Upload only business data you are authorised to use. Review imported records for duplicates before importing again. The prototype does not yet include duplicate detection or bank connectivity.

## 7. How the cash-flow estimate works

**Current recorded cash** = opening balance + recorded income - recorded expenses.

The forecast starts with current recorded cash, places unpaid receivables and payables on their due dates, and estimates daily operating outflow using recorded expenses from the previous 60 calendar days divided by 60.

This is a transparent baseline estimate, not a trained machine-learning forecast. It does not know future sales unless they are entered as expected receivables or other records. It assumes the recent expense run-rate continues. The forecast is only as complete as the data entered.

### FutureCash scenario assumptions

- Customer payment delay shifts expected receivable dates by the selected number of days.
- Additional inventory purchase is modelled as an outflow tomorrow.
- Operating expense increase scales the historical daily expense estimate.
- Supplier payable due dates are not shifted by the customer-delay control.

All scenario values are calculated by Python using decimal arithmetic for money inputs and are returned to the browser as calculated results. The browser visualises the results; it does not invent them.

## 8. Important accounting limitation

This is a cash-planning prototype, not a full double-entry accounting package. It does not yet reconcile bank statements, handle GST, depreciation, tax filings, inventory valuation, refunds, loans, transfers between accounts or multi-currency accounting. Do not use it as the sole source of statutory books or tax reporting.

## 9. Run tests

Install dependencies, then run:

```powershell
python -m unittest discover -s tests -v
```

## 10. GitHub and deployment

Before pushing to GitHub:
- Confirm `.env` is ignored by `.gitignore`.
- Never upload the `instance/` database if it contains real business data.
- Use only synthetic data in a public repository/demo.
- Set `FLASK_SECRET_KEY` and `GEMINI_API_KEY` as deployment environment variables.
- Do not use Flask's debug server in production.

For deployment, use a Python-compatible hosting provider and configure the start command:

```bash
gunicorn run:app
```

Check current provider pricing, free-tier limits, persistent disk support and environment-variable settings before choosing a host. The SQLite database on ephemeral hosting may reset after redeploy/restart; production use should move to managed PostgreSQL with backups and access controls.

## 11. Vercel deployment preparation

This project includes a Vercel Python entry point (`api/index.py`) and routing configuration (`vercel.json`) while retaining `run.bat` for local Windows development.

**Important database requirement:** the current MVP uses SQLite at `instance/kashup.sqlite3`. Vercel Functions do not provide a shared persistent local filesystem for application data. The included Vercel scaffold is a deployment starting point, not a production-ready multi-user deployment. Before using Vercel with real business records, migrate the database layer to a managed PostgreSQL service, configure its connection string as an environment variable, and test concurrent requests, backups and access controls. Do not rely on a SQLite file inside a serverless function for persistent customer data.

Set `FLASK_SECRET_KEY` and, if used, `GEMINI_API_KEY` in Vercel project environment variables. Never upload `.env` or real financial records to a public repository.

## 12. Security notes

This prototype is intended for local testing and synthetic demo data. It does not include production authentication, role-based access control, CSRF protection, encryption-at-rest configuration, audit logging, backup automation or a formal security review. Do not enter real customer financial information or expose this app publicly until those controls are implemented and reviewed.

## 13. Known MVP boundaries

- No bank API / Account Aggregator connection
- No OCR invoice extraction in this first build
- No user login or multi-tenant isolation
- No trained ML model; forecast uses an explainable historical run-rate baseline
- AI tool routing is a controlled prototype, not an autonomous agent with unrestricted tool access
- Charts use Chart.js from a CDN, so charts require internet access

These are explicit boundaries, not completed features.
