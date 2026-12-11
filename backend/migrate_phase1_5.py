"""Safe additive migration for ExpenseFlow phases 1-5.
Run from the project root: python backend/migrate_phase1_5.py
This script never drops tables or existing columns/data.
"""
from database import get_db_connection


def column_exists(cursor, table, column):
    cursor.execute("""SELECT COUNT(*) AS n FROM INFORMATION_SCHEMA.COLUMNS
                     WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME=%s AND COLUMN_NAME=%s""",
                   (table, column))
    return cursor.fetchone()["n"] > 0


def add_column(cursor, table, column, definition):
    if not column_exists(cursor, table, column):
        cursor.execute(f"ALTER TABLE `{table}` ADD COLUMN `{column}` {definition}")
        print(f"Added {table}.{column}")
    else:
        print(f"Kept existing {table}.{column}")


def main():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    try:
        add_column(cursor, "users", "currency", "VARCHAR(3) NOT NULL DEFAULT 'INR'")
        add_column(cursor, "users", "date_format", "VARCHAR(20) NOT NULL DEFAULT 'DD-MM-YYYY'")
        add_column(cursor, "expenses", "payment_method", "VARCHAR(30) NOT NULL DEFAULT 'Cash'")
        add_column(cursor, "expenses", "tags", "VARCHAR(500) NULL")
        add_column(cursor, "expenses", "receipt_path", "VARCHAR(255) NULL")
        add_column(cursor, "expenses", "is_recurring", "TINYINT(1) NOT NULL DEFAULT 0")
        cursor.execute("""CREATE TABLE IF NOT EXISTS password_reset_tokens (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            token_hash CHAR(64) NOT NULL UNIQUE,
            expires_at DATETIME NOT NULL,
            used_at DATETIME NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_reset_user (user_id),
            CONSTRAINT fk_reset_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS registration_otps (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            email VARCHAR(150) NOT NULL UNIQUE,
            name VARCHAR(100) NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            otp_hash CHAR(64) NOT NULL,
            expires_at DATETIME NOT NULL,
            attempts TINYINT UNSIGNED NOT NULL DEFAULT 0,
            created_at DATETIME NOT NULL,
            INDEX idx_registration_otp_expiry (expires_at)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS registration_otp_send_log (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            email VARCHAR(150) NOT NULL,
            sent_at DATETIME NOT NULL,
            INDEX idx_registration_send_email_time (email, sent_at)
        ) ENGINE=InnoDB""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS recurring_expenses (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            title VARCHAR(100) NOT NULL,
            amount DECIMAL(12,2) NOT NULL,
            category VARCHAR(40) NOT NULL,
            description TEXT NULL,
            payment_method VARCHAR(30) NOT NULL DEFAULT 'Cash',
            frequency ENUM('weekly','monthly','yearly') NOT NULL DEFAULT 'monthly',
            next_date DATE NOT NULL,
            active TINYINT(1) NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_recurring_user (user_id),
            CONSTRAINT fk_recurring_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        ) ENGINE=InnoDB""")
        connection.commit()
        print("Phase 1-5 additive database migration completed.")
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()


if __name__ == "__main__":
    main()
