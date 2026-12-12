-- ExpenseFlow Phase 2: persistent rate-limit storage
-- Run this once against the existing expense_manager database after taking a fresh backup.
CREATE TABLE IF NOT EXISTS rate_limit_buckets (
    bucket_key CHAR(64) NOT NULL PRIMARY KEY,
    window_started_at DATETIME NOT NULL,
    attempt_count INT UNSIGNED NOT NULL DEFAULT 0,
    INDEX idx_rate_limit_window (window_started_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
