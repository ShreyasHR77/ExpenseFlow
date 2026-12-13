
import csv
import io
import os
import re
import hashlib
import hmac
import secrets
import json
import urllib.request
from email.message import EmailMessage
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
import urllib.error

from flask import (
    Flask,
    jsonify,
    request,
    session,
    send_from_directory,
    make_response
)
from werkzeug.security import generate_password_hash, check_password_hash

from database import get_db_connection


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app = Flask(
    __name__,
    static_folder=str(FRONTEND_DIR),
    static_url_path=""
)

app.secret_key = os.getenv("FLASK_SECRET_KEY")

if not app.secret_key:
    raise RuntimeError("FLASK_SECRET_KEY is missing from the .env file.")

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "False").lower() == "true",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=int(os.getenv("SESSION_HOURS", "12"))),
    SESSION_REFRESH_EACH_REQUEST=True
)


# --------------------------------------------------
# CSRF PROTECTION
# --------------------------------------------------

CSRF_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
CSRF_SESSION_KEY = "csrf_token"

@app.before_request
def enforce_csrf_protection():
    """Require a session-bound CSRF token for every state-changing request."""
    if request.method in CSRF_SAFE_METHODS:
        return None

    expected_token = session.get(CSRF_SESSION_KEY)
    supplied_token = request.headers.get("X-CSRF-Token", "")

    if (not expected_token or not supplied_token or
            not hmac.compare_digest(expected_token, supplied_token)):
        return jsonify({"error": "Your security token is missing or expired. Refresh the page and try again."}), 403

    return None

@app.route("/csrf-token", methods=["GET"])
def get_csrf_token():
    """Create or return the CSRF token associated with this browser session."""
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return jsonify({"csrf_token": token})

LOGIN_MAX_ATTEMPTS = int(os.getenv("LOGIN_MAX_ATTEMPTS", "5"))
LOGIN_WINDOW_SECONDS = int(os.getenv("LOGIN_WINDOW_SECONDS", "900"))
LOGIN_IP_MAX_ATTEMPTS = int(os.getenv("LOGIN_IP_MAX_ATTEMPTS", "20"))
LOGIN_IP_WINDOW_SECONDS = int(os.getenv("LOGIN_IP_WINDOW_SECONDS", "900"))
FORGOT_PASSWORD_IP_MAX = int(os.getenv("FORGOT_PASSWORD_IP_MAX", "10"))
FORGOT_PASSWORD_WINDOW_SECONDS = int(os.getenv("FORGOT_PASSWORD_WINDOW_SECONDS", "3600"))
OTP_TTL_MINUTES = 5
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_SECONDS = 60
OTP_MAX_SENDS_PER_HOUR = 5
ALLOWED_PAYMENT_METHODS = {"Cash", "UPI", "Card", "Bank Transfer"}

ALLOWED_CATEGORIES = {
    "Food",
    "Travel",
    "Shopping",
    "Education",
    "Entertainment",
    "Other"
}


# --------------------------------------------------
# DATABASE HELPER
# --------------------------------------------------

def rate_limit_key(scope, value):
    """Return a non-reversible database key for a rate-limit bucket."""
    raw = f"{scope}:{value}".encode("utf-8", errors="replace")
    return hashlib.sha256(raw).hexdigest()


def consume_rate_limit(cursor, scope, value, limit, window_seconds):
    """Atomically count one attempt in a MySQL fixed-window bucket."""
    key = rate_limit_key(scope, value)
    cursor.execute(
        """
        INSERT INTO rate_limit_buckets (bucket_key, window_started_at, attempt_count)
        VALUES (%s, UTC_TIMESTAMP(), 1)
        ON DUPLICATE KEY UPDATE
            attempt_count = IF(
                window_started_at <= DATE_SUB(UTC_TIMESTAMP(), INTERVAL %s SECOND),
                1,
                attempt_count + 1
            ),
            window_started_at = IF(
                window_started_at <= DATE_SUB(UTC_TIMESTAMP(), INTERVAL %s SECOND),
                UTC_TIMESTAMP(),
                window_started_at
            )
        """,
        (key, int(window_seconds), int(window_seconds))
    )
    cursor.execute(
        "SELECT attempt_count, window_started_at FROM rate_limit_buckets WHERE bucket_key=%s",
        (key,)
    )
    row = cursor.fetchone()
    return bool(row and int(row["attempt_count"]) <= int(limit))


def close_database(connection=None, cursor=None):
    if cursor:
        cursor.close()

    if connection and connection.is_connected():
        connection.close()


# --------------------------------------------------
# VALIDATION HELPERS
# --------------------------------------------------

def validate_amount(value):
    try:
        amount = Decimal(str(value))

        if not amount.is_finite() or amount <= 0:
            return None

        if amount >= Decimal("100000000"):
            return None

        if amount.as_tuple().exponent < -2:
            return None

        return amount

    except (InvalidOperation, ValueError, TypeError):
        return None


def validate_expense(data):
    if not isinstance(data, dict):
        return None, "Invalid request data."

    title = str(data.get("title", "")).strip()
    category = str(data.get("category", "")).strip()
    description = str(data.get("description", "")).strip()
    payment_method = str(data.get("payment_mettplib.SMTPhod", "Cash")).strip()
    tags = str(data.get("tags", "")).strip()
    amount = validate_amount(data.get("amount"))

    if not title:
        return None, "Expense title is required."

    if len(title) > 100:
        return None, "Title cannot exceed 100 characters."

    if category not in ALLOWED_CATEGORIES:
        return None, "Please select a valid category."

    if len(description) > 65535:
        return None, "Description is too long."

    if payment_method not in ALLOWED_PAYMENT_METHODS:
        return None, "Select a valid payment method."

    if len(tags) > 500:
        return None, "Tags cannot exceed 500 characters."

    if amount is None:
        return None, "Enter a valid amount greater than zero."

    try:
        expense_date = date.fromisoformat(
            str(data.get("expense_date", ""))
        )
    except (ValueError, TypeError):
        return None, "Enter a valid expense date."

    return {
        "title": title,
        "amount": amount,
        "category": category,
        "expense_date": expense_date,
        "description": description,
        "payment_method": payment_method,
        "tags": tags
    }, None


def validate_month_year(month, year):
    try:
        month = int(month)
        year = int(year)

        if month < 1 or month > 12:
            return None, None

        if year < 2000 or year > 2100:
            return None, None

        return month, year

    except (ValueError, TypeError):
        return None, None


def get_logged_in_user():
    return session.get("user_id")


def expense_filters():
    conditions = ["user_id = %s"]
    values = [get_logged_in_user()]

    category = request.args.get("category", "").strip()
    search = request.args.get("search", "").strip()
    expense_date = request.args.get("date", "").strip()

    if category:
        if category not in ALLOWED_CATEGORIES:
            return None, None, "Invalid category filter."

        conditions.append("category = %s")
        values.append(category)

    if search:
        conditions.append("title LIKE %s")
        values.append(f"%{search}%")

    if expense_date:
        try:
            date.fromisoformat(expense_date)
        except ValueError:
            return None, None, "Invalid date filter."

        conditions.append("expense_date = %s")
        values.append(expense_date)

    return conditions, values, None


def expense_order():
    sort = request.args.get("sort", "newest").lower()

    sort_options = {
        "newest": "expense_date DESC, id DESC",
        "oldest": "expense_date ASC, id ASC",
        "amount_high": "amount DESC, expense_date DESC",
        "amount_low": "amount ASC, expense_date DESC"
    }

    return sort_options.get(sort, sort_options["newest"])


# --------------------------------------------------
# HOME PAGE
# --------------------------------------------------

@app.route("/")
def home():
    return send_from_directory(FRONTEND_DIR, "index.html")


# --------------------------------------------------
# USER REGISTRATION
# --------------------------------------------------

def registration_otp_hash(email, otp):
    secret = (app.secret_key or "").encode("utf-8")
    message = f"expenseflow-registration:{email}:{otp}".encode("utf-8")
    return hmac.new(secret, message, hashlib.sha256).hexdigest()



def send_registration_otp(email, otp):
    api_key = os.getenv("RESEND_API_KEY")
    sender = os.getenv("RESEND_FROM_EMAIL", "onboarding@resend.dev")

    if not api_key:
        raise RuntimeError("RESEND_API_KEY is missing.")

    message = EmailMessage()
    message["Subject"] = "Your ExpenseFlow verification code"
    message["From"] = sender
    message["To"] = email
    message.set_content(
        f"Your ExpenseFlow verification code is: {otp}\n\n"
        f"This code expires in {OTP_TTL_MINUTES} minutes.\n"
        "If you did not request this code, you can ignore this email."
    )

    payload = {
        "from": sender,
        "to": [email],
        "subject": str(message["Subject"]),
        "text": message.get_content()
    }

    
    resend_request = urllib.request.Request(
        "https://api.resend.com/emails",
        data=json.dumps(payload).encode("utf-8"),
       headers={
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json",
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
},
        method="POST"
    )

    try:
        with urllib.request.urlopen(resend_request, timeout=20) as response:
            response.read()
    except urllib.error.HTTPError as error:
        print("RESEND ERROR:", error.code)
        print("RESEND DETAILS:", error.read().decode("utf-8"))
        raise




def validate_registration_details(data):
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")

    if not name or not email or not password:
        return None, "All fields are required."
    if len(name) > 100:
        return None, "Name cannot exceed 100 characters."
    if len(email) > 150 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return None, "Enter a valid email address."
    if not isinstance(password, str) or len(password) < 8:
        return None, "Password must contain at least 8 characters."
    return {"name": name, "email": email, "password_hash": generate_password_hash(password)}, None


@app.route("/register", methods=["POST"])
def register():
    """Start registration by emailing a short-lived OTP; no user is created yet."""
    data = request.get_json(silent=True) or {}
    details, error = validate_registration_details(data)
    if error:
        return jsonify({"error": error}), 400

    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT id FROM users WHERE email=%s", (details["email"],))
        if cursor.fetchone():
            return jsonify({"error": "This email is already registered."}), 409

        now = datetime.now()
        cursor.execute("""SELECT created_at FROM registration_otps
                          WHERE email=%s ORDER BY created_at DESC LIMIT 1""", (details["email"],))
        previous = cursor.fetchone()
        if previous and (now - previous["created_at"]).total_seconds() < OTP_RESEND_SECONDS:
            return jsonify({"error": "Please wait 60 seconds before requesting another code."}), 429
        cursor.execute("""SELECT COUNT(*) AS total FROM registration_otp_send_log
                          WHERE email=%s AND sent_at >= %s""",
                       (details["email"], now - timedelta(hours=1)))
        if cursor.fetchone()["total"] >= OTP_MAX_SENDS_PER_HOUR:
            return jsonify({"error": "Too many verification emails. Try again in an hour."}), 429

        otp = f"{secrets.randbelow(1000000):06d}"
        otp_hash = registration_otp_hash(details["email"], otp)
        cursor.execute("""INSERT INTO registration_otps
            (email, name, password_hash, otp_hash, expires_at, attempts, created_at)
            VALUES (%s,%s,%s,%s,%s,0,%s)
            ON DUPLICATE KEY UPDATE name=VALUES(name), password_hash=VALUES(password_hash),
            otp_hash=VALUES(otp_hash), expires_at=VALUES(expires_at), attempts=0,
            created_at=VALUES(created_at)""",
            (details["email"], details["name"], details["password_hash"], otp_hash,
             now + timedelta(minutes=OTP_TTL_MINUTES), now))
        cursor.execute("INSERT INTO registration_otp_send_log (email, sent_at) VALUES (%s,%s)",
                       (details["email"], now))
        connection.commit()
        try:
            send_registration_otp(details["email"], otp)
        except Exception:
            cursor.execute("DELETE FROM registration_otps WHERE email=%s", (details["email"],))
            connection.commit()
            app.logger.exception("Sending registration verification email failed.")
            return jsonify({"error": "Unable to send the verification email. Check the email settings and try again."}), 503

        return jsonify({"message": "A verification code has been sent to your email.",
                        "email": details["email"], "expires_in": OTP_TTL_MINUTES * 60}), 200
    except Exception:
        if connection:
            connection.rollback()
        app.logger.exception("Starting registration failed.")
        return jsonify({"error": "Unable to start registration."}), 500
    finally:
        close_database(connection, cursor)


@app.route("/verify-registration-otp", methods=["POST"])
def verify_registration_otp():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    otp = str(data.get("otp", "")).strip()
    if not email or not re.fullmatch(r"\d{6}", otp):
        return jsonify({"error": "Enter the email address and 6-digit code."}), 400

    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM registration_otps WHERE email=%s", (email,))
        pending = cursor.fetchone()
        if not pending:
            return jsonify({"error": "No pending verification found. Please register again."}), 404

        now = datetime.now()
        if pending["expires_at"] <= now:
            cursor.execute("DELETE FROM registration_otps WHERE email=%s", (email,))
            connection.commit()
            return jsonify({"error": "The code has expired. Please register again."}), 400
        if pending["attempts"] >= OTP_MAX_ATTEMPTS:
            cursor.execute("DELETE FROM registration_otps WHERE email=%s", (email,))
            connection.commit()
            return jsonify({"error": "Too many incorrect attempts. Please register again."}), 429

        expected = registration_otp_hash(email, otp)
        if not hmac.compare_digest(expected, pending["otp_hash"]):
            cursor.execute("UPDATE registration_otps SET attempts=attempts+1 WHERE email=%s", (email,))
            connection.commit()
            remaining = max(0, OTP_MAX_ATTEMPTS - pending["attempts"] - 1)
            return jsonify({"error": f"Incorrect code. {remaining} attempt(s) remaining."}), 400

        cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
        if cursor.fetchone():
            cursor.execute("DELETE FROM registration_otps WHERE email=%s", (email,))
            connection.commit()
            return jsonify({"error": "This email is already registered."}), 409

        cursor.execute("INSERT INTO users (name,email,password_hash) VALUES (%s,%s,%s)",
                       (pending["name"], email, pending["password_hash"]))
        cursor.execute("DELETE FROM registration_otps WHERE email=%s", (email,))
        connection.commit()
        return jsonify({"message": "Email verified and account created. Please log in."}), 201
    except Exception:
        if connection:
            connection.rollback()
        app.logger.exception("Registration OTP verification failed.")
        return jsonify({"error": "Unable to verify the code."}), 500
    finally:
        close_database(connection, cursor)


@app.route("/resend-registration-otp", methods=["POST"])
def resend_registration_otp():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    if not email or len(email) > 150:
        return jsonify({"error": "Enter a valid email address."}), 400

    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        client_ip = request.remote_addr or "unknown"
        allowed = consume_rate_limit(
            cursor, "forgot-password-ip", client_ip,
            FORGOT_PASSWORD_IP_MAX, FORGOT_PASSWORD_WINDOW_SECONDS
        )
        connection.commit()
        if not allowed:
            return jsonify({"error": "Too many password reset requests. Please try again later."}), 429
        cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
        if cursor.fetchone():
            return jsonify({"error": "This email is already registered."}), 409
        cursor.execute("SELECT * FROM registration_otps WHERE email=%s", (email,))
        pending = cursor.fetchone()
        if not pending:
            return jsonify({"error": "No pending registration found. Please register again."}), 404
        now = datetime.now()
        if (now - pending["created_at"]).total_seconds() < OTP_RESEND_SECONDS:
            return jsonify({"error": "Please wait 60 seconds before requesting another code."}), 429
        cursor.execute("SELECT COUNT(*) AS total FROM registration_otp_send_log WHERE email=%s AND sent_at >= %s",
                       (email, now - timedelta(hours=1)))
        if cursor.fetchone()["total"] >= OTP_MAX_SENDS_PER_HOUR:
            return jsonify({"error": "Too many verification emails. Try again in an hour."}), 429
        otp = f"{secrets.randbelow(1000000):06d}"
        cursor.execute("UPDATE registration_otps SET otp_hash=%s, expires_at=%s, attempts=0, created_at=%s WHERE email=%s",
                       (registration_otp_hash(email, otp), now + timedelta(minutes=OTP_TTL_MINUTES), now, email))
        cursor.execute("INSERT INTO registration_otp_send_log (email, sent_at) VALUES (%s,%s)", (email, now))
        connection.commit()
        try:
            send_registration_otp(email, otp)
        except Exception:
            app.logger.exception("Resending registration verification email failed.")
            return jsonify({"error": "Unable to resend the verification email. Please try again later."}), 503
        return jsonify({"message": "A new verification code has been sent."}), 200
    except Exception:
        if connection:
            connection.rollback()
        app.logger.exception("Resending registration OTP failed.")
        return jsonify({"error": "Unable to resend the verification code."}), 500
    finally:
        close_database(connection, cursor)


# --------------------------------------------------
# USER LOGIN
# --------------------------------------------------

@app.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")

    if not email or not isinstance(password, str) or not password:
        return jsonify({
            "error": "Email and password are required."
        }), 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        client_ip = request.remote_addr or "unknown"
        allowed_account = consume_rate_limit(
            cursor, "login-account", f"{client_ip}:{email}",
            LOGIN_MAX_ATTEMPTS, LOGIN_WINDOW_SECONDS
        )
        allowed_ip = consume_rate_limit(
            cursor, "login-ip", client_ip,
            LOGIN_IP_MAX_ATTEMPTS, LOGIN_IP_WINDOW_SECONDS
        )
        connection.commit()
        if not allowed_account or not allowed_ip:
            return jsonify({"error": "Too many login attempts. Please try again later."}), 429

        cursor.execute(
            """
            SELECT id, name, email, password_hash, is_active, role
            FROM users
            WHERE email = %s
            """,
            (email,)
        )

        user = cursor.fetchone()

        if not user or not check_password_hash(
            user["password_hash"], password
        ):
            return jsonify({
                "error": "Invalid email or password."
            }), 401

        if not user.get("is_active", 1):
            return jsonify({"error": "This account is inactive. Contact support."}), 403

        cursor.execute(
            "INSERT INTO login_events(user_id, auth_method, ip_address, user_agent, success) VALUES(%s,'password',%s,%s,1)",
            (user["id"], request.remote_addr, request.headers.get("User-Agent", "")[:500])
        )
        connection.commit()

        session.clear()
        session.permanent = True
        session["user_id"] = user["id"]
        session["user_name"] = user["name"]

        return jsonify({
            "message": "Login successful.",
            "user": {
                "id": user["id"],
                "name": user["name"],
                "email": user["email"]
            }
        })

    except Exception:
        app.logger.exception("Login failed.")
        return jsonify({"error": "Unable to log in."}), 500

    finally:
        close_database(connection, cursor)


# --------------------------------------------------
# USER LOGOUT
# --------------------------------------------------

@app.route("/google-client-config", methods=["GET"])
def google_client_config():
    """Expose only the public Google OAuth client ID to the browser."""
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    if not client_id:
        return jsonify({"error": "Google Sign-In is not configured yet."}), 503
    return jsonify({"client_id": client_id})


@app.route("/google-login", methods=["POST"])
def google_login():
    """Verify a Google Identity Services ID token and create a Flask session."""
    data = request.get_json(silent=True) or {}
    credential = data.get("credential")
    if not isinstance(credential, str) or not credential:
        return jsonify({"error": "Google credential is missing."}), 400

    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    if not client_id:
        return jsonify({"error": "Google Sign-In is not configured."}), 503

    try:
        from google.oauth2 import id_token
        from google.auth.transport import requests as google_requests
        claims = id_token.verify_oauth2_token(
            credential, google_requests.Request(), client_id
        )
    except ImportError:
        app.logger.error("google-auth package is not installed.")
        return jsonify({"error": "Google Sign-In dependency is missing on the server."}), 503
    except ValueError:
        return jsonify({"error": "Google sign-in token is invalid or expired. Please try again."}), 401
    except Exception:
        app.logger.exception("Google token verification failed.")
        return jsonify({"error": "Unable to verify your Google account."}), 401

    google_sub = str(claims.get("sub", "")).strip()
    email = str(claims.get("email", "")).strip().lower()
    name = str(claims.get("name", "Google user")).strip()[:100] or "Google user"
    email_verified = claims.get("email_verified") is True
    if not google_sub or not email or not email_verified:
        return jsonify({"error": "Google must provide a verified email address."}), 403

    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """SELECT u.id, u.name, u.email, u.is_active, gi.google_sub
               FROM google_identities gi
               JOIN users u ON u.id = gi.user_id
               WHERE gi.google_sub = %s""",
            (google_sub,)
        )
        user = cursor.fetchone()

        if user:
            if not user.get("is_active", 1):
                return jsonify({"error": "This account is inactive. Contact support."}), 403
            user_id = user["id"]
            display_name = user["name"]
            user_email = user["email"]
        else:
            cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
            existing = cursor.fetchone()
            if existing:
                return jsonify({
                    "error": "An account already uses this email. Log in with your password first; Google account linking can be added from your profile."
                }), 409

            # A random unusable password hash satisfies the existing NOT NULL schema.
            unusable_password = generate_password_hash(secrets.token_urlsafe(48))
            cursor.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s)",
                (name, email, unusable_password)
            )
            user_id = cursor.lastrowid
            cursor.execute(
                "INSERT INTO google_identities (user_id, google_sub, email) VALUES (%s, %s, %s)",
                (user_id, google_sub, email)
            )
            display_name = name
            user_email = email

        cursor.execute(
            """INSERT INTO login_events
               (user_id, auth_method, ip_address, user_agent, success)
               VALUES (%s, 'google', %s, %s, 1)""",
            (user_id, request.remote_addr, request.headers.get("User-Agent", "")[:500])
        )
        connection.commit()

        session.clear()
        session.permanent = True
        session["user_id"] = user_id
        session["user_name"] = display_name
        return jsonify({
            "message": "Google sign-in successful.",
            "user": {"id": user_id, "name": display_name, "email": user_email}
        })

    except Exception:
        if connection:
            connection.rollback()
        app.logger.exception("Google login failed.")
        return jsonify({"error": "Unable to sign in with Google."}), 500
    finally:
        close_database(connection, cursor)


@app.route("/link-google-account", methods=["POST"])
def link_google_account():
    """Link a verified Google identity to the currently logged-in user."""

    user_id = get_logged_in_user()
    if not user_id:
        return jsonify({"error": "Please log in first."}), 401

    data = request.get_json(silent=True) or {}
    credential = data.get("credential")

    if not isinstance(credential, str) or not credential:
        return jsonify({"error": "Google credential is missing."}), 400

    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    if not client_id:
        return jsonify({"error": "Google Sign-In is not configured."}), 503

    try:
        from google.oauth2 import id_token
        from google.auth.transport import requests as google_requests

        claims = id_token.verify_oauth2_token(
            credential,
            google_requests.Request(),
            client_id
        )
    except ImportError:
        return jsonify({"error": "Google authentication dependency is missing."}), 503
    except ValueError:
        return jsonify({"error": "Invalid or expired Google token."}), 401
    except Exception:
        app.logger.exception("Google account-link verification failed.")
        return jsonify({"error": "Unable to verify Google account."}), 401

    google_sub = str(claims.get("sub", "")).strip()
    google_email = str(claims.get("email", "")).strip().lower()

    if not google_sub or not google_email or claims.get("email_verified") is not True:
        return jsonify({"error": "Google must provide a verified email."}), 403

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT id, email, is_active FROM users WHERE id = %s",
            (user_id,)
        )
        user = cursor.fetchone()

        if not user or not user.get("is_active", 1):
            return jsonify({"error": "Your account is unavailable."}), 403

        if user["email"].strip().lower() != google_email:
            return jsonify({
                "error": "Your Google email must match your registered account email."
            }), 403

        cursor.execute(
            "SELECT user_id FROM google_identities WHERE google_sub = %s",
            (google_sub,)
        )
        identity = cursor.fetchone()

        if identity:
            if identity["user_id"] == user_id:
                return jsonify({"message": "This Google account is already linked."})
            return jsonify({
                "error": "This Google account is already linked to another user."
            }), 409

        cursor.execute(
            "SELECT google_sub FROM google_identities WHERE user_id = %s",
            (user_id,)
        )
        existing_link = cursor.fetchone()

        if existing_link:
            return jsonify({
                "error": "A Google account is already linked to your account."
            }), 409

        cursor.execute(
            """INSERT INTO google_identities
               (user_id, google_sub, email)
               VALUES (%s, %s, %s)""",
            (user_id, google_sub, google_email)
        )

        connection.commit()

        return jsonify({"message": "Google account linked successfully."})

    except Exception:
        if connection:
            connection.rollback()
        app.logger.exception("Google account linking failed.")
        return jsonify({"error": "Unable to link Google account."}), 500

    finally:
        close_database(connection, cursor)
        
@app.route("/logout", methods=["POST"])
def logout():
    session.clear()

    return jsonify({
        "message": "Logged out successfully."
    })


# --------------------------------------------------
# CHECK LOGIN SESSION
# --------------------------------------------------

@app.route("/check-session", methods=["GET"])
def check_session():
    if not get_logged_in_user():
        return jsonify({"logged_in": False}), 401

    return jsonify({
        "logged_in": True,
        "user_id": session["user_id"],
        "name": session.get("user_name", "User")
    })


# --------------------------------------------------
# DATABASE CONNECTION TEST
# --------------------------------------------------

@app.route("/test-db", methods=["GET"])
def test_db():
    if os.getenv("APP_ENV", "development").lower() == "production":
        return jsonify({"error": "Not found."}), 404
    connection = None

    try:
        connection = get_db_connection()

        return jsonify({
            "message": "Database connected successfully."
        })

    except Exception:
        app.logger.exception("Database connection failed.")
        return jsonify({
            "error": "Database connection failed."
        }), 500

    finally:
        close_database(connection)


# --------------------------------------------------
# ADD EXPENSE
# --------------------------------------------------

@app.route("/add-expense", methods=["POST"])
def add_expense():
    if not get_logged_in_user():
        return jsonify({"error": "Please log in first."}), 401

    data = request.get_json(silent=True)
    expense, error = validate_expense(data)

    if error:
        return jsonify({"error": error}), 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO expenses
            (
                user_id,
                title,
                amount,
                category,
                expense_date,
                description,
                payment_method,
                tags
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                get_logged_in_user(),
                expense["title"],
                expense["amount"],
                expense["category"],
                expense["expense_date"],
                expense["description"],
                expense["payment_method"],
                expense["tags"]
            )
        )

        connection.commit()

        return jsonify({
            "message": "Expense added successfully.",
            "id": cursor.lastrowid
        }), 201

    except Exception:
        if connection:
            connection.rollback()

        app.logger.exception("Adding expense failed.")
        return jsonify({"error": "Unable to add expense."}), 500

    finally:
        close_database(connection, cursor)


# --------------------------------------------------
# GET EXPENSES WITH SEARCH, FILTER AND SORT
# --------------------------------------------------

@app.route("/expenses", methods=["GET"])
def get_expenses():
    if not get_logged_in_user():
        return jsonify({"error": "Please log in first."}), 401

    conditions, values, error = expense_filters()

    if error:
        return jsonify({"error": error}), 400

    query = """
        SELECT
            id,
            title,
            amount,
            category,
            expense_date,
            description,
            payment_method,
            tags,
            created_at
        FROM expenses
        WHERE
    """

    query += " AND ".join(conditions)
    query += " ORDER BY " + expense_order()

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(query, tuple(values))
        expenses = cursor.fetchall()

        for item in expenses:
            item["amount"] = float(item["amount"])
            item["expense_date"] = item["expense_date"].isoformat()

            if item["created_at"]:
                item["created_at"] = item["created_at"].isoformat()

        return jsonify(expenses)

    except Exception:
        app.logger.exception("Retrieving expenses failed.")
        return jsonify({"error": "Unable to retrieve expenses."}), 500

    finally:
        close_database(connection, cursor)


# --------------------------------------------------
# UPDATE EXPENSE
# --------------------------------------------------

@app.route("/update-expense/<int:expense_id>", methods=["PUT"])
def update_expense(expense_id):
    if not get_logged_in_user():
        return jsonify({"error": "Please log in first."}), 401

    data = request.get_json(silent=True)
    expense, error = validate_expense(data)

    if error:
        return jsonify({"error": error}), 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE expenses
            SET
                title = %s,
                amount = %s,
                category = %s,
                expense_date = %s,
                description = %s,
                payment_method = %s,
                tags = %s
            WHERE id = %s AND user_id = %s
            """,
            (
                expense["title"],
                expense["amount"],
                expense["category"],
                expense["expense_date"],
                expense["description"],
                expense["payment_method"],
                expense["tags"],
                expense_id,
                get_logged_in_user()
            )
        )

        if cursor.rowcount == 0:
            cursor.execute(
                """
                SELECT id FROM expenses
                WHERE id = %s AND user_id = %s
                """,
                (expense_id, get_logged_in_user())
            )

            if cursor.fetchone() is None:
                return jsonify({"error": "Expense not found."}), 404

        connection.commit()

        return jsonify({"message": "Expense updated successfully."})

    except Exception:
        if connection:
            connection.rollback()

        app.logger.exception("Updating expense failed.")
        return jsonify({"error": "Unable to update expense."}), 500

    finally:
        close_database(connection, cursor)


# --------------------------------------------------
# DELETE EXPENSE
# --------------------------------------------------

@app.route("/delete-expense/<int:expense_id>", methods=["DELETE"])
def delete_expense(expense_id):
    if not get_logged_in_user():
        return jsonify({"error": "Please log in first."}), 401

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM expenses
            WHERE id = %s AND user_id = %s
            """,
            (expense_id, get_logged_in_user())
        )

        if cursor.rowcount == 0:
            return jsonify({"error": "Expense not found."}), 404

        connection.commit()

        return jsonify({"message": "Expense deleted successfully."})

    except Exception:
        if connection:
            connection.rollback()

        app.logger.exception("Deleting expense failed.")
        return jsonify({"error": "Unable to delete expense."}), 500

    finally:
        close_database(connection, cursor)


# --------------------------------------------------
# ADD OR UPDATE MONTHLY CATEGORY BUDGET
# --------------------------------------------------

@app.route("/budgets", methods=["POST"])
def add_budget():
    if not get_logged_in_user():
        return jsonify({"error": "Please log in first."}), 401

    data = request.get_json(silent=True) or {}

    category = str(data.get("category", "")).strip()
    amount = validate_amount(data.get("budget_amount"))

    month, year = validate_month_year(
        data.get("budget_month", date.today().month),
        data.get("budget_year", date.today().year)
    )

    if category not in ALLOWED_CATEGORIES:
        return jsonify({"error": "Invalid budget category."}), 400

    if amount is None or month is None or year is None:
        return jsonify({
            "error": "Enter a valid budget amount, month and year."
        }), 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO budgets
            (
                user_id,
                category,
                budget_amount,
                budget_month,
                budget_year
            )
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                budget_amount = VALUES(budget_amount)
            """,
            (
                get_logged_in_user(),
                category,
                amount,
                month,
                year
            )
        )

        connection.commit()

        return jsonify({"message": "Budget saved successfully."}), 201

    except Exception:
        if connection:
            connection.rollback()

        app.logger.exception("Saving budget failed.")
        return jsonify({"error": "Unable to save budget."}), 500

    finally:
        close_database(connection, cursor)


# --------------------------------------------------
# GET BUDGETS WITH SPENDING PROGRESS AND ALERTS
# --------------------------------------------------

@app.route("/budgets", methods=["GET"])
def get_budgets():
    if not get_logged_in_user():
        return jsonify({"error": "Please log in first."}), 401

    month, year = validate_month_year(
        request.args.get("month", date.today().month),
        request.args.get("year", date.today().year)
    )

    if month is None or year is None:
        return jsonify({"error": "Invalid month or year."}), 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                b.id,
                b.category,
                b.budget_amount,
                b.budget_month,
                b.budget_year,
                COALESCE(SUM(e.amount), 0) AS spent
            FROM budgets b
            LEFT JOIN expenses e
                ON e.user_id = b.user_id
                AND e.category = b.category
                AND MONTH(e.expense_date) = b.budget_month
                AND YEAR(e.expense_date) = b.budget_year
            WHERE
                b.user_id = %s
                AND b.budget_month = %s
                AND b.budget_year = %s
            GROUP BY
                b.id,
                b.category,
                b.budget_amount,
                b.budget_month,
                b.budget_year
            ORDER BY b.category
            """,
            (get_logged_in_user(), month, year)
        )

        budgets = cursor.fetchall()

        for budget in budgets:
            budget_amount = Decimal(str(budget["budget_amount"]))
            spent = Decimal(str(budget["spent"]))

            remaining = budget_amount - spent
            percentage = (
                float((spent / budget_amount) * 100)
                if budget_amount > 0 else 0
            )

            if percentage >= 100:
                alert = "exceeded"
            elif percentage >= 80:
                alert = "warning"
            else:
                alert = "normal"

            budget["budget_amount"] = float(budget_amount)
            budget["spent"] = float(spent)
            budget["remaining"] = float(remaining)
            budget["percentage"] = round(percentage, 2)
            budget["alert"] = alert

        return jsonify(budgets)

    except Exception:
        app.logger.exception("Retrieving budgets failed.")
        return jsonify({"error": "Unable to retrieve budgets."}), 500

    finally:
        close_database(connection, cursor)


# --------------------------------------------------
# MONTHLY REPORT
# --------------------------------------------------

@app.route("/reports/monthly", methods=["GET"])
def monthly_report():
    if not get_logged_in_user():
        return jsonify({"error": "Please log in first."}), 401

    month, year = validate_month_year(
        request.args.get("month", date.today().month),
        request.args.get("year", date.today().year)
    )

    if month is None or year is None:
        return jsonify({"error": "Invalid month or year."}), 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                COUNT(*) AS transaction_count,
                COALESCE(SUM(amount), 0) AS total_expenses,
                COALESCE(AVG(amount), 0) AS average_expense
            FROM expenses
            WHERE user_id = %s
                AND MONTH(expense_date) = %s
                AND YEAR(expense_date) = %s
            """,
            (get_logged_in_user(), month, year)
        )

        summary = cursor.fetchone()

        cursor.execute(
            """
            SELECT
                category,
                COUNT(*) AS transaction_count,
                COALESCE(SUM(amount), 0) AS total
            FROM expenses
            WHERE user_id = %s
                AND MONTH(expense_date) = %s
                AND YEAR(expense_date) = %s
            GROUP BY category
            ORDER BY total DESC
            """,
            (get_logged_in_user(), month, year)
        )

        categories = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                id,
                title,
                amount,
                category,
                expense_date,
                description
            FROM expenses
            WHERE user_id = %s
                AND MONTH(expense_date) = %s
                AND YEAR(expense_date) = %s
            ORDER BY expense_date DESC, id DESC
            """,
            (get_logged_in_user(), month, year)
        )

        transactions = cursor.fetchall()

        summary["total_expenses"] = float(summary["total_expenses"])
        summary["average_expense"] = float(summary["average_expense"])

        for item in categories:
            item["total"] = float(item["total"])

        for item in transactions:
            item["amount"] = float(item["amount"])
            item["expense_date"] = item["expense_date"].isoformat()

        return jsonify({
            "month": month,
            "year": year,
            "summary": summary,
            "category_breakdown": categories,
            "transactions": transactions
        })

    except Exception:
        app.logger.exception("Monthly report failed.")
        return jsonify({"error": "Unable to generate monthly report."}), 500

    finally:
        close_database(connection, cursor)


# --------------------------------------------------
# CSV EXPORT
# --------------------------------------------------

@app.route("/export/csv", methods=["GET"])
def export_csv():
    if not get_logged_in_user():
        return jsonify({"error": "Please log in first."}), 401

    conditions, values, error = expense_filters()

    if error:
        return jsonify({"error": error}), 400

    query = """
        SELECT title, amount, category, expense_date, description
        FROM expenses
        WHERE
    """

    query += " AND ".join(conditions)
    query += " ORDER BY " + expense_order()

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(query, tuple(values))
        rows = cursor.fetchall()

        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "Title",
            "Amount",
            "Category",
            "Date",
            "Description"
        ])

        for row in rows:
            safe_row = list(row)

            # Reduce spreadsheet formula injection risk.
            for index, value in enumerate(safe_row):
                if isinstance(value, str) and value.startswith(
                    ("=", "+", "-", "@", "\t", "\r")
                ):
                    safe_row[index] = "'" + value

            writer.writerow(safe_row)

        response = make_response("\ufeff" + output.getvalue())
        response.headers["Content-Type"] = "text/csv; charset=utf-8"
        response.headers["Content-Disposition"] = (
            "attachment; filename=expense_report.csv"
        )

        return response

    except Exception:
        app.logger.exception("CSV export failed.")
        return jsonify({"error": "Unable to export expenses."}), 500

    finally:
        close_database(connection, cursor)


# --------------------------------------------------
# PHASE 1-5: PROFILE, DASHBOARD, PAGINATION AND BUDGET MANAGEMENT
# --------------------------------------------------

@app.route("/profile", methods=["GET", "PUT"])
def profile():
    if not get_logged_in_user():
        return jsonify({"error": "Please log in first."}), 401
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        if request.method == "GET":
            cursor.execute("SELECT id,name,email,currency,date_format,created_at FROM users WHERE id=%s", (get_logged_in_user(),))
            user = cursor.fetchone()
            if not user:
                session.clear()
                return jsonify({"error": "Account not found."}), 401
            if user.get("created_at"):
                user["created_at"] = user["created_at"].isoformat()
            return jsonify(user)
        data = request.get_json(silent=True) or {}
        name = str(data.get("name", "")).strip()
        currency = str(data.get("currency", "INR")).upper().strip()
        date_format = str(data.get("date_format", "DD-MM-YYYY")).strip()
        if not name or len(name) > 100:
            return jsonify({"error": "Enter a name up to 100 characters."}), 400
        if not re.fullmatch(r"[A-Z]{3}", currency):
            return jsonify({"error": "Currency must be a 3-letter code."}), 400
        if date_format not in {"DD-MM-YYYY", "MM-DD-YYYY", "YYYY-MM-DD"}:
            return jsonify({"error": "Invalid date format."}), 400
        cursor.execute("UPDATE users SET name=%s,currency=%s,date_format=%s WHERE id=%s", (name,currency,date_format,get_logged_in_user()))
        connection.commit()
        session["user_name"] = name
        return jsonify({"message": "Profile updated successfully."})
    except Exception:
        if connection: connection.rollback()
        app.logger.exception("Profile operation failed")
        return jsonify({"error": "Unable to update profile."}), 500
    finally:
        close_database(connection, cursor)


@app.route("/change-password", methods=["POST"])
def change_password():
    if not get_logged_in_user():
        return jsonify({"error": "Please log in first."}), 401
    data = request.get_json(silent=True) or {}
    current = data.get("current_password", "")
    new = data.get("new_password", "")
    if not isinstance(current, str) or not isinstance(new, str) or len(new) < 8:
        return jsonify({"error": "New password must contain at least 8 characters."}), 400
    connection = cursor = None
    try:
        connection = get_db_connection(); cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT password_hash FROM users WHERE id=%s", (get_logged_in_user(),))
        user = cursor.fetchone()
        if not user or not check_password_hash(user["password_hash"], current):
            return jsonify({"error": "Current password is incorrect."}), 400
        cursor.execute("UPDATE users SET password_hash=%s WHERE id=%s", (generate_password_hash(new),get_logged_in_user()))
        connection.commit(); session.clear()
        return jsonify({"message": "Password changed. Please log in again."})
    except Exception:
        if connection: connection.rollback()
        app.logger.exception("Password change failed")
        return jsonify({"error": "Unable to change password."}), 500
    finally:
        close_database(connection, cursor)


@app.route("/dashboard/summary", methods=["GET"])
def dashboard_summary():
    if not get_logged_in_user():
        return jsonify({"error": "Please log in first."}), 401
    connection = cursor = None
    try:
        connection = get_db_connection(); cursor = connection.cursor(dictionary=True)
        cursor.execute("""SELECT
            COALESCE(SUM(CASE WHEN expense_date=CURDATE() THEN amount ELSE 0 END),0) today_total,
            COALESCE(SUM(CASE WHEN YEARWEEK(expense_date,1)=YEARWEEK(CURDATE(),1) THEN amount ELSE 0 END),0) week_total,
            COALESCE(SUM(CASE WHEN MONTH(expense_date)=MONTH(CURDATE()) AND YEAR(expense_date)=YEAR(CURDATE()) THEN amount ELSE 0 END),0) month_total,
            COALESCE(SUM(CASE WHEN YEAR(expense_date)=YEAR(CURDATE()) THEN amount ELSE 0 END),0) year_total,
            COUNT(*) transaction_count
            FROM expenses WHERE user_id=%s""", (get_logged_in_user(),))
        summary = cursor.fetchone()
        cursor.execute("""SELECT category, SUM(amount) total FROM expenses
            WHERE user_id=%s AND MONTH(expense_date)=MONTH(CURDATE()) AND YEAR(expense_date)=YEAR(CURDATE())
            GROUP BY category ORDER BY total DESC LIMIT 1""", (get_logged_in_user(),))
        highest = cursor.fetchone()
        cursor.execute("SELECT id,title,amount,category,expense_date FROM expenses WHERE user_id=%s ORDER BY expense_date DESC,id DESC LIMIT 5", (get_logged_in_user(),))
        recent = cursor.fetchall()
        for key in ("today_total","week_total","month_total","year_total"):
            summary[key] = float(summary[key])
        if highest: highest["total"] = float(highest["total"])
        for row in recent:
            row["amount"] = float(row["amount"]); row["expense_date"] = row["expense_date"].isoformat()
        return jsonify({"summary": summary, "highest_category": highest, "recent": recent})
    except Exception:
        app.logger.exception("Dashboard summary failed")
        return jsonify({"error": "Unable to load dashboard summary."}), 500
    finally:
        close_database(connection, cursor)


@app.route("/expenses/page", methods=["GET"])
def get_expenses_page():
    if not get_logged_in_user():
        return jsonify({"error": "Please log in first."}), 401
    try:
        page = max(1, int(request.args.get("page", 1)))
        per_page = min(100, max(1, int(request.args.get("per_page", 10))))
    except ValueError:
        return jsonify({"error": "Invalid pagination values."}), 400
    conditions, values, error = expense_filters()
    if error: return jsonify({"error": error}), 400
    where = " AND ".join(conditions)
    connection = cursor = None
    try:
        connection = get_db_connection(); cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT COUNT(*) total FROM expenses WHERE " + where, tuple(values))
        total = cursor.fetchone()["total"]
        cursor.execute("SELECT id,title,amount,category,expense_date,description,payment_method,tags,created_at FROM expenses WHERE " + where + " ORDER BY " + expense_order() + " LIMIT %s OFFSET %s", tuple(values + [per_page,(page-1)*per_page]))
        rows = cursor.fetchall()
        for row in rows:
            row["amount"] = float(row["amount"]); row["expense_date"] = row["expense_date"].isoformat()
            if row.get("created_at"): row["created_at"] = row["created_at"].isoformat()
        return jsonify({"items": rows, "page": page, "per_page": per_page, "total": total, "pages": (total+per_page-1)//per_page})
    except Exception:
        app.logger.exception("Paginated expenses failed")
        return jsonify({"error": "Unable to retrieve expenses."}), 500
    finally:
        close_database(connection, cursor)


@app.route("/budgets/<int:budget_id>", methods=["DELETE"])
def delete_budget(budget_id):
    if not get_logged_in_user(): return jsonify({"error": "Please log in first."}), 401
    connection = cursor = None
    try:
        connection = get_db_connection(); cursor = connection.cursor()
        cursor.execute("DELETE FROM budgets WHERE id=%s AND user_id=%s", (budget_id,get_logged_in_user()))
        if cursor.rowcount == 0: return jsonify({"error": "Budget not found."}), 404
        connection.commit(); return jsonify({"message": "Budget deleted successfully."})
    except Exception:
        if connection: connection.rollback()
        app.logger.exception("Budget deletion failed")
        return jsonify({"error": "Unable to delete budget."}), 500
    finally:
        close_database(connection, cursor)


# --------------------------------------------------
# RECURRING EXPENSE MANAGEMENT
# --------------------------------------------------

@app.route("/recurring-expenses", methods=["GET", "POST"])
def recurring_expenses():
    user_id = get_logged_in_user()
    if not user_id:
        return jsonify({"error": "Please log in first."}), 401

    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        if request.method == "GET":
            cursor.execute("""SELECT id,title,amount,category,description,payment_method,
                frequency,next_date,active,created_at FROM recurring_expenses
                WHERE user_id=%s ORDER BY next_date,id""", (user_id,))
            rows = cursor.fetchall()
            for row in rows:
                row["amount"] = float(row["amount"])
                row["next_date"] = row["next_date"].isoformat()
                if row.get("created_at"):
                    row["created_at"] = row["created_at"].isoformat()
            return jsonify(rows)

        data = request.get_json(silent=True) or {}
        title = str(data.get("title", "")).strip()
        category = str(data.get("category", "")).strip()
        frequency = str(data.get("frequency", "monthly")).strip().lower()
        payment = str(data.get("payment_method", "Cash")).strip()
        amount = validate_amount(data.get("amount"))
        try:
            next_date = date.fromisoformat(str(data.get("next_date", "")))
        except (TypeError, ValueError):
            next_date = None
        description = str(data.get("description", "")).strip()
        if not title or len(title) > 100 or category not in ALLOWED_CATEGORIES:
            return jsonify({"error": "Enter a valid title and category."}), 400
        if amount is None or next_date is None:
            return jsonify({"error": "Enter a valid positive amount and next date."}), 400
        if frequency not in {"weekly", "monthly", "yearly"}:
            return jsonify({"error": "Select a valid frequency."}), 400
        if payment not in ALLOWED_PAYMENT_METHODS:
            return jsonify({"error": "Select a valid payment method."}), 400
        cursor.execute("""INSERT INTO recurring_expenses
            (user_id,title,amount,category,description,payment_method,frequency,next_date)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
            (user_id,title,amount,category,description,payment,frequency,next_date))
        connection.commit()
        return jsonify({"message": "Recurring expense saved.", "id": cursor.lastrowid}), 201
    except Exception:
        if connection:
            connection.rollback()
        app.logger.exception("Recurring expense operation failed")
        return jsonify({"error": "Unable to process recurring expense."}), 500
    finally:
        close_database(connection, cursor)


@app.route("/recurring-expenses/<int:recurring_id>", methods=["DELETE", "PATCH"])
def manage_recurring_expense(recurring_id):
    user_id = get_logged_in_user()
    if not user_id:
        return jsonify({"error": "Please log in first."}), 401
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        if request.method == "DELETE":
            cursor.execute("DELETE FROM recurring_expenses WHERE id=%s AND user_id=%s", (recurring_id,user_id))
        else:
            data = request.get_json(silent=True) or {}
            active = data.get("active")
            if not isinstance(active, bool):
                return jsonify({"error": "Active must be true or false."}), 400
            cursor.execute("UPDATE recurring_expenses SET active=%s WHERE id=%s AND user_id=%s", (int(active),recurring_id,user_id))
        if cursor.rowcount == 0:
            return jsonify({"error": "Recurring expense not found."}), 404
        connection.commit()
        return jsonify({"message": "Recurring expense updated." if request.method == "PATCH" else "Recurring expense deleted."})
    except Exception:
        if connection:
            connection.rollback()
        app.logger.exception("Recurring expense update failed")
        return jsonify({"error": "Unable to update recurring expense."}), 500
    finally:
        close_database(connection, cursor)


@app.route("/budgets/<int:budget_id>", methods=["PUT"])
def manage_budget(budget_id):
    user_id = get_logged_in_user()
    if not user_id:
        return jsonify({"error": "Please log in first."}), 401
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        data = request.get_json(silent=True) or {}
        amount = validate_amount(data.get("budget_amount"))
        if amount is None:
            return jsonify({"error": "Enter a valid positive budget."}), 400
        cursor.execute("UPDATE budgets SET budget_amount=%s WHERE id=%s AND user_id=%s", (amount,budget_id,user_id))
        if cursor.rowcount == 0:
            return jsonify({"error": "Budget not found."}), 404
        connection.commit()
        return jsonify({"message": "Budget updated."})
    except Exception:
        if connection:
            connection.rollback()
        app.logger.exception("Budget management failed")
        return jsonify({"error": "Unable to manage budget."}), 500
    finally:
        close_database(connection, cursor)



@app.route("/forgot-password", methods=["POST"])
def forgot_password():
    """Issue a short-lived reset token; response never reveals whether email exists."""
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return jsonify({"error": "Enter a valid email address."}), 400
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()
        if user:
            token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(token.encode()).hexdigest()
            cursor.execute("UPDATE password_reset_tokens SET used_at=NOW() WHERE user_id=%s AND used_at IS NULL", (user["id"],))
            cursor.execute("INSERT INTO password_reset_tokens (user_id,token_hash,expires_at) VALUES (%s,%s,DATE_ADD(NOW(), INTERVAL 30 MINUTE))", (user["id"], token_hash))
            connection.commit()
            
            api_key = os.getenv("RESEND_API_KEY")
            sender = os.getenv("RESEND_FROM_EMAIL", "onboarding@resend.dev")

            if not api_key:
                raise RuntimeError("RESEND_API_KEY is missing.")

            msg = EmailMessage()
            msg["Subject"] = "ExpenseFlow password reset"
            msg["From"] = sender
            msg["To"] = email

            reset_url = (
                os.getenv("APP_BASE_URL", request.host_url.rstrip("/"))
                + "/?reset_token=" + token
            )

            msg.set_content(
                "Use this one-time link within 30 minutes to reset your ExpenseFlow password:\n"
                + reset_url
                + "\nIf you did not request this, ignore this email."
            )

            payload = {
                "from": sender,
                "to": [email],
                "subject": str(msg["Subject"]),
                "text": msg.get_content()
            }

            resend_request = urllib.request.Request(
                "https://api.resend.com/emails",
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
                },
                method="POST"
            )

            with urllib.request.urlopen(resend_request, timeout=20) as response:
                response.read()

        return jsonify({"message": "If an account exists for that email, password reset instructions will be sent."})
    except Exception:
        if connection: connection.rollback()
        app.logger.exception("Password reset request failed")
        return jsonify({"error": "Unable to process password reset request."}), 500
    finally:
        close_database(connection, cursor)


@app.route("/reset-password", methods=["POST"])
def reset_password():
    data = request.get_json(silent=True) or {}
    token = data.get("token", "")
    password = data.get("password", "")
    if not isinstance(token, str) or len(token) < 20 or not isinstance(password, str) or len(password) < 8:
        return jsonify({"error": "A valid reset token and a password of at least 8 characters are required."}), 400
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT id,user_id FROM password_reset_tokens WHERE token_hash=%s AND used_at IS NULL AND expires_at>NOW()", (token_hash,))
        row = cursor.fetchone()
        if not row:
            return jsonify({"error": "This reset link is invalid or has expired."}), 400
        cursor.execute("UPDATE users SET password_hash=%s WHERE id=%s", (generate_password_hash(password), row["user_id"]))
        cursor.execute("UPDATE password_reset_tokens SET used_at=NOW() WHERE user_id=%s AND used_at IS NULL", (row["user_id"],))
        connection.commit()
        return jsonify({"message": "Password reset successfully. Please log in."})
    except Exception:
        if connection: connection.rollback()
        app.logger.exception("Password reset failed")
        return jsonify({"error": "Unable to reset password."}), 500
    finally:
        close_database(connection, cursor)


@app.route("/delete-account", methods=["DELETE"])
def delete_account():
    user_id = get_logged_in_user()
    if not user_id:
        return jsonify({"error": "Please log in first."}), 401
    data = request.get_json(silent=True) or {}
    password = data.get("password", "")
    connection = cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT password_hash FROM users WHERE id=%s", (user_id,))
        user = cursor.fetchone()
        if not user or not isinstance(password, str) or not check_password_hash(user["password_hash"], password):
            return jsonify({"error": "Password confirmation failed."}), 400
        cursor.execute("DELETE FROM users WHERE id=%s", (user_id,))
        connection.commit()
        session.clear()
        return jsonify({"message": "Account deleted."})
    except Exception:
        if connection: connection.rollback()
        app.logger.exception("Account deletion failed")
        return jsonify({"error": "Unable to delete account. Check database foreign-key rules."}), 500
    finally:
        close_database(connection, cursor)


@app.route("/recurring-expenses/process-due", methods=["POST"])
def process_due_recurring_expenses():
    """Create due expense rows once and advance each schedule; safe to call repeatedly."""
    user_id = get_logged_in_user()
    if not user_id:
        return jsonify({"error": "Please log in first."}), 401
    connection = cursor = None
    created = 0
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM recurring_expenses WHERE user_id=%s AND active=1 AND next_date<=CURDATE() FOR UPDATE", (user_id,))
        due = cursor.fetchall()
        for item in due:
            cursor.execute("INSERT INTO expenses (title,amount,category,expense_date,description,user_id,payment_method,is_recurring) VALUES (%s,%s,%s,%s,%s,%s,%s,1)", (item["title"], item["amount"], item["category"], item["next_date"], item.get("description"), user_id, item.get("payment_method", "Cash")))
            if item["frequency"] == "weekly":
                next_date = item["next_date"] + timedelta(days=7)
            elif item["frequency"] == "yearly":
                try: next_date = item["next_date"].replace(year=item["next_date"].year + 1)
                except ValueError: next_date = item["next_date"].replace(year=item["next_date"].year + 1, day=28)
            else:
                month = item["next_date"].month % 12 + 1
                year = item["next_date"].year + (1 if item["next_date"].month == 12 else 0)
                import calendar
                next_date = item["next_date"].replace(year=year, month=month, day=min(item["next_date"].day, calendar.monthrange(year, month)[1]))
            cursor.execute("UPDATE recurring_expenses SET next_date=%s WHERE id=%s AND user_id=%s", (next_date, item["id"], user_id))
            created += 1
        connection.commit()
        return jsonify({"message": f"Processed {created} due recurring expense(s).", "created": created})
    except Exception:
        if connection: connection.rollback()
        app.logger.exception("Processing recurring expenses failed")
        return jsonify({"error": "Unable to process recurring expenses."}), 500
    finally:
        close_database(connection, cursor)



# --------------------------------------------------
# INCOME MANAGEMENT (additive feature)
# --------------------------------------------------

@app.route("/income", methods=["GET", "POST"])
def manage_income():
    user_id = get_logged_in_user()
    if not user_id:
        return jsonify({"error": "Please log in to continue."}), 401

    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        if request.method == "POST":
            data = request.get_json(silent=True) or {}
            title = str(data.get("title", "")).strip()[:120]
            category = str(data.get("category", "Other")).strip()[:60]
            source = str(data.get("source", "")).strip()[:120]
            income_date = str(data.get("income_date", "")).strip()
            amount = validate_amount(data.get("amount"))
            if not title or not amount or not income_date:
                return jsonify({"error": "Enter a valid title, amount and date."}), 400
            try:
                date.fromisoformat(income_date)
            except ValueError:
                return jsonify({"error": "Enter a valid income date."}), 400
            cursor.execute(
                "INSERT INTO income (user_id, title, amount, category, source, income_date) VALUES (%s,%s,%s,%s,%s,%s)",
                (user_id, title, amount, category or "Other", source, income_date)
            )
            connection.commit()
            return jsonify({"message": "Income added successfully.", "id": cursor.lastrowid}), 201

        cursor.execute(
            "SELECT id, title, amount, category, source, income_date, created_at FROM income WHERE user_id=%s ORDER BY income_date DESC, id DESC",
            (user_id,)
        )
        rows = cursor.fetchall()
        return jsonify({"income": [{**row, "amount": float(row["amount"]), "income_date": row["income_date"].isoformat()} for row in rows]})
    except Exception:
        if connection:
            connection.rollback()
        app.logger.exception("Income request failed")
        return jsonify({"error": "Unable to process income request."}), 500
    finally:
        close_database(connection, cursor)


@app.route("/income/monthly-summary", methods=["GET"])
def monthly_income_summary():
    user_id = get_logged_in_user()
    if not user_id:
        return jsonify({"error": "Please log in to continue."}), 401

    month_value = str(request.args.get("month", "")).strip()
    try:
        selected_month = date.fromisoformat(month_value + "-01")
        if selected_month.strftime("%Y-%m") != month_value:
            raise ValueError("Invalid month")
        start_date = selected_month
        if selected_month.month == 12:
            end_date = date(selected_month.year + 1, 1, 1)
        else:
            end_date = date(selected_month.year, selected_month.month + 1, 1)
    except ValueError:
        return jsonify({"error": "Select a valid month in YYYY-MM format."}), 400

    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total FROM income "
            "WHERE user_id=%s AND income_date >= %s AND income_date < %s",
            (user_id, start_date, end_date)
        )
        total_income = float(cursor.fetchone()["total"] or 0)
        cursor.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses "
            "WHERE user_id=%s AND expense_date >= %s AND expense_date < %s",
            (user_id, start_date, end_date)
        )
        total_expenditure = float(cursor.fetchone()["total"] or 0)
        return jsonify({
            "month": month_value,
            "total_income": total_income,
            "total_expenditure": total_expenditure,
            "net_balance": total_income - total_expenditure
        })
    except Exception:
        app.logger.exception("Monthly income summary failed")
        return jsonify({"error": "Unable to load the monthly summary."}), 500
    finally:
        close_database(connection, cursor)


@app.route("/income/<int:income_id>", methods=["PUT", "DELETE"])
def update_or_delete_income(income_id):
    user_id = get_logged_in_user()
    if not user_id:
        return jsonify({"error": "Please log in to continue."}), 401
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT id FROM income WHERE id=%s AND user_id=%s", (income_id, user_id))
        if not cursor.fetchone():
            return jsonify({"error": "Income record not found."}), 404
        if request.method == "DELETE":
            cursor.execute("DELETE FROM income WHERE id=%s AND user_id=%s", (income_id, user_id))
            connection.commit()
            return jsonify({"message": "Income deleted successfully."})
        data = request.get_json(silent=True) or {}
        title = str(data.get("title", "")).strip()[:120]
        category = str(data.get("category", "Other")).strip()[:60]
        source = str(data.get("source", "")).strip()[:120]
        income_date = str(data.get("income_date", "")).strip()
        amount = validate_amount(data.get("amount"))
        if not title or not amount:
            return jsonify({"error": "Enter a valid title and amount."}), 400
        try:
            date.fromisoformat(income_date)
        except ValueError:
            return jsonify({"error": "Enter a valid income date."}), 400
        cursor.execute("UPDATE income SET title=%s, amount=%s, category=%s, source=%s, income_date=%s WHERE id=%s AND user_id=%s",
                       (title, amount, category or "Other", source, income_date, income_id, user_id))
        connection.commit()
        return jsonify({"message": "Income updated successfully."})
    except Exception:
        if connection:
            connection.rollback()
        app.logger.exception("Income update failed")
        return jsonify({"error": "Unable to update income."}), 500
    finally:
        close_database(connection, cursor)

# --------------------------------------------------
# APPLICATION START
# --------------------------------------------------

# Full feature pack (savings, subscriptions, debts, accounts, calendar, notifications, admin).
from features.api import features as feature_blueprint
app.register_blueprint(feature_blueprint)

@app.route("/features")
def feature_portal():
    return send_from_directory(FRONTEND_DIR, "features.html")

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "False").lower() == "true")
