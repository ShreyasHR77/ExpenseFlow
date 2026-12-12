"""Promote an existing registered user to admin. Run only by the database owner."""
import os, sys
from dotenv import load_dotenv
from database import get_db_connection
load_dotenv()
email=(sys.argv[1] if len(sys.argv)>1 else os.getenv("ADMIN_EMAIL","" )).strip().lower()
if not email: raise SystemExit("Usage: python backend/create_admin.py user@example.com")
con=get_db_connection(); cur=con.cursor()
cur.execute("UPDATE users SET role='admin' WHERE email=%s",(email,))
if cur.rowcount != 1: con.rollback(); raise SystemExit("User not found. Register the account first.")
con.commit(); cur.close(); con.close(); print("Admin role assigned to",email)
