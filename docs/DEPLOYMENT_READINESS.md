# ExpenseFlow deployment readiness

## Database migration order

1. Back up the existing `expense_manager` database in MySQL Workbench.
2. Run `database/migrations/002_full_feature_pack.sql` only after reviewing its statements and confirming the schema backup exists.
3. Run `database/migrations/003_production_alignment.sql`.
4. Confirm the income API using both `/income` and `/api/features/income`.

The 003 migration is additive and does not drop tables or financial rows. It aligns the income `category`/`notes` columns and creates login-event and Google-identity storage. It does not implement Google OAuth by itself.

## Current implementation vs configuration still required

- Email/password registration uses email OTP in the existing backend.
- Phone OTP routes use Twilio REST API; real SMS requires valid Twilio credentials and a verified/approved sender/destination as applicable.
- Google Identity Services sign-in and authenticated account-link routes are present. The browser initialization requires the public `GOOGLE_CLIENT_ID`; verify the authorized JavaScript origins and test sign-in/linking in the browser before deployment.
- Admin endpoints exist; login events are recorded for password logins after applying migration 003. Restrict admin accounts to trusted operators.
- Set production secrets in Railway/Vercel environment settings. Never commit `.env`.
- Deploy Flask through Gunicorn, not `flask run` or the development server.
- Configure exact Vercel origin in backend CORS and cookie/CSRF settings before using cross-site sessions.
- Verify every API scopes reads/writes to the authenticated user before production use.
