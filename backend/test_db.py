
from database import get_db_connection

try:
    connection = get_db_connection()

    if connection.is_connected():
        print("MySQL database connected successfully!")

    connection.close()

except Exception as e:
    print("Database connection failed:", e)
