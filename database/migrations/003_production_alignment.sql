-- ExpenseFlow production alignment migration (MySQL 8.0.46)
-- Run AFTER 002_full_feature_pack.sql. Additive only; does not drop existing tables or rows.
-- Take a database backup before applying any migration.

DELIMITER //
CREATE PROCEDURE expenseflow_add_column_if_missing(
    IN p_table VARCHAR(64), IN p_column VARCHAR(64), IN p_definition TEXT
)
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = p_table AND COLUMN_NAME = p_column
    ) THEN
        SET @expenseflow_sql = CONCAT(
            'ALTER TABLE `', REPLACE(p_table,'`','``'), '` ADD COLUMN `',
            REPLACE(p_column,'`','``'), '` ', p_definition
        );
        PREPARE expenseflow_stmt FROM @expenseflow_sql;
        EXECUTE expenseflow_stmt;
        DEALLOCATE PREPARE expenseflow_stmt;
    END IF;
END//
DELIMITER ;

-- Existing users table from the supplied project; safe when 002 has already added these.
CALL expenseflow_add_column_if_missing('users','role',"VARCHAR(20) NOT NULL DEFAULT 'user'");
CALL expenseflow_add_column_if_missing('users','phone',"VARCHAR(30) NULL");
CALL expenseflow_add_column_if_missing('users','phone_verified',"TINYINT(1) NOT NULL DEFAULT 0");
CALL expenseflow_add_column_if_missing('users','is_active',"TINYINT(1) NOT NULL DEFAULT 1");

-- Main app and feature API both use category. The feature API now also accepts it.
CALL expenseflow_add_column_if_missing('income','category',"VARCHAR(60) NOT NULL DEFAULT 'Other'");
CALL expenseflow_add_column_if_missing('income','notes',"VARCHAR(1000) NULL");

CREATE TABLE IF NOT EXISTS login_events (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    auth_method VARCHAR(30) NOT NULL DEFAULT 'password',
    ip_address VARCHAR(45) NULL,
    user_agent VARCHAR(500) NULL,
    success TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_login_events_user_created (user_id, created_at),
    KEY idx_login_events_created (created_at),
    CONSTRAINT fk_login_events_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Admin metadata: no passwords, OTPs, or personal finance records are exposed here.
CREATE TABLE IF NOT EXISTS google_identities (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    google_sub VARCHAR(255) NOT NULL,
    email VARCHAR(150) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_google_sub (google_sub),
    UNIQUE KEY uq_google_user (user_id),
    CONSTRAINT fk_google_identity_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

DROP PROCEDURE expenseflow_add_column_if_missing;

-- Verify resulting key tables/columns.
SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_SCHEMA=DATABASE()
AND TABLE_NAME IN ('income','savings_goals','subscriptions','debts','financial_accounts',
                   'financial_events','app_notifications','notification_preferences',
                   'audit_logs','phone_otps','login_events','google_identities')
ORDER BY TABLE_NAME;
