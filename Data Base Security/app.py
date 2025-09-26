from flask import Flask, render_template, request, redirect, url_for, session, flash, g
import sqlite3
import hashlib
import secrets
import hmac
from functools import wraps

DB_PATH = "ems.db"

app = Flask(__name__)
app.config["SECRET_KEY"] = "dev-secret-change-me"  # replace in production

# ---------- Security helpers (SHA3 + salt) ----------
def hash_password_sha3(password: str, salt_hex: str) -> str:
    return hashlib.sha3_512((salt_hex + password).encode("utf-8")).hexdigest()

def verify_password_sha3(password: str, salt_hex: str, stored_hash: str) -> bool:
    calc = hash_password_sha3(password, salt_hex)
    # constant-time comparison
    return hmac.compare_digest(calc, stored_hash)

# ---------- DB helpers ----------
def get_db():
    if "db" not in g:
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        g.db = conn
    return g.db

@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper

def manager_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
        if not user or user["is_manager"] != 1:
            flash("Unauthorized", "error")
            return redirect(url_for("employee_dashboard"))
        return f(*args, **kwargs)
    return wrapper

def current_user():
    if "user_id" not in session:
        return None
    db = get_db()
    return db.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()

# ---------- Routes ----------
@app.route("/", methods=["GET"])
def home():
    if "user_id" in session:
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
        if user and user["is_manager"] == 1:
            return redirect(url_for("manager_dashboard"))
        return redirect(url_for("employee_dashboard"))
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and verify_password_sha3(password, user["password_salt"], user["password_hash"]):
            session["user_id"] = user["id"]
            if user["is_manager"] == 1:
                return redirect(url_for("manager_dashboard"))
            return redirect(url_for("employee_dashboard"))
        flash("Invalid credentials", "error")
        return redirect(url_for("login"))

    return render_template("login.html")

@app.route("/change_password", methods=["POST"])
def change_password():
    """
    Change password is available right on the login page.
    Requires email + old_password + new_password (+confirm).
    Works for both manager and employees.
    """
    email = request.form.get("cp_email", "").strip().lower()
    old = request.form.get("cp_old_password", "")
    new = request.form.get("cp_new_password", "")
    confirm = request.form.get("cp_confirm_password", "")

    if not (email and old and new and confirm):
        flash("All fields are required for password change.", "error")
        return redirect(url_for("login"))
    if new != confirm:
        flash("New passwords do not match.", "error")
        return redirect(url_for("login"))
    if len(new) < 6:
        flash("Password must be at least 6 characters.", "error")
        return redirect(url_for("login"))

    db = get_db()
    user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if not user or not verify_password_sha3(old, user["password_salt"], user["password_hash"]):
        flash("Invalid email or current password.", "error")
        return redirect(url_for("login"))

    # rotate salt on password change
    new_salt = secrets.token_hex(16)
    new_hash = hash_password_sha3(new, new_salt)
    db.execute("UPDATE users SET password_hash=?, password_salt=? WHERE id=?",
               (new_hash, new_salt, user["id"]))
    db.commit()
    flash("Password updated. Please log in.", "success")
    return redirect(url_for("login"))

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# -------- Manager Views --------
@app.route("/manager", methods=["GET"])
@manager_required
def manager_dashboard():
    db = get_db()
    employees = db.execute(
        "SELECT id, name, email, role, salary FROM users WHERE is_manager=0 ORDER BY created_at DESC"
    ).fetchall()
    return render_template("manager_dashboard.html", employees=employees)

@app.route("/manager/add_employee", methods=["POST"])
@manager_required
def add_employee():
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    role = request.form.get("role", "").strip()
    salary = request.form.get("salary", "").strip()
    password = request.form.get("password", "").strip()

    if not (name and email and role and salary and password):
        flash("All fields are required.", "error")
        return redirect(url_for("manager_dashboard"))

    try:
        salary_val = int(salary)
        if salary_val < 0:
            raise ValueError
    except ValueError:
        flash("Salary must be a non-negative integer.", "error")
        return redirect(url_for("manager_dashboard"))

    db = get_db()
    try:
        salt = secrets.token_hex(16)
        pwd_hash = hash_password_sha3(password, salt)
        db.execute(
            """INSERT INTO users (name, email, password_hash, password_salt, role, salary, is_manager)
               VALUES (?, ?, ?, ?, ?, ?, 0)""",
            (name, email, pwd_hash, salt, role, salary_val),
        )
        db.commit()
        flash("Employee added and access granted.", "success")
    except sqlite3.IntegrityError:
        flash("Email already exists.", "error")

    return redirect(url_for("manager_dashboard"))

@app.route("/manager/update_salary/<int:user_id>", methods=["POST"])
@manager_required
def update_salary(user_id):
    new_salary_str = request.form.get("new_salary", "").strip()
    note = request.form.get("note", "").strip()

    try:
        new_salary = int(new_salary_str)
        if new_salary < 0:
            raise ValueError
    except ValueError:
        flash("Invalid salary.", "error")
        return redirect(url_for("manager_dashboard"))

    db = get_db()
    emp = db.execute("SELECT id, salary FROM users WHERE id=? AND is_manager=0", (user_id,)).fetchone()
    if not emp:
        flash("Employee not found.", "error")
        return redirect(url_for("manager_dashboard"))

    old_salary = emp["salary"]
    change = new_salary - old_salary

    if change != 0:
        db.execute("UPDATE users SET salary=? WHERE id=?", (new_salary, user_id))
        db.execute(
            """INSERT INTO salary_history (user_id, change_amount, old_salary, new_salary, note, changed_by)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (user_id, change, old_salary, new_salary, note, session["user_id"]),
        )
        db.commit()
        flash("Salary updated.", "success")
    else:
        flash("No change in salary.", "info")

    return redirect(url_for("manager_dashboard"))

@app.route("/manager/delete_employee/<int:user_id>", methods=["POST"])
@manager_required
def delete_employee(user_id):
    db = get_db()
    emp = db.execute("SELECT * FROM users WHERE id=? AND is_manager=0", (user_id,)).fetchone()
    if not emp:
        flash("Employee not found.", "error")
        return redirect(url_for("manager_dashboard"))

    db.execute("DELETE FROM salary_history WHERE user_id=?", (user_id,))
    db.execute("DELETE FROM users WHERE id=?", (user_id,))
    db.commit()
    flash("Employee removed and access revoked (email deleted).", "success")
    return redirect(url_for("manager_dashboard"))

# -------- Employee Views --------
@app.route("/employee", methods=["GET"])
@login_required
def employee_dashboard():
    db = get_db()
    user = current_user()
    if user["is_manager"] == 1:
        return redirect(url_for("manager_dashboard"))

    teammates = db.execute(
        "SELECT name, email FROM users WHERE role=? AND is_manager=0 AND id!=? ORDER BY name ASC",
        (user["role"], user["id"]),
    ).fetchall()

    history = db.execute(
        """SELECT change_amount, old_salary, new_salary, note, changed_at
           FROM salary_history WHERE user_id=?
           ORDER BY changed_at DESC""",
        (user["id"],),
    ).fetchall()

    return render_template(
        "employee_dashboard.html",
        user=user,
        teammates=teammates,
        history=history
    )

if __name__ == "__main__":
    app.run(debug=True)
