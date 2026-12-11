# ExpenseFlow – Expense Manager

A Flask + MySQL personal expense tracker. The application uses a green-and-white interface and supports separate user accounts.

## Requirements
- Python 3.11+ (tested for syntax with Python 3.14)
- MySQL 8+
- A database named `expense_manager`

## Project setup
1. Keep your existing `.env` file. Do not commit or share it.
2. Create/activate your virtual environment.
3. Install dependencies:

   ```powershell
   python -m pip install -r backend/requirements.txt
   ```

4. Ensure `.env` contains:

   ```dotenv
   DB_HOST=127.0.0.1
   DB_PORT=3306
   DB_USER=your_mysql_user
   DB_PASSWORD=your_mysql_password
   DB_NAME=expense_manager
   FLASK_SECRET_KEY=use-a-long-random-secret
   APP_ENV=development
   COOKIE_SECURE=False
   SESSION_HOURS=12
   LOGIN_MAX_ATTEMPTS=5
   LOGIN_WINDOW_SECONDS=900
   ```

5. Back up your database before migrating. Example:

   ```powershell
   mysqldump -u your_mysql_user -p expense_manager > expense_manager_backup.sql
   ```

6. Run the additive migration from the project root:

   ```powershell
   python backend/migrate_phase1_5.py
   ```

7. Start the app:

   ```powershell
   python backend/app.py
   ```

8. Open `http://127.0.0.1:5000`.

## Optional password-reset email configuration
Password reset uses SMTP. Configure these values in `.env` to enable email delivery:

```dotenv
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_USER=your_smtp_username
SMTP_PASSWORD=your_smtp_password
SMTP_FROM=ExpenseFlow <noreply@example.com>
APP_BASE_URL=http://127.0.0.1:5000
```

Use the SMTP credentials supplied by your email provider. Do not place secrets in frontend files. In production, use HTTPS, set `COOKIE_SECURE=True`, set `APP_ENV=production`, and use a strong secret key. The reset endpoint intentionally returns the same public message whether or not an email exists.

## Existing data and safe update
- This package does not include `.env`, `venv`, or your MySQL database.
- The migration only adds columns/tables; it does not drop existing data.
- Back up the project and database before copying files or running migrations.
- Do not delete your existing database or `.env`.

## Implemented features
- Registration with password confirmation and password hashing.
- Login/logout, session checks, session lifetime and login-attempt throttling.
- Profile name/currency/date-format updates and password change.
- Email-based password reset when SMTP is configured.
- Account deletion after password confirmation.
- Expense add/view/edit/delete, filtering, sorting, CSV export, payment method and tags.
- Paginated expense API.
- Dashboard summary API for today/week/month/year and recent transactions.
- Monthly category budgets, progress alerts, budget update/delete.
- Recurring expense create/list/activate/deactivate/delete APIs. Due items are processed when the signed-in user opens the dashboard; this is not a background scheduler.
- User-scoped database queries and parameterized SQL for application data.

## Important limitations
- Profile editing currently uses simple browser prompts rather than a dedicated settings page.
- Receipt file upload, profile photos, PDF export, annual/custom-range report screens, budget carry-forward, and a dedicated recurring-expense management screen are not included.
- Recurring schedules are processed on dashboard login/open, not by a server-side background scheduler. If the user does not open the app, due items wait until the next visit.
- Login throttling is in-process; production multi-worker deployments should use a shared rate limiter.
- This archive has not been run against your private MySQL database or tested in a real browser in this environment. Complete the verification checklist below before relying on it.

## Verification checklist
- [ ] Back up the database and project folder.
- [ ] Run the migration and confirm it completes without errors.
- [ ] Register two users and verify each sees only their own data.
- [ ] Test login, wrong-password handling, throttling, logout and session expiry.
- [ ] Test password reset with configured SMTP.
- [ ] Test expense create/edit/delete, validation, filters, sorting and CSV export.
- [ ] Test budget create/update/delete and 80%/100% warnings.
- [ ] Test recurring item processing and confirm each due occurrence is created once.
- [ ] Test profile update, password change and account deletion using a disposable account.
- [ ] Check responsive layout and browser console on desktop and mobile.
