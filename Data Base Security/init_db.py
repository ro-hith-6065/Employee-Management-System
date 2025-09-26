import sqlite3
import hashlib
import secrets

DB_PATH = "ems.db"

def hash_password_sha3(password: str, salt_hex: str) -> str:
    # sha3_512(salt + password) -> hex
    return hashlib.sha3_512((salt_hex + password).encode("utf-8")).hexdigest()

def main():
    conn = sqlite3.connect(DB_PATH)
    with open("schema.sql", "r", encoding="utf-8") as f:
        conn.executescript(f.read())

    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM users WHERE is_manager=1")
    exists = cur.fetchone()[0]

    if exists == 0:
        salt = secrets.token_hex(16)
        pwd_hash = hash_password_sha3("manager123", salt)
        cur.execute(
            """
            INSERT INTO users (name, email, password_hash, password_salt, role, salary, is_manager)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Admin Manager",
                "manager@company.com",
                pwd_hash,
                salt,
                "Manager",
                0,
                1,
            ),
        )
        print("Created default manager: manager@company.com / manager123")
    else:
        print("Manager already exists. No new manager created.")

    conn.commit()
    conn.close()

if __name__ == "__main__":
    main()
