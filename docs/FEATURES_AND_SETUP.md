# Complete feature pack — implementation notes

## Included in this package
- Existing ExpenseFlow base: registration email OTP, login/logout, password reset, expenses, budgets, recurring expenses, profile, CSV and monthly report routes.
- Income CRUD API and UI addition from the base package.
- New authenticated CRUD APIs: savings goals, subscriptions, debts/loans, financial accounts and financial calendar events.
- In-app notification inbox and notification preference API.
- Admin overview, user activation/deactivation and audit-log views. Admin access requires a user promoted with the owner-run CLI.
- Last-30-day income/expense summary and category insights.
- Optional Twilio SMS adapter with phone-number OTP request/verification and test notification, configured only through environment variables.
- Authenticated combined transaction exports in PDF and Excel formats.
- Responsive White & Azure feature portal at `/features`; it is separate from the existing dashboard so the original dashboard layout is preserved.

## Important boundaries
- This package does not claim that a third-party SMS account is configured. Set Twilio credentials and validate sender/number permissions before using SMS. The current SMS route is a test notification adapter, not a production OTP lifecycle.
- Email and SMS notification delivery preferences are stored, but full background delivery scheduling and provider retry queues are not included.
- Smart insights are descriptive calculations, not AI-generated financial advice.
- PDF/Excel exports cover recorded expense and income transactions; they do not yet include every module (such as subscription/debt histories).
- Device/session management, 2FA, support ticket workflow, profile photo upload, and automated recurring billing scheduler remain future hardening tasks.
- Apply migration 002 only after a fresh backup. Existing database records are not dropped. `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` requires a compatible MySQL 8 version; if your server rejects it, apply the ALTER statements individually after checking `SHOW COLUMNS`.

## Install / update on Windows
1. Back up `expense_manager` with mysqldump. Do not overwrite your old project folder.
2. Extract the ZIP and open the extracted folder in VS Code.
3. Create `.env` from `.env.example`, enter your existing DB and SMTP settings, and generate a new random Flask secret. Do not share `.env`.
4. Activate your virtual environment and run `python -m pip install -r backend\requirements.txt`.
5. For a brand-new empty database, apply `database/fresh_schema.sql`, then `database/schema.sql`, then migrations 001 and 002. For an existing database, do not import a fresh schema. Apply `database/migrations/002_full_feature_pack.sql` after backup; income migration 001 is already represented in the base package.
6. Run `python backend/app.py`. Log in and open `/features`.
7. To enable admin, register your intended admin user, then run `python backend/create_admin.py you@example.com`. Keep admin credentials private.
8. For optional phone verification, configure Twilio variables, open `/features`, enter an international phone number, select Send phone OTP, then enter the code and select Verify phone. SMS delivery requires a valid Twilio account, approved sender and destination permissions.

## Tests
Run `python -m compileall backend` and `python -m pytest tests`. A live MySQL/SMTP/Twilio integration test still requires your own local services and credentials.
