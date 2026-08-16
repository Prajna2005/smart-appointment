# Smart Appointment & Health Record System (Flask + sqlite3)

This is a compact demo of a Smart Appointment & Health Record System implemented with Flask and the stdlib sqlite3 module (no SQLAlchemy).

Features
- Browse/Search Doctors & Specializations
- Appointment booking with slot availability
- Admin panel to add/manage doctors and their slots
- Patient dashboard for upcoming and past appointments
- Dummy payment flow (Razorpay test-mode sim) and email confirmation (Flask-Mail console)

Quick start (Windows PowerShell):

1. Create & activate a virtual environment

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2. Initialize DB and run

```powershell
python app.py
```

3. Open http://127.0.0.1:5000

Seed admin credentials (created automatically on first run):
- email: admin@example.com
- password: adminpass

Notes
- Uses sqlite3 file `instance/site.db` by default.
- Flask-Mail is configured to suppress sending by default (prints) — configure env vars for real SMTP.
- Razorpay keys are test placeholders in `app.py`/env; replace with real test keys to test checkout flows.

Project layout
- `app.py` - main Flask app and routes
- `db.py` - sqlite3 helper + schema init
- `forms.py` - WTForms definitions
- `templates/` - Jinja2 templates
- `static/` - JS and CSS
