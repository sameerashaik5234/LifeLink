
import mysql.connector
from werkzeug.security import generate_password_hash
from getpass import getpass

db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="lifelink@2324",
    database="lifelink"
)

cursor = db.cursor(dictionary=True)

cursor.execute("SELECT id, name, email, role FROM users")
users = cursor.fetchall()

cursor.execute("SELECT id, name, email FROM hospitals")
hospitals = cursor.fetchall()

accounts = []

print("\n===== USER ACCOUNTS =====")
for u in users:
    accounts.append(("users", u["id"]))
    print(f"{len(accounts)}. {u['name']} | {u['email']} | {u['role']}")

print("\n===== HOSPITAL ACCOUNTS =====")
for h in hospitals:
    accounts.append(("hospitals", h["id"]))
    print(f"{len(accounts)}. {h['name']} | {h['email']} | Hospital")

choice = input("\nSelect account number to reset (0 to exit): ")

if choice.isdigit() and 1 <= int(choice) <= len(accounts):
    table, account_id = accounts[int(choice) - 1]

    password = getpass("Enter new password: ")
    confirm = getpass("Confirm new password: ")

    if len(password) < 8:
        print("Password must contain at least 8 characters.")
    elif password != confirm:
        print("Passwords do not match.")
    else:
        hashed = generate_password_hash(password)

        cursor.execute(
            f"UPDATE {table} SET password = %s WHERE id = %s",
            (hashed, account_id)
        )

        db.commit()
        print("Password reset successful!")

else:
    print("No changes made.")

cursor.close()
db.close()
