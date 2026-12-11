# ExpenseFlow Phase 1-5 working update

This is an intermediate working code update based on the uploaded project archive. It is not yet a production-ready release and has not been tested against your live MySQL database or in a browser.

## Before using it
1. Back up the project folder and export the `expense_manager` MySQL database.
2. Keep your existing `.env` file private and do not replace it with this archive.
3. Keep your existing `venv` folder; it is not included here.
4. Copy the updated `backend` and `frontend` folders into your existing project only after making a backup.

## Database migration
From the project root, with the virtual environment activated, run:

```powershell
python backend/migrate_phase1_5.py
```

The migration is additive: it adds profile preferences, expense metadata and two support tables. It does not drop existing tables or rows. Review and back up the database before running it.

## Start the application

```powershell
python backend/app.py
```

Open `http://127.0.0.1:5000`.

## Configuration
Optional `.env` settings:

```dotenv
SESSION_HOURS=12
LOGIN_MAX_ATTEMPTS=5
LOGIN_WINDOW_SECONDS=900
APP_ENV=development
COOKIE_SECURE=False
```

Set `COOKIE_SECURE=True` only when serving the site over HTTPS. Set `APP_ENV=production` in production.

## Implemented in this working update
- Login attempt throttling (process-local; use a shared limiter for multi-worker production deployments).
- Configurable session lifetime and session refresh.
- Profile read/update API and password-change API.
- Dashboard summary API.
- Paginated expense API.
- Expense payment method and tags in add/edit UI and API.
- Budget edit and delete APIs with per-user ownership checks, plus edit/delete controls in the budget cards.
- Recurring-expense create/list/activate/deactivate/delete APIs (scheduled charges are not automatically posted).
- Additive database migration for new fields/support tables.
- Registration password confirmation in the UI.

## Not yet complete / requires the next implementation pass
- Email-based password reset and email delivery configuration.
- Full profile settings UI, account deletion and photo upload.
- Recurring-expense management UI and automatic scheduler; the API is available but does not automatically create transactions.
- Receipt upload and secure file serving.
- Budget carry-forward and month-to-month comparison.
- Wire the new dashboard summary and pagination APIs into the dashboard UI.
- Full date-range filtering, PDF export and annual/custom reports.
- End-to-end browser and live-MySQL testing.

Do not treat syntax checks as end-to-end tests. Do not deploy until the remaining items and the consolidated test plan are completed.


## Validation performed
- Python bytecode compilation passed for backend Python files.
- JavaScript syntax check passed with Node.js.
- No live database migration or browser end-to-end test has been run.

## Additional completion pass
- Added token-hash based password-reset endpoints with 30-minute expiry and optional SMTP delivery.
- Added password-confirmed account deletion.
- Added a recurring-expense due-processing endpoint; the dashboard invokes it after login/open so due occurrences are inserted and the next due date advances transactionally.
- Added basic profile controls in the top bar and a forgot-password action in the login screen.
- Disabled Flask debug mode by default; enable explicitly with FLASK_DEBUG=True only for local development.
- Updated README with setup, SMTP configuration, backup, limitations and verification checklist.

## Remaining limitations
Receipt upload, profile photos, dedicated recurring-expense management screen, PDF export, annual/custom-range reporting, budget carry-forward and a dedicated profile settings page remain outside this delivery. The password-reset email requires SMTP settings. Full live-MySQL and browser testing still requires the user's local environment.
