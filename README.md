# Expense Manager — consolidated feature build

This is a consolidated project package based on your supplied ExpenseFlow source. It retains the original White & Azure dashboard and adds a separate feature workspace at `/features`. It is a development build; see `docs/FEATURES_AND_SETUP.md` for implemented features and remaining integration work.

## New modules in this build
- Income management (carried from base)
- Savings goals
- Subscriptions tracker
- Debt and loan tracker
- Financial accounts list
- Financial calendar events
- In-app notification inbox and preferences API
- Admin overview, user activation/deactivation and audit log view
- 30-day spending/income insights
- Optional Twilio SMS test adapter

## Existing modules retained
Email OTP registration, login/logout, password reset, expenses, budgets, recurring expenses, profile, monthly reports, CSV export, CSRF protection, persistent rate limiting, responsive White & Azure design and theme toggle.

## Quick start
1. Back up your existing database. Keep the old project folder untouched.
2. Create `.env` from `.env.example`; use your own credentials.
3. Install: `python -m pip install -r backend/requirements.txt`.
4. Apply `database/migrations/002_full_feature_pack.sql` to your existing database after backup.
5. Run: `python backend/app.py`.
6. Log in and visit `http://127.0.0.1:5000/features`.

See `docs/FEATURES_AND_SETUP.md` for full Windows instructions, admin setup and integration limitations. Never upload `.env`, credentials, database backups or real user data to GitHub.
