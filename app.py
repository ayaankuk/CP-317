from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from datetime import datetime, timedelta

DB_PATH = "afrs.db"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'traveler'
    );

    CREATE TABLE IF NOT EXISTS flights (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        origin TEXT NOT NULL,
        destination TEXT NOT NULL,
        depart_date TEXT NOT NULL,
        depart_time TEXT NOT NULL,
        seats_total INTEGER NOT NULL,
        seats_available INTEGER NOT NULL,
        price REAL NOT NULL
    );

    CREATE TABLE IF NOT EXISTS bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        flight_id INTEGER NOT NULL,
        booked_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(flight_id) REFERENCES flights(id)
    );

    CREATE INDEX IF NOT EXISTS idx_flights_route_date
      ON flights(origin, destination, depart_date);
    """)
    conn.commit()
    conn.close()

def seed_data():
    conn = get_db()
    cur = conn.cursor()

    # Seed users
    count_users = cur.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if count_users == 0:
        cur.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
            ("admin", generate_password_hash("admin123"), "admin")
        )
        cur.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
            ("demo", generate_password_hash("demo123"), "traveler")
        )

    # Seed flights
    count_flights = cur.execute("SELECT COUNT(*) FROM flights").fetchone()[0]
    if count_flights == 0:
        flights = [
            ("YYZ", "YVR", "2025-11-10", "08:30", 150, 150, 429.99),
            ("YVR", "YYZ", "2025-11-15", "13:15", 150, 150, 419.50),
            ("YYZ", "YUL", "2025-11-12", "09:00", 120, 120, 149.00),
            ("YYC", "YYZ", "2025-11-18", "07:45", 160, 160, 289.00),
            ("YOW", "YYZ", "2025-11-11", "12:10", 100, 100, 99.00),
        ]
        cur.executemany("""
            INSERT INTO flights (origin, destination, depart_date, depart_time, seats_total, seats_available, price)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, flights)

    conn.commit()
    conn.close()

app = Flask(__name__)
app.config["SECRET_KEY"] = "dev-secret-change-me"

# Simple session lifetime
app.permanent_session_lifetime = timedelta(minutes=30)
@app.before_request
def make_session_permanent():
    session.permanent = True

# Initialize for Flask 3 at startup
def setup():
    init_db()
    seed_data()
setup()

def current_user():
    if "user_id" in session:
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()
        conn.close()
        return user
    return None

@app.route("/")
def index():
    return render_template("index.html", user=current_user())

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        if not username or not password:
            flash("Username and password are required.")
            return redirect(url_for("register"))
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (username, generate_password_hash(password))
            )
            conn.commit()
            flash("Registration successful. You can log in now.")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Username already exists.")
        finally:
            conn.close()
    return render_template("register.html", user=current_user())

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["role"] = user["role"]
            flash("Logged in.")
            return redirect(url_for("index"))
        flash("Invalid credentials.")
    return render_template("login.html", user=current_user())

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out.")
    return redirect(url_for("index"))

@app.route("/search", methods=["GET", "POST"])
def search():
    results = []
    if request.method == "POST":
        origin = request.form["origin"].strip().upper()
        destination = request.form["destination"].strip().upper()
        depart_date = request.form["depart_date"]
        conn = get_db()
        results = conn.execute("""
            SELECT * FROM flights
            WHERE origin = ? AND destination = ? AND depart_date = ? AND seats_available > 0
            ORDER BY depart_time
        """, (origin, destination, depart_date)).fetchall()
        conn.close()
        if not results:
            flash("No matching flights found.")
    return render_template("search.html", user=current_user(), results=results)

@app.route("/book/<int:flight_id>", methods=["POST"])
def book(flight_id):
    user = current_user()
    if not user:
        flash("Please log in to book.")
        return redirect(url_for("login"))

    conn = get_db()
    cur = conn.cursor()
    flight = cur.execute("SELECT * FROM flights WHERE id = ?", (flight_id,)).fetchone()
    if not flight:
        conn.close()
        flash("Flight not found.")
        return redirect(url_for("search"))

    if flight["seats_available"] <= 0:
        conn.close()
        flash("No seats available.")
        return redirect(url_for("search"))

    try:
        cur.execute(
            "INSERT INTO bookings (user_id, flight_id, booked_at) VALUES (?, ?, ?)",
            (user["id"], flight_id, datetime.utcnow().isoformat())
        )
        cur.execute(
            "UPDATE flights SET seats_available = seats_available - 1 WHERE id = ?",
            (flight_id,)
        )
        conn.commit()
        flash("Booking confirmed.")
    except Exception:
        conn.rollback()
        flash("Booking failed. Please try again.")
        raise
    finally:
        conn.close()

    return redirect(url_for("bookings"))

@app.route("/bookings")
def bookings():
    user = current_user()
    if not user:
        flash("Please log in to view bookings.")
        return redirect(url_for("login"))
    conn = get_db()
    rows = conn.execute("""
        SELECT b.id as booking_id, f.origin, f.destination, f.depart_date, f.depart_time, f.price
        FROM bookings b
        JOIN flights f ON f.id = b.flight_id
        WHERE b.user_id = ?
        ORDER BY b.id DESC
    """, (user["id"],)).fetchall()
    conn.close()
    return render_template("bookings.html", user=user, bookings=rows)

@app.route("/admin/add-flight", methods=["GET", "POST"])
def admin_add_flight():
    user = current_user()
    if not user or user["role"] != "admin":
        flash("Admin access required.")
        return redirect(url_for("login"))

    if request.method == "POST":
        origin = request.form["origin"].strip().upper()
        destination = request.form["destination"].strip().upper()
        depart_date = request.form["depart_date"]
        depart_time = request.form["depart_time"]
        seats_total = int(request.form["seats_total"])
        price = float(request.form["price"])

        conn = get_db()
        conn.execute("""
            INSERT INTO flights (origin, destination, depart_date, depart_time, seats_total, seats_available, price)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (origin, destination, depart_date, depart_time, seats_total, seats_total, price))
        conn.commit()
        conn.close()
        flash("Flight added.")
        return redirect(url_for("admin_add_flight"))

    return render_template("admin_add_flight.html", user=user)

if __name__ == "__main__":
    app.run(debug=True)
