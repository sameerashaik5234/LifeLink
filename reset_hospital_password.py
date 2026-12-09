import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash

EMAIL = "hospital@test.com"
NEW_PASSWORD = "Hospital@123"

try:
    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="lifelink@2324",
        database="lifelink"
    )

    cursor = conn.cursor()

    # Create a completely new password hash
    hashed_password = generate_password_hash(NEW_PASSWORD)

    cursor.execute("""
        UPDATE hospitals
        SET password = %s
        WHERE email = %s
    """, (hashed_password, EMAIL))

    conn.commit()

    if cursor.rowcount == 1:
        print("✅ Hospital password updated!")

        # Read the newly saved hash
        cursor.execute("""
            SELECT password
            FROM hospitals
            WHERE email = %s
        """, (EMAIL,))

        row = cursor.fetchone()

        if row and check_password_hash(row[0], NEW_PASSWORD):
            print("✅ PASSWORD VERIFIED SUCCESSFULLY!")
            print()
            print("Hospital Email:", EMAIL)
            print("Hospital Password:", NEW_PASSWORD)
        else:
            print("❌ Password verification failed.")

    else:
        print("❌ Hospital email not found.")

    cursor.close()
    conn.close()

except Exception as e:
    print("❌ Error:", e)