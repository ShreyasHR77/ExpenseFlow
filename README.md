# ExpenseFlow – Personal Finance Management System

ExpenseFlow is a full-stack personal finance management web application designed to help users manage their income, track expenses, monitor budgets and understand their spending habits.

Built using Python Flask, MySQL, HTML, CSS and JavaScript, ExpenseFlow provides a responsive interface with authentication, financial summaries, monthly reports and expense export functionality.

**Live Application:** Add your actual Render URL here.

**GitHub Repository:** https://github.com/ShreyasHR77/ExpenseFlow

---

## Features

### 1. User Authentication
- User registration and login.
- Email OTP verification during registration.
- Google Sign-In integration.
- Password reset functionality.
- Session-based authentication.
- User profile management.
- Change password and account management features.

### 2. Expense Management
- Add, view, edit and delete expenses.
- Search, filter and sort expense records.
- Filter by category and date.
- Store expense title, amount, category, date and description.
- Support payment methods and tags.

### 3. Income Management
- Record income from different sources.
- View and manage income records.
- View monthly income summaries.

### 4. Dashboard and Analytics
- View total expenses.
- Monitor current-month spending.
- View transaction count and average expense.
- Review recent transactions.
- View monthly spending activity.
- Analyze category-wise expense distribution.

### 5. Budget Management
- Create monthly budgets for expense categories.
- Update existing budgets.
- View budget utilization.
- Monitor remaining budget amounts.
- Receive spending alerts based on budget utilization.

### 6. Monthly Financial Reports
- Select a month and year.
- Generate monthly expense reports.
- View total expenses and transaction count.
- Calculate average expense.
- View category-wise spending.
- Review individual expense transactions.

### 7. CSV Export
- Export expense records to CSV.
- Export filtered expense data.
- Apply search, category and date filters.
- Download transaction details, including title, amount, category, date and description.

### 8. Additional Features
- Recurring expense functionality.
- Responsive desktop and mobile interface.
- Theme customization.
- Currency and date-format preferences.
- Optional Twilio SMS integration.

Some integrations require provider configuration and credentials.

---

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | HTML5, CSS3, JavaScript |
| Backend | Python, Flask |
| Database | MySQL |
| Authentication | Flask sessions, Werkzeug, Google Identity Services |
| Email | SMTP |
| Optional SMS | Twilio |
| Data Export | CSV |
| PDF / Excel Libraries | ReportLab, OpenPyXL |
| Version Control | Git and GitHub |
| Deployment | Render |

---

## Project Architecture

```text
                 USER
                   |
                   v
          FRONTEND INTERFACE
           HTML / CSS / JS
                   |
                   v
             FLASK BACKEND
             Python / Flask
                   |
          +--------+--------+
          |        |        |
          v        v        v
       LOGIN    FINANCIAL   REPORTS
       SYSTEM   OPERATIONS  & EXPORT
          |        |        |
          +--------+--------+
                   |
                   v
              MYSQL DATABASE
```

---

## Project Structure

```text
ExpenseFlow/
|
|-- backend/
|   |-- app.py
|   |-- database.py
|   |-- requirements.txt
|
|-- frontend/
|   |-- index.html
|   |-- style.css
|   |-- script.js
|
|-- database/
|   |-- schema.sql
|   |-- fresh_schema.sql
|   |-- migrations/
|
|-- uploads/
|-- .env.example
|-- .gitignore
|-- README.md
```

---

## Installation and Local Setup

### Prerequisites
- Python 3.14 or a compatible Python version.
- MySQL Server.
- Git.
- Visual Studio Code (recommended).

### Step 1: Clone the Repository

```powershell
git clone https://github.com/ShreyasHR77/ExpenseFlow.git
cd ExpenseFlow
```

### Step 2: Create a Virtual Environment

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

### Step 3: Install Dependencies

```powershell
python -m pip install -r backend\requirements.txt
```

Verify dependencies:

```powershell
python -m pip check
```

### Step 4: Configure Environment Variables

Create a `.env` file in the project root using `.env.example` as the template.

Configure Flask and MySQL credentials:

```env
APP_ENV=development
FLASK_SECRET_KEY=your_random_secret_key
COOKIE_SECURE=False
SESSION_HOURS=12

DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=your_mysql_username
DB_PASSWORD=your_mysql_password
DB_NAME=expense_manager
```

Configure email, Google and Twilio credentials when using those integrations.

**Never upload your actual `.env` file or secret credentials to GitHub.**

### Step 5: Configure MySQL

1. Start your MySQL server.
2. Create or select the database.
3. Configure database credentials in `.env`.
4. Apply the appropriate database schema for your installation.

Back up an existing database before applying any schema or migration. Do not execute every SQL file without checking the intended migration sequence.

### Step 6: Start the Application

```powershell
python backend\app.py
```

Open:

[http://127.0.0.1:5000](https://expense-manager-rjd1.onrender.com/)

---

## Security Features

- Password hashing using Werkzeug.
- Session-based authentication.
- Protected authenticated routes.
- CSRF protection for state-changing requests.
- Login rate limiting.
- Server-side input validation.
- User-specific access to financial records.
- Environment-based configuration for sensitive credentials.
- CSV spreadsheet formula-injection protection.

Production deployments should use HTTPS, secure cookie settings and strong database credentials.

---

## Deployment

ExpenseFlow is deployed using **Render** and connected to its GitHub repository.

Deployment overview:

1. Connect the ExpenseFlow repository to Render.
2. Configure the Flask application and production start command.
3. Configure the MySQL database connection.
4. Add required environment variables in Render.
5. Deploy the application.
6. Review deployment logs.
7. Verify the live application and database connectivity.

Production credentials must be configured through Render environment settings rather than committed to GitHub.

---

## Version Control

The project is maintained using Git and GitHub.

**Repository:** https://github.com/ShreyasHR77/ExpenseFlow

**Default Branch:** `main`

Changes are tracked through Git commits and pushed to the GitHub repository.

---

## Author

**Shreyas H R**

Information Science and Engineering

ExpenseFlow – Personal Finance Management System

---

## License

This project is developed as an educational and personal software project.
