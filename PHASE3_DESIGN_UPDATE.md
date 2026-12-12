# ExpenseFlow Phase 3.1 — E-only emerald layout revision

## Changes in this package
- Hides the legacy left sidebar and uses a full-width application shell.
- Keeps a horizontal top navigation bar across the application.
- Uses the supplied ExpenseFlow E mark for the login brand, navbar, profile avatar entry points, and footer.
- Removes the generated human profile avatar asset; no human portrait is used.
- Applies a forest/emerald/mint palette derived from the supplied brand mark.
- Makes the footer full viewport width after the dashboard content.
- Preserves existing backend routes, database schema/migrations, feature modules, and form IDs.

## Static validation
- `python -m compileall -q backend`
- `node --check frontend/script.js`
- `python tests/package_smoke_check.py`

These checks passed when this package was assembled. They do not replace browser testing, OAuth verification, email delivery checks, or live MySQL integration testing.

## Setup
Copy the user's existing `.env` into the project root. Do not run database reset scripts or old migrations against an existing database.
