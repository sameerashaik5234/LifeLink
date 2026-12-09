import mysql.connector
from werkzeug.security import generate_password_hash

conn = mysql.connector.connect(
    host="localhost",
    user="root",
    password="lifelink@2324",
    database="lifelink"
)

cursor = conn.cursor()

name = "LifeLink Admin"
email = "admin@lifelink.com"
phone = "9878652430"
password = "admin@123"

hashed_password = generate_password_hash(password)

cursor.execute("""
    INSERT INTO users
    (name, email, phone, password, role, blood_group, city, is_available)
    VALUES (%s, %s, %s, %s, 'admin', NULL, NULL, FALSE)
""", (
    name,
    email,
    phone,
    hashed_password
))

conn.commit()

print("Admin created successfully!")
print("Email:", email)
print("Password:", password)

cursor.close()
conn.close()