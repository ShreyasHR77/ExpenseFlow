"""Dependency-free static checks for the packaged project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
app = (ROOT / "backend" / "app.py").read_text(encoding="utf-8")
html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
js = (ROOT / "frontend" / "script.js").read_text(encoding="utf-8")
sql = (ROOT / "database" / "migrations" / "001_create_income.sql").read_text(encoding="utf-8")

assert '@app.route("/income", methods=["GET", "POST"])' in app
assert '@app.route("/income/<int:income_id>", methods=["PUT", "DELETE"])' in app
assert app.index('@app.route("/income",') < app.index('if __name__ == "__main__":')
assert 'id="incomeForm"' in html and 'id="incomeList"' in html
assert 'async function loadIncome()' in js and 'loadIncome()' in js
assert "CREATE TABLE IF NOT EXISTS income" in sql
assert "FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE" in sql
assert "DROP TABLE" not in sql.upper()
assert not (ROOT / ".env").exists()
print("Static package checks passed.")
