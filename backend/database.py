
import os
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv
from mysql.connector import Error


# Find the main project folder
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from the project .env file
load_dotenv(BASE_DIR / ".env")


def get_db_connection():
    """
    Create and return a connection to the Expense Manager database.
    """

    try:
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST", "127.0.0.1"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME"),
            connection_timeout=10
        )

        if connection.is_connected():
            return connection

        raise Error("Could not connect to the database.")

    except (Error, ValueError) as error:
        print("Database connection error:", error)
        raise
