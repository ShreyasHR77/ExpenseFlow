-- Expense Manager feature pack. Additive only: does not drop existing tables.
-- Back up the database before applying. Run once against expense_manager.

CREATE TABLE IF NOT EXISTS income (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, title VARCHAR(120) NOT NULL, amount DECIMAL(12,2) NOT NULL, category VARCHAR(60) NOT NULL DEFAULT 'Other', source VARCHAR(120) NULL, income_date DATE NOT NULL, notes VARCHAR(1000) NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 INDEX idx_income_user_date(user_id,income_date), CONSTRAINT fk_income_user FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS savings_goals (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, name VARCHAR(120) NOT NULL, target_amount DECIMAL(12,2) NOT NULL, current_amount DECIMAL(12,2) NOT NULL DEFAULT 0, target_date DATE NULL, notes VARCHAR(1000) NULL, status ENUM('active','completed','paused') NOT NULL DEFAULT 'active', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 INDEX idx_goals_user(user_id), CONSTRAINT fk_goals_user FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS subscriptions (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, name VARCHAR(120) NOT NULL, amount DECIMAL(12,2) NOT NULL, billing_cycle ENUM('weekly','monthly','quarterly','yearly') NOT NULL DEFAULT 'monthly', next_billing_date DATE NOT NULL, category VARCHAR(80) NULL, active TINYINT(1) NOT NULL DEFAULT 1, notes VARCHAR(1000) NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 INDEX idx_sub_user_date(user_id,next_billing_date), CONSTRAINT fk_sub_user FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS debts (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, title VARCHAR(120) NOT NULL, debt_type ENUM('borrowed','lent') NOT NULL, principal DECIMAL(12,2) NOT NULL, outstanding DECIMAL(12,2) NOT NULL, counterparty VARCHAR(120) NULL, due_date DATE NULL, notes VARCHAR(1000) NULL, status ENUM('open','settled') NOT NULL DEFAULT 'open', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 INDEX idx_debt_user(user_id,status), CONSTRAINT fk_debt_user FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS financial_accounts (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, name VARCHAR(100) NOT NULL, account_type VARCHAR(40) NOT NULL, institution VARCHAR(100) NULL, opening_balance DECIMAL(12,2) NOT NULL DEFAULT 0, currency CHAR(3) NOT NULL DEFAULT 'INR', active TINYINT(1) NOT NULL DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 INDEX idx_accounts_user(user_id), CONSTRAINT fk_accounts_user FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS financial_events (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, title VARCHAR(120) NOT NULL, event_date DATE NOT NULL, amount DECIMAL(12,2) NULL, event_type VARCHAR(40) NOT NULL DEFAULT 'bill', notes VARCHAR(1000) NULL, reminder TINYINT(1) NOT NULL DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 INDEX idx_events_user_date(user_id,event_date), CONSTRAINT fk_events_user FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS app_notifications (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, title VARCHAR(160) NOT NULL, body TEXT NOT NULL, channel VARCHAR(20) NOT NULL DEFAULT 'in_app', read_at DATETIME NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 INDEX idx_notifications_user(user_id,created_at), CONSTRAINT fk_notifications_user FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS notification_preferences (
 user_id INT PRIMARY KEY, email_enabled TINYINT(1) NOT NULL DEFAULT 1, sms_enabled TINYINT(1) NOT NULL DEFAULT 0, in_app_enabled TINYINT(1) NOT NULL DEFAULT 1, budget_alerts TINYINT(1) NOT NULL DEFAULT 1, security_alerts TINYINT(1) NOT NULL DEFAULT 1, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
 CONSTRAINT fk_preferences_user FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS audit_logs (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, actor_user_id INT NULL, target_user_id INT NULL, action VARCHAR(100) NOT NULL, details JSON NULL, ip_address VARCHAR(45) NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 INDEX idx_audit_created(created_at), INDEX idx_audit_target(target_user_id),
 CONSTRAINT fk_audit_actor FOREIGN KEY(actor_user_id) REFERENCES users(id) ON DELETE SET NULL, CONSTRAINT fk_audit_target FOREIGN KEY(target_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE IF NOT EXISTS phone_otps (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, phone VARCHAR(30) NOT NULL, otp_hash CHAR(64) NOT NULL, expires_at DATETIME NOT NULL, attempts INT NOT NULL DEFAULT 0, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, INDEX idx_phone_otp_user(user_id), CONSTRAINT fk_phoneotp_user FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
