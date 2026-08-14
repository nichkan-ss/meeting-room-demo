from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import sqlite3
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database.db"

app = Flask(__name__)
app.secret_key = "meeting-room-demo-secret"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS rooms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        capacity INTEGER NOT NULL,
        location TEXT NOT NULL,
        equipment TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS reservations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        room_id INTEGER NOT NULL,
        user_name TEXT NOT NULL,
        user_email TEXT NOT NULL,
        booking_date TEXT NOT NULL,
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        purpose TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Confirmed',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(room_id) REFERENCES rooms(id)
    );
    """)

    room_count = conn.execute("SELECT COUNT(*) FROM rooms").fetchone()[0]
    if room_count == 0:
        conn.executemany(
            "INSERT INTO rooms (name, capacity, location, equipment) VALUES (?, ?, ?, ?)",
            [
                ("Meeting Room A", 10, "Building A · 2nd Floor", "Projector, TV, Whiteboard"),
                ("Meeting Room B", 20, "Building A · 3rd Floor", "Projector, Video Conference"),
                ("Meeting Room C", 8, "Building B · 1st Floor", "TV, Whiteboard"),
                ("Meeting Room D", 12, "Building B · 2nd Floor", "Projector, Whiteboard"),
                ("Meeting Room E", 6, "Building C · 1st Floor", "TV"),
            ],
        )

    reservation_count = conn.execute("SELECT COUNT(*) FROM reservations").fetchone()[0]
    if reservation_count == 0:
        conn.executemany(
            """INSERT INTO reservations
            (room_id, user_name, user_email, booking_date, start_time, end_time, purpose)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [
                (1, "Nich Kan", "demo@example.com", "2026-08-14", "10:00", "11:00", "Project meeting"),
                (2, "Demo User", "user@example.com", "2026-08-14", "13:00", "14:30", "Team discussion"),
                (3, "Demo User", "user@example.com", "2026-08-15", "09:00", "10:00", "Planning"),
            ],
        )

    conn.commit()
    conn.close()


def validate_booking(room_id, booking_date, start_time, end_time, exclude_id=None):
    if not all([room_id, booking_date, start_time, end_time]):
        return "Please complete all booking fields."

    if start_time >= end_time:
        return "End time must be later than start time."

    query = """
        SELECT id FROM reservations
        WHERE room_id = ?
          AND booking_date = ?
          AND status = 'Confirmed'
          AND start_time < ?
          AND end_time > ?
    """
    params = [room_id, booking_date, end_time, start_time]

    if exclude_id:
        query += " AND id != ?"
        params.append(exclude_id)

    conn = get_db()
    conflict = conn.execute(query, params).fetchone()
    conn.close()

    if conflict:
        return "This room is already reserved during the selected time."
    return None


@app.route("/")
def dashboard():
    conn = get_db()
    rooms = conn.execute("SELECT * FROM rooms ORDER BY id").fetchall()
    today = datetime.now().strftime("%Y-%m-%d")

    total_rooms = len(rooms)
    today_reservations = conn.execute(
        "SELECT COUNT(*) FROM reservations WHERE booking_date = ? AND status = 'Confirmed'",
        (today,),
    ).fetchone()[0]

    upcoming = conn.execute("""
        SELECT r.*, rm.name AS room_name
        FROM reservations r
        JOIN rooms rm ON rm.id = r.room_id
        WHERE r.status = 'Confirmed'
        ORDER BY r.booking_date, r.start_time
        LIMIT 6
    """).fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        rooms=rooms,
        total_rooms=total_rooms,
        today_reservations=today_reservations,
        upcoming=upcoming,
        today=today,
    )


@app.route("/rooms")
def rooms():
    conn = get_db()
    room_rows = conn.execute("SELECT * FROM rooms ORDER BY id").fetchall()
    conn.close()
    return render_template("rooms.html", rooms=room_rows)


@app.route("/booking/<int:room_id>", methods=["GET", "POST"])
def booking(room_id):
    conn = get_db()
    room = conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
    conn.close()

    if not room:
        flash("Room not found.", "error")
        return redirect(url_for("rooms"))

    if request.method == "POST":
        user_name = request.form.get("user_name", "").strip()
        user_email = request.form.get("user_email", "").strip()
        booking_date = request.form.get("booking_date", "")
        start_time = request.form.get("start_time", "")
        end_time = request.form.get("end_time", "")
        purpose = request.form.get("purpose", "").strip()

        error = validate_booking(room_id, booking_date, start_time, end_time)

        if not user_name or not user_email or not purpose:
            error = "Please complete all required fields."

        if not error:
            conn = get_db()
            conn.execute(
                """INSERT INTO reservations
                (room_id, user_name, user_email, booking_date, start_time, end_time, purpose)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (room_id, user_name, user_email, booking_date, start_time, end_time, purpose),
            )
            conn.commit()
            conn.close()
            flash("Room booked successfully.", "success")
            return redirect(url_for("reservations"))

        flash(error, "error")

    return render_template("booking.html", room=room)


@app.route("/reservations")
def reservations():
    conn = get_db()
    rows = conn.execute("""
        SELECT r.*, rm.name AS room_name, rm.location
        FROM reservations r
        JOIN rooms rm ON rm.id = r.room_id
        ORDER BY r.booking_date DESC, r.start_time DESC
    """).fetchall()
    conn.close()
    return render_template("reservations.html", reservations=rows)


@app.post("/reservations/<int:reservation_id>/cancel")
def cancel_reservation(reservation_id):
    conn = get_db()
    conn.execute(
        "UPDATE reservations SET status = 'Cancelled' WHERE id = ?",
        (reservation_id,),
    )
    conn.commit()
    conn.close()
    flash("Reservation cancelled.", "success")
    return redirect(url_for("reservations"))


@app.route("/admin")
def admin():
    conn = get_db()
    total_rooms = conn.execute("SELECT COUNT(*) FROM rooms").fetchone()[0]
    total_reservations = conn.execute("SELECT COUNT(*) FROM reservations").fetchone()[0]
    confirmed = conn.execute(
        "SELECT COUNT(*) FROM reservations WHERE status = 'Confirmed'"
    ).fetchone()[0]
    cancelled = conn.execute(
        "SELECT COUNT(*) FROM reservations WHERE status = 'Cancelled'"
    ).fetchone()[0]

    rows = conn.execute("""
        SELECT r.*, rm.name AS room_name
        FROM reservations r
        JOIN rooms rm ON rm.id = r.room_id
        ORDER BY r.booking_date DESC, r.start_time DESC
    """).fetchall()
    conn.close()

    return render_template(
        "admin.html",
        total_rooms=total_rooms,
        total_reservations=total_reservations,
        confirmed=confirmed,
        cancelled=cancelled,
        reservations=rows,
    )


@app.get("/api/room-status")
def room_status():
    booking_date = request.args.get("date")
    if not booking_date:
        return jsonify({"error": "date is required"}), 400

    conn = get_db()
    rooms = conn.execute("SELECT * FROM rooms ORDER BY id").fetchall()
    reservations = conn.execute(
        """SELECT room_id, start_time, end_time FROM reservations
           WHERE booking_date = ? AND status = 'Confirmed'""",
        (booking_date,),
    ).fetchall()
    conn.close()

    result = []
    for room in rooms:
        room_reservations = [dict(r) for r in reservations if r["room_id"] == room["id"]]
        result.append({**dict(room), "reservations": room_reservations})

    return jsonify(result)


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
