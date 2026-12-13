# ExpenseFlow

ExpenseFlow is a web-based personal expense management application built with **Python, Flask, MySQL, HTML, CSS and JavaScript**. It provides a dashboard for recording and reviewing personal finances through a responsive interface for desktop and mobile browsers.

> **Live application:** Add your public Render URL here before publishing this README.

## Features

- User registration and authentication
- Google sign-in (when Google Identity Services is configured)
- Email OTP and password-reset flows (when mail settings are configured)
- Expense and income tracking
- Budget management
- Recurring expenses
- Monthly reports and CSV export
- User profile and dashboard views
- CSRF protection and server-side request validation
- MySQL-backed data storage
- Responsive layout and theme toggle
- Optional Twilio SMS integration (when configured)

Some integrations require provider credentials and environment variables. Availability depends on the deployment configuration.

## Technology stack

| Layer | Technologies |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, Flask |
| Database | MySQL |
| Authentication integrations | Google Identity Services; email OTP |
| Optional messaging | Twilio |
| Hosting | Render |

## Project structure

```text
expense-manager/
├── backend/       # Flask application and database helpers
├── frontend/      # HTML, CSS and JavaScript assets
├── database/      # Database schema and SQL migrations
├── uploads/       # User-uploaded files (keep private; do not commit user data)
├── .env.example   # Environment variable template
└── README.md
```

## Run locally

### Requirements

- Python 3.10 or newer (use the version supported by your installed dependencies)
- MySQL server
- Git

### Setup

1. Clone the repository and enter the project directory:

   ```powershell
   git clone https://github.com/ShreyasHR77/expense-manager.git
   cd expense-manager
   ```

2. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install backend dependencies:

   ```powershell
   python -m pip install -r backend/requirements.txt
   ```

4. Create a local `.env` file by copying `.env.example`, then fill in your own Flask, MySQL and mail settings. Never commit `.env`.

5. Create the MySQL database and apply the schema that matches your project installation. **Back up an existing database before applying any schema or migration.** Do not run every SQL file blindly; use the migration sequence intended for your current database.

6. Start the Flask application from the repository root:

   ```powershell
   python backend/app.py
   ```

7. Open `http://127.0.0.1:5000` in your browser.

## Deployment notes (Render)

- Connect the GitHub repository to a Render Web Service and deploy the `main` branch.
- Configure the service's start command and Python build/install steps to match the repository and Render runtime. For a production deployment, use a production WSGI server such as Gunicorn if it is included in the deployment dependencies and configured for this application.
- Add production environment variables in the Render service dashboard. Do not upload `.env` or paste secrets into source files.
- Set `COOKIE_SECURE=True` when the app is served over HTTPS.
- Set `FLASK_SECRET_KEY` to a long, random secret. Use production MySQL connection details and ensure the database is reachable from Render.
- Configure Google and email provider settings only if those sign-in and messaging features are enabled. Add the correct deployed origin/redirect values in the relevant provider consoles.
- After deployment, check the Render deployment logs and test sign-in, database-backed pages and key actions on both desktop and mobile.

The exact Render build/start commands and database provider settings depend on the service configuration; confirm them in your Render dashboard rather than copying example values blindly.

## Environment variables

See [`.env.example`](.env.example) for the template. At minimum, configure `FLASK_SECRET_KEY` and the `DB_*` values for the database. Mail, Google sign-in and Twilio variables are integration-specific and may be optional depending on the features you use.

## Security

- Never commit `.env`, API credentials, app passwords, database dumps, private keys or real user data.
- Use a unique production `FLASK_SECRET_KEY` and strong database credentials.
- Keep production cookies secure over HTTPS.
- Back up the database before schema changes or migrations.

## Contributing

Changes should be tested locally before being pushed to the deployment branch. Keep secrets and local environment files out of commits, and avoid applying database migrations without a verified backup and migration plan.
