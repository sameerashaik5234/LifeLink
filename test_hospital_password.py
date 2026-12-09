from werkzeug.security import check_password_hash

stored_password = "scrypt:32768:8:1$cLKhl0s958Zq3UXV$44539e1beb3b5ba6bbf6b28a5b604452d9a9fd228f406e19707c79d3ab2c59e16ce4436e577c68df9ee68784be8b918deb72b0d6e1ce002e2409bb88a3f07345"

password = "Hospital@123"

if check_password_hash(stored_password, password):
    print("✅ PASSWORD MATCHES")
else:
    print("❌ PASSWORD DOES NOT MATCH")