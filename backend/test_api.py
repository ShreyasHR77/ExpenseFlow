
import requests

url = "http://127.0.0.1:5000/add-expense"

data = {
    "title": "Lunch",
    "amount": 120,
    "category": "Food",
    "expense_date": "2026-12-10",
    "description": "Lunch at college"
}

response = requests.post(url, json=data)

print("Status Code:", response.status_code)
print("Response:", response.json())
