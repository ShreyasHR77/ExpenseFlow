-- Income table for fresh installations. Apply after database/fresh_schema.sql.
CREATE TABLE IF NOT EXISTS income (
 id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
 user_id INT NOT NULL,
 title VARCHAR(120) NOT NULL,
 amount DECIMAL(10,2) NOT NULL,
 category VARCHAR(60) NOT NULL DEFAULT 'Other',
 source VARCHAR(120) NULL,
 income_date DATE NOT NULL,
 notes VARCHAR(1000) NULL,
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY (id), KEY idx_income_user_date (user_id, income_date),
 CONSTRAINT fk_income_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
 CONSTRAINT chk_income_amount_positive CHECK (amount > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
