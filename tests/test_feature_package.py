from pathlib import Path
import ast
ROOT=Path(__file__).resolve().parents[1]
def test_feature_api_python_syntax():
    ast.parse((ROOT/"backend/features/api.py").read_text(encoding="utf-8"))
def test_migration_contains_all_modules():
    sql=(ROOT/"database/migrations/002_full_feature_pack.sql").read_text().lower()
    for table in ["savings_goals","subscriptions","debts","financial_accounts","financial_events","app_notifications","audit_logs","phone_otps"]:
        assert f"create table if not exists {table}" in sql
def test_no_secrets_or_local_env():
    assert not (ROOT/".env").exists()
