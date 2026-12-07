
from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash
)

from database import execute_query
from werkzeug.security import generate_password_hash, check_password_hash

import joblib
import os
from datetime import datetime

app = Flask(__name__)
app.secret_key = "bookease_secret_key_2026"

# Load ML model
model_path = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "model.pkl"
)

model = joblib.load(model_path) if os.path.exists(model_path) else None


@app.route("/")
def index():
    services = execute_query(
        "SELECT * FROM services ORDER BY service_id DESC",
        fetch=True
    )
    return render_template("index.html", services=services)


@app.route("/services")
def services():
    all_services = execute_query(
        "SELECT * FROM services",
        fetch=True
    )
    return render_template("services.html", services=all_services)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("All fields are required.")
            return redirect(url_for("register"))

        if len(password) < 6:
            flash("Password must be at least 6 characters.")
            return redirect(url_for("register"))

        existing = execute_query(
            "SELECT user_id FROM users WHERE email=%s",
            (email,),
            fetch=True
        )

        if existing:
            flash("Email already registered.")
            return redirect(url_for("register"))

        hashed_password = generate_password_hash(password)

        execute_query(
            "INSERT INTO users (name,email,password) VALUES (%s,%s,%s)",
            (name, email, hashed_password)
        )

        flash("Registration successful. Please login.")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        users = execute_query(
            "SELECT * FROM users WHERE email=%s",
            (email,),
            fetch=True
        )

        if users and check_password_hash(users[0]["password"], password):
            session["user_id"] = users[0]["user_id"]
            session["name"] = users[0]["name"]

            execute_query(
                "INSERT INTO login_history (user_id) VALUES (%s)",
                (users[0]["user_id"],)
            )

            flash("Welcome to BookEase!")
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have logged out successfully.")
    return redirect(url_for("index"))


@app.route("/booking/<int:service_id>", methods=["GET", "POST"])
def booking(service_id):
    if "user_id" not in session:
        flash("Please login before booking.")
        return redirect(url_for("login"))

    service = execute_query(
        "SELECT * FROM services WHERE service_id=%s",
        (service_id,),
        fetch=True
    )

    if not service:
        flash("Service not found.")
        return redirect(url_for("services"))

    service = service[0]

    if request.method == "POST":
        booking_date = request.form.get("booking_date")
        booking_time = request.form.get("booking_time")
        people = request.form.get("people", "1")

        try:
            selected_date = datetime.strptime(
                booking_date, "%Y-%m-%d"
            ).date()

            selected_time = datetime.strptime(
                booking_time, "%H:%M"
            ).time()

            people = int(people)

            if selected_date < datetime.now().date():
                flash("Please select a future date.")
                return redirect(url_for("booking", service_id=service_id))

            if people < 1 or people > 20:
                flash("People must be between 1 and 20.")
                return redirect(url_for("booking", service_id=service_id))

        except (ValueError, TypeError):
            flash("Please enter valid booking details.")
            return redirect(url_for("booking", service_id=service_id))

        execute_query(
            """INSERT INTO bookings
            (user_id, service_id, booking_date, booking_time, people, status)
            VALUES (%s,%s,%s,%s,%s,%s)""",
            (
                session["user_id"],
                service_id,
                booking_date,
                booking_time,
                people,
                "Confirmed"
            )
        )

        flash("Your booking has been confirmed!")
        return redirect(url_for("my_bookings"))

    return render_template("booking.html", service=service)


@app.route("/my_bookings")
def my_bookings():
    if "user_id" not in session:
        return redirect(url_for("login"))

    bookings = execute_query(
        """SELECT b.*, s.service_name, s.price
        FROM bookings b
        JOIN services s ON b.service_id=s.service_id
        WHERE b.user_id=%s
        ORDER BY b.booking_id DESC""",
        (session["user_id"],),
        fetch=True
    )

    return render_template(
        "my_bookings.html",
        bookings=bookings
    )


@app.route("/cancel_booking/<int:booking_id>")
def cancel_booking(booking_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    execute_query(
        """UPDATE bookings
        SET status='Cancelled'
        WHERE booking_id=%s AND user_id=%s
        AND status='Confirmed'""",
        (booking_id, session["user_id"])
    )

    flash("Booking cancellation processed.")
    return redirect(url_for("my_bookings"))


@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]

    total = execute_query(
        "SELECT COUNT(*) AS total FROM bookings WHERE user_id=%s",
        (user_id,),
        fetch=True
    )

    confirmed = execute_query(
        """SELECT COUNT(*) AS total FROM bookings
        WHERE user_id=%s AND status='Confirmed'""",
        (user_id,),
        fetch=True
    )

    cancelled = execute_query(
        """SELECT COUNT(*) AS total FROM bookings
        WHERE user_id=%s AND status='Cancelled'""",
        (user_id,),
        fetch=True
    )

    return render_template(
        "dashboard.html",
        total=total[0]["total"],
        confirmed=confirmed[0]["total"],
        cancelled=cancelled[0]["total"]
    )


@app.route("/predict", methods=["GET", "POST"])
def predict():
    result = None

    if request.method == "POST":
        if model is None:
            flash("ML model not found. Run train_model.py first.")
            return redirect(url_for("predict"))

        try:
            category = int(request.form["category"])
            month = int(request.form["month"])
            weekend = int(request.form["weekend"])
            advance_days = int(request.form["advance_days"])
            people = int(request.form["people"])

            if not (0 <= category <= 4):
                raise ValueError()

            if not (1 <= month <= 12):
                raise ValueError()

            if weekend not in (0, 1):
                raise ValueError()

            if not (0 <= advance_days <= 365):
                raise ValueError()

            if not (1 <= people <= 20):
                raise ValueError()

            prediction = model.predict([[
                category, month, weekend, advance_days, people
            ]])

            result = prediction[0]

        except (ValueError, KeyError):
            flash("Please enter valid prediction values.")

    return render_template("predict.html", result=result)


if __name__ == "__main__":
    app.run(debug=True)
