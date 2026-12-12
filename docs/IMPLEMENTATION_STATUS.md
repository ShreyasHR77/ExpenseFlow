# Implementation status

| Module | Included | Notes |
|---|---|---|
| Authentication/email OTP | Yes (existing) | Requires SMTP configuration |
| Expenses/budgets/recurring | Yes (existing) | Existing routes retained |
| Income | Yes | Existing base addition |
| Savings goals | Yes | CRUD API + feature portal |
| Subscriptions | Yes | CRUD API + feature portal |
| Loans/debts | Yes | CRUD API + feature portal |
| Financial accounts | Yes | Account register; not bank syncing |
| Financial calendar | Yes | Event CRUD; no push scheduler |
| In-app notifications | Partial | Inbox + mark-read API; delivery queue not built |
| Notification preferences | API | Preference storage; no full channel dispatcher |
| SMS phone verification | Yes, initial | Twilio OTP request/verify; requires provider credentials and live validation |
| Admin dashboard | Yes, initial | Promote admin via CLI; overview and account activation |
| Audit logs | Initial | Feature actions logged |
| Smart insights | Yes, basic | Descriptive 30-day totals/category aggregation |
| PDF/Excel export | Yes, initial | Combined expense/income transaction exports |
| Device/session management | Not included | Future hardening |
| 2FA | Not included | Future hardening |
| Profile picture/support/privacy pages | Not included | Future work |

Do not describe this development build as production-ready. Validate live MySQL integration and configure external services before deployment.


## Google Sign-In integration update
- Added Google Identity Services sign-in button to the login screen.
- Flask verifies Google ID tokens server-side against `GOOGLE_CLIENT_ID`.
- New Google users are stored in `google_identities`; login events record `auth_method=google`.
- Existing password accounts with the same email are not silently linked; users must authenticate with the existing method first.
- The OAuth Client Secret is not used by this GIS credential flow.
