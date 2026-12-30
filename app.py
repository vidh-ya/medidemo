"""
MediGuide – Smart Hospital Information & Navigation System
Flask Backend Application

Note: All hospital details, doctors, timings, and fees are fictional demonstration data
created strictly for a college mini project.
"""

import json
import os
import re
import secrets
import sqlite3
from datetime import date, datetime, timedelta, timezone
from functools import wraps

import click
from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from database.db import (
    BASE_DIR,
    DB_PATH,
    generate_appointment_code,
    get_db_connection,
    init_db,
    row_to_admin,
    row_to_appointment,
    row_to_department,
    row_to_doctor,
    row_to_facility,
    row_to_fee,
    row_to_floor,
    save_inquiry,
    upsert_admin_account,
)


def _load_secret_key():
    """Load SECRET_KEY from environment or persist a random local key outside source control."""
    env_key = os.environ.get("MEDIGUIDE_SECRET_KEY")
    if env_key:
        return env_key
    instance_dir = os.path.join(BASE_DIR, "instance")
    os.makedirs(instance_dir, exist_ok=True)
    key_file = os.path.join(instance_dir, "secret_key")
    if os.path.exists(key_file):
        with open(key_file, "r", encoding="utf-8") as f:
            stored = f.read().strip()
            if len(stored) >= 32:
                return stored
    generated = secrets.token_hex(32)
    with open(key_file, "w", encoding="utf-8") as f:
        f.write(generated)
    return generated


app = Flask(__name__)
app.config["SECRET_KEY"] = _load_secret_key()
app.config["JSON_SORT_KEYS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("MEDIGUIDE_SECURE_COOKIES", "0") == "1"
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=4)

# Initialize SQLite database automatically on startup (creates/updates new tables too)
init_db()

DEMO_HOSPITAL_INFO = {
    "name": "MediGuide Hospital (Demo)",
    "tagline": "Smart Hospital Information & Navigation System",
    "address": "42 Wellness Avenue, Health District, Bengaluru – 560000 (Fictional Demo Address)",
    "phone": "+91 80-0000-0199",
    "emergency_phone": "+91 80-0000-0911",
    "ambulance_phone": "108 / +91 80-0000-0912 (Demo)",
    "email": "helpdesk@mediguide-demo.example",
    "opd_hours": "Monday – Saturday: 09:00 AM – 06:00 PM",
    "emergency_hours": "Open 24 × 7 (All Days, Including Holidays)",
    "lab_hours": "Monday – Sunday: 07:00 AM – 08:00 PM",
    "pharmacy_hours": "Open 24 × 7 (Ground Floor, Room G-05)",
    "disclaimer": "All doctor profiles, consultation fees, contact details, and schedules on MediGuide are fictional demonstration data for a college mini project.",
}

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MOBILE_PATTERN = re.compile(r"^[0-9+\-\s()]{7,20}$")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")

TIME_SLOTS = [
    "09:00 AM",
    "09:30 AM",
    "10:00 AM",
    "10:30 AM",
    "11:00 AM",
    "11:30 AM",
    "12:00 PM",
    "02:00 PM",
    "02:30 PM",
    "03:00 PM",
    "03:30 PM",
    "04:00 PM",
    "04:30 PM",
    "05:00 PM",
]

APPOINTMENT_STATUSES = ("Pending", "Approved", "Rejected", "Completed", "Cancelled")
DOCTOR_STATUSES = ("Available Today", "Afternoon OPD", "Limited Slots", "On Call")
AVATAR_COLORS = ("#0B63CE", "#0D9488", "#1D4ED8", "#0F766E", "#2563EB", "#0369A1", "#0284C7")


def _get_csrf_token():
    """Return the current session's CSRF token, creating one if absent."""
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def _verify_csrf():
    """Verify X-CSRF-Token header (or JSON csrf_token) matches the session token."""
    expected = session.get("csrf_token")
    provided = request.headers.get("X-CSRF-Token")
    if not provided and request.is_json:
        body = request.get_json(silent=True) or {}
        provided = body.get("csrf_token")
    if not expected or not provided or not secrets.compare_digest(str(expected), str(provided)):
        return False
    return True


def _get_current_admin():
    """Fetch the authenticated admin record from SQLite (without password_hash)."""
    admin_id = session.get("admin_id")
    if not admin_id:
        return None
    with get_db_connection() as conn:
        row = conn.execute("SELECT * FROM admins WHERE id = ?", (admin_id,)).fetchone()
        return row_to_admin(row) if row else None


def admin_required(view_func):
    """Protect admin HTML pages and JSON API endpoints."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        admin = _get_current_admin()
        if admin is None:
            session.pop("admin_id", None)
            if request.path.startswith("/api/"):
                return _api_error("Authentication required. Please sign in as an administrator.", 401)
            return redirect(url_for("admin_login_page"))
        return view_func(*args, **kwargs)
    return wrapped


def csrf_protected(view_func):
    """Require valid session CSRF token for state-changing requests."""
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not _verify_csrf():
            return _api_error("Invalid or missing security token. Please refresh the page and try again.", 403)
        return view_func(*args, **kwargs)
    return wrapped


def _slugify(value):
    slug = re.sub(r"[^a-z0-9]+", "-", str(value or "").lower()).strip("-")
    return slug or f"dept-{secrets.token_hex(2)}"


def _compute_initials(name):
    cleaned = re.sub(r"^dr\.?\s+", "", str(name or "").strip(), flags=re.IGNORECASE)
    parts = [p for p in re.split(r"\s+", cleaned) if p]
    if not parts:
        return "DR"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


@app.context_processor
def inject_hospital_info():
    """Make fictional hospital metadata, CSRF token, and auth state available to templates."""
    return {
        "hospital": DEMO_HOSPITAL_INFO,
        "csrf_token": _get_csrf_token(),
        "is_admin_logged_in": bool(session.get("admin_id")),
    }


@app.cli.command("create-admin")
@click.option("--username", prompt=True, help="Admin login username")
@click.option("--full-name", default="MediGuide Administrator", help="Admin display name")
@click.option("--email", default="admin@mediguide-demo.example", help="Admin email address")
@click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True, help="Admin password (min 8 chars)")
def create_admin_cli(username, full_name, email, password):
    """Create or update a MediGuide administrator account securely."""
    if len(password) < 8:
        raise click.ClickException("Password must be at least 8 characters long.")
    upsert_admin_account(username.strip(), password, full_name.strip(), email.strip())
    click.echo(f"Administrator account '{username.strip()}' saved successfully.")


def _safe_int(value):
    """Parse optional integer query parameters safely."""
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _api_error(message, status_code=400):
    return jsonify({"status": "error", "message": message}), status_code


# ---------------------------------------------------------------------------
# Page Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html", active_page="home")


@app.route("/departments")
def departments_page():
    return render_template("departments.html", active_page="departments")


@app.route("/floors")
def floors_page():
    return render_template("floors.html", active_page="floors")


@app.route("/doctors")
def doctors_page():
    return render_template("doctors.html", active_page="doctors")


@app.route("/budget")
def budget_page():
    return render_template("budget.html", active_page="budget")


@app.route("/facilities")
def facilities_page():
    return render_template("facilities.html", active_page="facilities")


@app.route("/contact")
def contact_page():
    return render_template("contact.html", active_page="contact")


@app.route("/appointments")
def appointments_page():
    return render_template("appointments.html", active_page="appointments", time_slots=TIME_SLOTS)


@app.route("/admin/login")
def admin_login_page():
    if _get_current_admin() is not None:
        return redirect(url_for("admin_dashboard_page"))
    return render_template("admin_login.html")


@app.route("/admin")
@admin_required
def admin_dashboard_page():
    admin = _get_current_admin()
    return render_template(
        "admin_dashboard.html",
        admin=admin,
        appointment_statuses=APPOINTMENT_STATUSES,
        doctor_statuses=DOCTOR_STATUSES,
    )


# ---------------------------------------------------------------------------
# REST API Routes
# ---------------------------------------------------------------------------

@app.route("/api/health", methods=["GET"])
def api_health():
    """Simple health check reporting database connectivity and seeded counts."""
    try:
        with get_db_connection() as conn:
            counts = {
                "floors": conn.execute("SELECT COUNT(*) FROM floors").fetchone()[0],
                "departments": conn.execute("SELECT COUNT(*) FROM departments").fetchone()[0],
                "doctors": conn.execute("SELECT COUNT(*) FROM doctors").fetchone()[0],
                "facilities": conn.execute("SELECT COUNT(*) FROM facilities").fetchone()[0],
                "fees": conn.execute("SELECT COUNT(*) FROM fees").fetchone()[0],
                "appointments": conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0],
            }
        return jsonify({
            "status": "ok",
            "database": os.path.basename(DB_PATH),
            "demo_data": True,
            "counts": counts,
        })
    except Exception:
        app.logger.exception("Database health check failed")
        return _api_error("Unable to connect to the database.", 500)


@app.route("/api/departments", methods=["GET"])
def api_departments():
    """Return all departments with optional floor or search filtering."""
    floor_param = request.args.get("floor")
    search_param = (request.args.get("q") or "").strip()

    query = "SELECT * FROM departments WHERE 1=1"
    params = []

    if floor_param not in (None, "", "all"):
        floor_num = _safe_int(floor_param)
        if floor_num is None or floor_num < 0 or floor_num > 4:
            return _api_error("Invalid floor parameter. Use a floor number between 0 and 4.", 400)
        query += " AND floor_number = ?"
        params.append(floor_num)

    if search_param:
        like_term = f"%{search_param}%"
        query += (
            " AND (LOWER(name) LIKE LOWER(?) OR LOWER(primary_doctor) LIKE LOWER(?) "
            "OR LOWER(description) LIKE LOWER(?) OR LOWER(room_number) LIKE LOWER(?) "
            "OR LOWER(services_json) LIKE LOWER(?))"
        )
        params.extend([like_term] * 5)

    query += " ORDER BY floor_number ASC, room_number ASC"

    try:
        with get_db_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            departments = [row_to_department(row) for row in rows]
        return jsonify({
            "status": "ok",
            "demo_data": True,
            "count": len(departments),
            "departments": departments,
        })
    except Exception:
        app.logger.exception("Failed to load departments")
        return _api_error("Could not load departments from the database.", 500)


@app.route("/api/departments/search", methods=["GET"])
def api_departments_search():
    """Search departments by name, doctor, room, service, or floor."""
    q = (request.args.get("q") or "").strip()
    floor_param = request.args.get("floor")

    if len(q) > 100:
        return _api_error("Search query must be 100 characters or fewer.", 400)

    query = """
        SELECT d.*, f.name AS floor_name
        FROM departments d
        JOIN floors f ON d.floor_number = f.floor_number
        WHERE 1=1
    """
    params = []

    if q:
        like_term = f"%{q}%"
        query += (
            " AND (LOWER(d.name) LIKE LOWER(?) OR LOWER(d.primary_doctor) LIKE LOWER(?) "
            "OR LOWER(d.room_number) LIKE LOWER(?) OR LOWER(d.description) LIKE LOWER(?) "
            "OR LOWER(d.services_json) LIKE LOWER(?) OR LOWER(f.name) LIKE LOWER(?))"
        )
        params.extend([like_term] * 6)

    if floor_param not in (None, "", "all"):
        floor_num = _safe_int(floor_param)
        if floor_num is None or floor_num < 0 or floor_num > 4:
            return _api_error("Invalid floor filter.", 400)
        query += " AND d.floor_number = ?"
        params.append(floor_num)

    query += " ORDER BY d.floor_number ASC, d.room_number ASC"

    try:
        with get_db_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            results = []
            for row in rows:
                item = row_to_department(row)
                item["floor_name"] = row["floor_name"]
                results.append(item)
        return jsonify({
            "status": "ok",
            "demo_data": True,
            "query": q,
            "count": len(results),
            "departments": results,
        })
    except Exception:
        app.logger.exception("Department search failed")
        return _api_error("Search failed due to a server error.", 500)


@app.route("/api/departments/<int:dept_id>", methods=["GET"])
def api_department_detail(dept_id):
    """Return a single department along with its assigned doctors."""
    try:
        with get_db_connection() as conn:
            row = conn.execute("SELECT * FROM departments WHERE id = ?", (dept_id,)).fetchone()
            if row is None:
                return _api_error("Department not found.", 404)
            dept = row_to_department(row)
            doctor_rows = conn.execute(
                "SELECT * FROM doctors WHERE department_id = ? ORDER BY name ASC",
                (dept_id,),
            ).fetchall()
            dept["doctors"] = [row_to_doctor(d) for d in doctor_rows]
        return jsonify({"status": "ok", "demo_data": True, "department": dept})
    except Exception:
        app.logger.exception("Failed to load department details")
        return _api_error("Unable to fetch department details.", 500)


@app.route("/api/doctors", methods=["GET"])
def api_doctors():
    """Return doctors with optional search, department, and availability status filters."""
    q = (request.args.get("q") or "").strip()
    department = (request.args.get("department") or "").strip()
    status = (request.args.get("status") or "").strip()

    if len(q) > 100:
        return _api_error("Search query must be 100 characters or fewer.", 400)

    query = "SELECT * FROM doctors WHERE 1=1"
    params = []

    if q:
        like_term = f"%{q}%"
        query += (
            " AND (LOWER(name) LIKE LOWER(?) OR LOWER(specialization) LIKE LOWER(?) "
            "OR LOWER(department_name) LIKE LOWER(?) OR LOWER(qualification) LIKE LOWER(?))"
        )
        params.extend([like_term] * 4)

    if department and department.lower() != "all":
        query += " AND LOWER(department_name) = LOWER(?)"
        params.append(department)

    if status and status.lower() != "all":
        query += " AND LOWER(availability_status) = LOWER(?)"
        params.append(status)

    query += " ORDER BY floor_number ASC, room_number ASC, name ASC"

    try:
        with get_db_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            doctors = [row_to_doctor(row) for row in rows]
        return jsonify({
            "status": "ok",
            "demo_data": True,
            "count": len(doctors),
            "doctors": doctors,
        })
    except Exception:
        app.logger.exception("Failed to load doctors")
        return _api_error("Could not load doctors from the database.", 500)


@app.route("/api/floors", methods=["GET"])
def api_floors():
    """Return all hospital floors with their departments, diagnostic zones, and facilities."""
    try:
        with get_db_connection() as conn:
            floor_rows = conn.execute("SELECT * FROM floors ORDER BY floor_number ASC").fetchall()
            dept_rows = conn.execute("SELECT * FROM departments ORDER BY floor_number ASC, room_number ASC").fetchall()
            fac_rows = conn.execute("SELECT * FROM facilities ORDER BY id ASC").fetchall()

        depts_by_floor = {}
        for row in dept_rows:
            dept = row_to_department(row)
            depts_by_floor.setdefault(dept["floor_number"], []).append(dept)

        facs_by_floor = {}
        for row in fac_rows:
            fac = row_to_facility(row)
            if fac["floor_number"] is not None:
                facs_by_floor.setdefault(fac["floor_number"], []).append(fac)

        floors = []
        for row in floor_rows:
            floor = row_to_floor(row)
            fn = floor["floor_number"]
            floor["departments"] = depts_by_floor.get(fn, [])
            floor["facilities"] = facs_by_floor.get(fn, [])
            floors.append(floor)

        return jsonify({
            "status": "ok",
            "demo_data": True,
            "count": len(floors),
            "floors": floors,
        })
    except Exception:
        app.logger.exception("Failed to load floors")
        return _api_error("Could not load floor directory.", 500)


@app.route("/api/facilities", methods=["GET"])
def api_facilities():
    """Return hospital facilities with optional category and search filters."""
    category = (request.args.get("category") or "").strip()
    q = (request.args.get("q") or "").strip()

    query = "SELECT * FROM facilities WHERE 1=1"
    params = []

    if category and category.lower() != "all":
        query += " AND LOWER(category) = LOWER(?)"
        params.append(category)

    if q:
        like_term = f"%{q}%"
        query += (
            " AND (LOWER(name) LIKE LOWER(?) OR LOWER(description) LIKE LOWER(?) "
            "OR LOWER(location_detail) LIKE LOWER(?) OR LOWER(category) LIKE LOWER(?) "
            "OR LOWER(highlights_json) LIKE LOWER(?))"
        )
        params.extend([like_term] * 5)

    query += " ORDER BY id ASC"

    try:
        with get_db_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            facilities = [row_to_facility(row) for row in rows]
        return jsonify({
            "status": "ok",
            "demo_data": True,
            "count": len(facilities),
            "facilities": facilities,
        })
    except Exception:
        app.logger.exception("Failed to load facilities")
        return _api_error("Could not load facilities.", 500)


@app.route("/api/fees", methods=["GET"])
def api_fees():
    """Return sample consultation, lab, imaging, and therapy fees."""
    category = (request.args.get("category") or "").strip()
    q = (request.args.get("q") or "").strip()

    query = "SELECT * FROM fees WHERE 1=1"
    params = []

    if category and category.lower() != "all":
        query += " AND LOWER(category) = LOWER(?)"
        params.append(category)

    if q:
        like_term = f"%{q}%"
        query += (
            " AND (LOWER(name) LIKE LOWER(?) OR LOWER(description) LIKE LOWER(?) "
            "OR LOWER(department_name) LIKE LOWER(?) OR LOWER(category) LIKE LOWER(?))"
        )
        params.extend([like_term] * 4)

    query += " ORDER BY is_featured DESC, category ASC, price ASC"

    try:
        with get_db_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            fees = [row_to_fee(row) for row in rows]
        return jsonify({
            "status": "ok",
            "demo_data": True,
            "currency": "INR",
            "disclaimer": "All prices are fictional demonstration figures for educational use only.",
            "count": len(fees),
            "fees": fees,
        })
    except Exception:
        app.logger.exception("Failed to load fees")
        return _api_error("Could not load fee schedule.", 500)


@app.route("/api/contact", methods=["POST"])
def api_contact():
    """Validate and save a fictional visitor inquiry into SQLite."""
    payload = request.get_json(silent=True) or {}
    full_name = str(payload.get("full_name", "")).strip()
    email = str(payload.get("email", "")).strip()
    phone = str(payload.get("phone", "")).strip()
    topic = str(payload.get("topic", "General Inquiry")).strip() or "General Inquiry"
    message = str(payload.get("message", "")).strip()

    errors = []
    if len(full_name) < 2 or len(full_name) > 80:
        errors.append("Please enter your full name (2–80 characters).")
    if not EMAIL_PATTERN.match(email) or len(email) > 120:
        errors.append("Please enter a valid email address.")
    if phone and not re.match(r"^[0-9+\-\s()]{7,20}$", phone):
        errors.append("Please enter a valid phone number or leave it blank.")
    if len(message) < 10 or len(message) > 1000:
        errors.append("Please enter a message between 10 and 1000 characters.")

    if errors:
        return jsonify({"status": "error", "message": " ".join(errors), "errors": errors}), 400

    try:
        inquiry_id = save_inquiry(full_name, email, phone, topic, message)
        return jsonify({
            "status": "ok",
            "message": "Your demo inquiry has been recorded successfully. No real medical message was sent.",
            "reference_id": f"MG-{inquiry_id:04d}",
        }), 201
    except Exception:
        app.logger.exception("Failed to save contact inquiry")
        return _api_error("Could not save your message. Please try again.", 500)


# ---------------------------------------------------------------------------
# Public Appointment Booking & Status APIs
# ---------------------------------------------------------------------------

@app.route("/api/appointments/slots", methods=["GET"])
def api_appointment_slots():
    """Return available and booked time slots for a doctor on a given date."""
    doctor_id = _safe_int(request.args.get("doctor_id"))
    appt_date = (request.args.get("date") or "").strip()

    if not doctor_id:
        return _api_error("A valid doctor_id is required.", 400)
    if not DATE_PATTERN.match(appt_date):
        return _api_error("Date must be in YYYY-MM-DD format.", 400)
    try:
        parsed_date = date.fromisoformat(appt_date)
    except ValueError:
        return _api_error("Invalid calendar date.", 400)

    if parsed_date < date.today():
        return _api_error("Please choose today or a future date.", 400)

    try:
        with get_db_connection() as conn:
            doc = conn.execute("SELECT id, name, department_name FROM doctors WHERE id = ?", (doctor_id,)).fetchone()
            if doc is None:
                return _api_error("Selected doctor was not found.", 404)
            booked_rows = conn.execute(
                """
                SELECT time_slot FROM appointments
                WHERE doctor_id = ? AND appointment_date = ?
                  AND status NOT IN ('Rejected', 'Cancelled')
                """,
                (doctor_id, appt_date),
            ).fetchall()
        booked_set = {row["time_slot"] for row in booked_rows}
        slots = [{"time_slot": s, "available": s not in booked_set} for s in TIME_SLOTS]
        return jsonify({
            "status": "ok",
            "doctor_id": doctor_id,
            "date": appt_date,
            "slots": slots,
        })
    except Exception:
        app.logger.exception("Failed to load appointment slots")
        return _api_error("Unable to check available slots.", 500)


@app.route("/api/appointments", methods=["POST"])
def api_create_appointment():
    """Validate and save a patient appointment request with duplicate prevention."""
    payload = request.get_json(silent=True) or {}

    department_id = _safe_int(payload.get("department_id"))
    doctor_id = _safe_int(payload.get("doctor_id"))
    appt_date = str(payload.get("appointment_date", "")).strip()
    time_slot = str(payload.get("time_slot", "")).strip()
    patient_name = str(payload.get("patient_name", "")).strip()
    mobile_number = str(payload.get("mobile_number", "")).strip()
    email = str(payload.get("email", "")).strip()
    reason = str(payload.get("reason", "")).strip()

    errors = []
    if not department_id:
        errors.append("Please select a hospital department.")
    if not doctor_id:
        errors.append("Please select a doctor.")
    if not DATE_PATTERN.match(appt_date):
        errors.append("Please choose a valid appointment date.")
    else:
        try:
            parsed_date = date.fromisoformat(appt_date)
            if parsed_date < date.today():
                errors.append("Appointment date cannot be in the past.")
            if parsed_date > date.today() + timedelta(days=90):
                errors.append("Appointments can only be booked up to 90 days ahead.")
        except ValueError:
            errors.append("Please choose a valid calendar date.")
    if time_slot not in TIME_SLOTS:
        errors.append("Please select an available time slot.")
    if len(patient_name) < 2 or len(patient_name) > 80:
        errors.append("Patient name must be between 2 and 80 characters.")
    if not MOBILE_PATTERN.match(mobile_number):
        errors.append("Please enter a valid mobile number (7–20 digits/symbols).")
    if not EMAIL_PATTERN.match(email) or len(email) > 120:
        errors.append("Please enter a valid email address.")
    if len(reason) < 5 or len(reason) > 500:
        errors.append("Please describe the reason for visit (5–500 characters).")

    if errors:
        return jsonify({"status": "error", "message": " ".join(errors), "errors": errors}), 400

    try:
        with get_db_connection() as conn:
            dept = conn.execute("SELECT * FROM departments WHERE id = ?", (department_id,)).fetchone()
            if dept is None:
                return _api_error("Selected department does not exist.", 404)

            doc = conn.execute(
                "SELECT * FROM doctors WHERE id = ? AND department_id = ?",
                (doctor_id, department_id),
            ).fetchone()
            if doc is None:
                return _api_error("Selected doctor does not belong to the chosen department.", 400)

            duplicate = conn.execute(
                """
                SELECT id FROM appointments
                WHERE doctor_id = ? AND appointment_date = ? AND time_slot = ?
                  AND status NOT IN ('Rejected', 'Cancelled')
                """,
                (doctor_id, appt_date, time_slot),
            ).fetchone()
            if duplicate is not None:
                return _api_error(
                    f"{doc['name']} is already booked on {appt_date} at {time_slot}. Please pick another time slot.",
                    409,
                )

            now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
            appt_code = generate_appointment_code(appt_date)
            while conn.execute("SELECT 1 FROM appointments WHERE appointment_code = ?", (appt_code,)).fetchone():
                appt_code = generate_appointment_code(appt_date)

            cursor = conn.execute(
                """
                INSERT INTO appointments (
                    appointment_code, department_id, department_name, doctor_id, doctor_name,
                    appointment_date, time_slot, patient_name, mobile_number, email,
                    reason, consultation_fee, status, admin_notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', '', ?, ?)
                """,
                (
                    appt_code,
                    dept["id"],
                    dept["name"],
                    doc["id"],
                    doc["name"],
                    appt_date,
                    time_slot,
                    patient_name,
                    mobile_number,
                    email,
                    reason,
                    doc["consultation_fee"],
                    now_iso,
                    now_iso,
                ),
            )
            conn.commit()
            created = conn.execute(
                """
                SELECT a.*, d.floor_number, d.room_number, d.wing
                FROM appointments a
                JOIN departments d ON a.department_id = d.id
                WHERE a.id = ?
                """,
                (cursor.lastrowid,),
            ).fetchone()
            result = row_to_appointment(created)
            result["floor_label"] = "Ground Floor" if result["floor_number"] == 0 else f"Floor {result['floor_number']}"

        return jsonify({
            "status": "ok",
            "message": "Your appointment request has been submitted and is pending administrator review.",
            "appointment": result,
        }), 201
    except sqlite3.IntegrityError:
        return _api_error("This time slot was just booked by another visitor. Please choose a different slot.", 409)
    except Exception:
        app.logger.exception("Failed to create appointment")
        return _api_error("Could not submit your appointment request. Please try again.", 500)


@app.route("/api/appointments/status/<appointment_code>", methods=["GET"])
def api_check_appointment_status(appointment_code):
    """Look up a single appointment status by its unique reference code."""
    code = str(appointment_code or "").strip().upper()
    if not re.match(r"^APT-\d{8}-[A-Z0-9]{4,8}$", code):
        return _api_error("Invalid appointment ID format. Example: APT-20261230-A1B2.", 400)

    try:
        with get_db_connection() as conn:
            row = conn.execute(
                """
                SELECT a.id, a.appointment_code, a.department_name, a.doctor_name,
                       a.appointment_date, a.time_slot, a.patient_name, a.reason,
                       a.consultation_fee, a.status, a.admin_notes, a.created_at, a.updated_at,
                       d.floor_number, d.room_number, d.wing
                FROM appointments a
                JOIN departments d ON a.department_id = d.id
                WHERE UPPER(a.appointment_code) = ?
                """,
                (code,),
            ).fetchone()
        if row is None:
            return _api_error("No appointment found with that ID. Please double-check and try again.", 404)
        appt = row_to_appointment(row)
        appt["floor_label"] = "Ground Floor" if appt["floor_number"] == 0 else f"Floor {appt['floor_number']}"
        return jsonify({"status": "ok", "appointment": appt})
    except Exception:
        app.logger.exception("Failed to look up appointment status")
        return _api_error("Unable to check appointment status right now.", 500)


@app.route("/api/appointments/<appointment_code>/cancel", methods=["POST"])
def api_patient_cancel_appointment(appointment_code):
    """Allow a patient to cancel a Pending or Approved appointment by verifying email or mobile."""
    code = str(appointment_code or "").strip().upper()
    payload = request.get_json(silent=True) or {}
    contact_verify = str(payload.get("contact", "")).strip().lower()

    if not re.match(r"^APT-\d{8}-[A-Z0-9]{4,8}$", code):
        return _api_error("Invalid appointment ID format.", 400)
    if not contact_verify:
        return _api_error("Please enter the email address or mobile number used during booking.", 400)

    try:
        with get_db_connection() as conn:
            row = conn.execute("SELECT * FROM appointments WHERE UPPER(appointment_code) = ?", (code,)).fetchone()
            if row is None:
                return _api_error("Appointment not found.", 404)
            if row["status"] not in ("Pending", "Approved"):
                return _api_error(f"This appointment is already {row['status']} and cannot be cancelled.", 400)

            digits_verify = re.sub(r"\D", "", contact_verify)
            digits_saved = re.sub(r"\D", "", row["mobile_number"])
            email_match = row["email"].strip().lower() == contact_verify
            mobile_match = bool(digits_verify and len(digits_verify) >= 7 and digits_verify == digits_saved)
            if not (email_match or mobile_match):
                return _api_error("Verification failed. Email or mobile number did not match this booking.", 403)

            now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
            conn.execute(
                "UPDATE appointments SET status = 'Cancelled', updated_at = ? WHERE id = ?",
                (now_iso, row["id"]),
            )
            conn.commit()
        return jsonify({
            "status": "ok",
            "message": f"Appointment {code} has been cancelled.",
            "appointment_status": "Cancelled",
        })
    except Exception:
        app.logger.exception("Failed to cancel appointment")
        return _api_error("Could not cancel appointment.", 500)


# ---------------------------------------------------------------------------
# Admin Authentication APIs
# ---------------------------------------------------------------------------

@app.route("/api/admin/login", methods=["POST"])
@csrf_protected
def api_admin_login():
    """Authenticate an administrator using Werkzeug hashed passwords and Flask sessions."""
    payload = request.get_json(silent=True) or {}
    username = str(payload.get("username", "")).strip()
    password = str(payload.get("password", ""))

    if not username or not password:
        return _api_error("Username and password are required.", 400)

    try:
        with get_db_connection() as conn:
            row = conn.execute(
                "SELECT * FROM admins WHERE LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?)",
                (username, username),
            ).fetchone()
            if row is None or not check_password_hash(row["password_hash"], password):
                return _api_error("Invalid username or password.", 401)

            now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
            conn.execute("UPDATE admins SET last_login_at = ? WHERE id = ?", (now_iso, row["id"]))
            conn.commit()
            admin = row_to_admin(row)

        session.clear()
        session.permanent = True
        session["admin_id"] = admin["id"]
        session["csrf_token"] = secrets.token_urlsafe(32)
        return jsonify({
            "status": "ok",
            "message": "Signed in successfully.",
            "admin": admin,
            "redirect": url_for("admin_dashboard_page"),
        })
    except Exception:
        app.logger.exception("Admin login error")
        return _api_error("Unable to process login right now.", 500)


@app.route("/api/admin/logout", methods=["POST"])
@admin_required
@csrf_protected
def api_admin_logout():
    session.clear()
    return jsonify({"status": "ok", "message": "Signed out safely.", "redirect": url_for("admin_login_page")})


# ---------------------------------------------------------------------------
# Protected Admin Dashboard & Management APIs
# ---------------------------------------------------------------------------

@app.route("/api/admin/overview", methods=["GET"])
@admin_required
def api_admin_overview():
    """Return dashboard KPIs, status distribution, and recent appointments."""
    try:
        with get_db_connection() as conn:
            total_appts = conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
            pending_appts = conn.execute("SELECT COUNT(*) FROM appointments WHERE status = 'Pending'").fetchone()[0]
            approved_appts = conn.execute("SELECT COUNT(*) FROM appointments WHERE status = 'Approved'").fetchone()[0]
            completed_appts = conn.execute("SELECT COUNT(*) FROM appointments WHERE status = 'Completed'").fetchone()[0]
            rejected_appts = conn.execute("SELECT COUNT(*) FROM appointments WHERE status = 'Rejected'").fetchone()[0]
            cancelled_appts = conn.execute("SELECT COUNT(*) FROM appointments WHERE status = 'Cancelled'").fetchone()[0]
            total_doctors = conn.execute("SELECT COUNT(*) FROM doctors").fetchone()[0]
            total_departments = conn.execute("SELECT COUNT(*) FROM departments").fetchone()[0]
            total_fees = conn.execute("SELECT COUNT(*) FROM fees").fetchone()[0]
            registered_bookings = conn.execute(
                "SELECT COUNT(*) FROM appointments WHERE status NOT IN ('Rejected', 'Cancelled')"
            ).fetchone()[0]
            recent_rows = conn.execute(
                "SELECT * FROM appointments ORDER BY created_at DESC, id DESC LIMIT 6"
            ).fetchall()
        return jsonify({
            "status": "ok",
            "stats": {
                "total_appointments": total_appts,
                "pending_appointments": pending_appts,
                "approved_appointments": approved_appts,
                "completed_appointments": completed_appts,
                "rejected_appointments": rejected_appts,
                "cancelled_appointments": cancelled_appts,
                "total_doctors": total_doctors,
                "total_departments": total_departments,
                "total_fees": total_fees,
                "total_registered_bookings": registered_bookings,
            },
            "recent_appointments": [row_to_appointment(r) for r in recent_rows],
        })
    except Exception:
        app.logger.exception("Failed to load admin overview")
        return _api_error("Could not load dashboard metrics.", 500)


@app.route("/api/admin/appointments", methods=["GET"])
@admin_required
def api_admin_appointments():
    """List appointments with search, date, department, and status filters."""
    q = (request.args.get("q") or "").strip()
    date_filter = (request.args.get("date") or "").strip()
    dept_filter = (request.args.get("department") or "").strip()
    status_filter = (request.args.get("status") or "").strip()

    query = "SELECT * FROM appointments WHERE 1=1"
    params = []

    if q:
        like = f"%{q}%"
        query += (
            " AND (LOWER(appointment_code) LIKE LOWER(?) OR LOWER(patient_name) LIKE LOWER(?) "
            "OR LOWER(mobile_number) LIKE LOWER(?) OR LOWER(email) LIKE LOWER(?) "
            "OR LOWER(doctor_name) LIKE LOWER(?) OR LOWER(department_name) LIKE LOWER(?))"
        )
        params.extend([like] * 6)

    if date_filter:
        if not DATE_PATTERN.match(date_filter):
            return _api_error("Invalid date filter format.", 400)
        query += " AND appointment_date = ?"
        params.append(date_filter)

    if dept_filter and dept_filter.lower() != "all":
        query += " AND LOWER(department_name) = LOWER(?)"
        params.append(dept_filter)

    if status_filter and status_filter.lower() != "all":
        if status_filter not in APPOINTMENT_STATUSES:
            return _api_error("Invalid status filter.", 400)
        query += " AND status = ?"
        params.append(status_filter)

    query += " ORDER BY appointment_date DESC, created_at DESC, id DESC"

    try:
        with get_db_connection() as conn:
            rows = conn.execute(query, params).fetchall()
        appointments = [row_to_appointment(r) for r in rows]
        return jsonify({"status": "ok", "count": len(appointments), "appointments": appointments})
    except Exception:
        app.logger.exception("Failed to list appointments")
        return _api_error("Could not load appointments.", 500)


@app.route("/api/admin/appointments/<int:appointment_id>/status", methods=["PATCH"])
@admin_required
@csrf_protected
def api_admin_update_appointment_status(appointment_id):
    """Update an appointment's status and optional admin notes."""
    payload = request.get_json(silent=True) or {}
    new_status = str(payload.get("status", "")).strip()
    admin_notes = payload.get("admin_notes")

    if new_status not in APPOINTMENT_STATUSES:
        return _api_error(f"Status must be one of: {', '.join(APPOINTMENT_STATUSES)}.", 400)

    try:
        with get_db_connection() as conn:
            existing = conn.execute("SELECT * FROM appointments WHERE id = ?", (appointment_id,)).fetchone()
            if existing is None:
                return _api_error("Appointment not found.", 404)

            if new_status not in ("Rejected", "Cancelled") and existing["status"] in ("Rejected", "Cancelled"):
                conflict = conn.execute(
                    """
                    SELECT 1 FROM appointments
                    WHERE doctor_id = ? AND appointment_date = ? AND time_slot = ?
                      AND status NOT IN ('Rejected', 'Cancelled') AND id != ?
                    """,
                    (existing["doctor_id"], existing["appointment_date"], existing["time_slot"], appointment_id),
                ).fetchone()
                if conflict:
                    return _api_error("Cannot reactivate this appointment because the slot is already booked by another patient.", 409)

            notes_value = existing["admin_notes"] if admin_notes is None else str(admin_notes).strip()[:300]
            now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
            conn.execute(
                "UPDATE appointments SET status = ?, admin_notes = ?, updated_at = ? WHERE id = ?",
                (new_status, notes_value, now_iso, appointment_id),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM appointments WHERE id = ?", (appointment_id,)).fetchone()
        return jsonify({
            "status": "ok",
            "message": f"Appointment {updated['appointment_code']} updated to {new_status}.",
            "appointment": row_to_appointment(updated),
        })
    except sqlite3.IntegrityError:
        return _api_error("Slot conflict: another active booking exists for this doctor, date, and time.", 409)
    except Exception:
        app.logger.exception("Failed to update appointment status")
        return _api_error("Could not update appointment.", 500)


# --- Admin Doctor Management ---

def _validate_doctor_payload(payload, is_create=True):
    name = str(payload.get("name", "")).strip()
    qualification = str(payload.get("qualification", "")).strip()
    specialization = str(payload.get("specialization", "")).strip()
    department_id = _safe_int(payload.get("department_id"))
    available_days = str(payload.get("available_days", "")).strip()
    opd_timings = str(payload.get("opd_timings", "")).strip()
    consultation_fee = _safe_int(payload.get("consultation_fee"))
    room_number = str(payload.get("room_number", "")).strip()
    floor_number = _safe_int(payload.get("floor_number"))
    availability_status = str(payload.get("availability_status", "Available Today")).strip()
    experience_years = _safe_int(payload.get("experience_years"))
    languages = str(payload.get("languages", "English, Hindi")).strip() or "English, Hindi"

    errors = []
    if len(name) < 3 or len(name) > 80:
        errors.append("Doctor name must be 3–80 characters.")
    if len(qualification) < 2 or len(qualification) > 100:
        errors.append("Qualification is required.")
    if len(specialization) < 2 or len(specialization) > 100:
        errors.append("Specialization is required.")
    if not department_id:
        errors.append("Please choose a department.")
    if not available_days:
        errors.append("Available days are required.")
    if not opd_timings:
        errors.append("OPD timings are required.")
    if consultation_fee is None or consultation_fee < 0 or consultation_fee > 50000:
        errors.append("Consultation fee must be a valid amount between 0 and 50000.")
    if not room_number or len(room_number) > 20:
        errors.append("Room number is required.")
    if floor_number is None or floor_number < 0 or floor_number > 4:
        errors.append("Floor number must be between 0 and 4.")
    if availability_status not in DOCTOR_STATUSES:
        errors.append(f"Availability status must be one of: {', '.join(DOCTOR_STATUSES)}.")
    if experience_years is None or experience_years < 0 or experience_years > 60:
        errors.append("Experience years must be between 0 and 60.")

    if errors:
        return None, errors
    return {
        "name": name,
        "qualification": qualification,
        "specialization": specialization,
        "department_id": department_id,
        "available_days": available_days,
        "opd_timings": opd_timings,
        "consultation_fee": consultation_fee,
        "room_number": room_number,
        "floor_number": floor_number,
        "availability_status": availability_status,
        "experience_years": experience_years,
        "languages": languages,
    }, []


@app.route("/api/admin/doctors", methods=["POST"])
@admin_required
@csrf_protected
def api_admin_add_doctor():
    payload = request.get_json(silent=True) or {}
    data, errors = _validate_doctor_payload(payload)
    if errors:
        return jsonify({"status": "error", "message": " ".join(errors), "errors": errors}), 400

    try:
        with get_db_connection() as conn:
            dept = conn.execute("SELECT id, name FROM departments WHERE id = ?", (data["department_id"],)).fetchone()
            if dept is None:
                return _api_error("Department not found.", 404)
            color = AVATAR_COLORS[conn.execute("SELECT COUNT(*) FROM doctors").fetchone()[0] % len(AVATAR_COLORS)]
            initials = _compute_initials(data["name"])
            cursor = conn.execute(
                """
                INSERT INTO doctors (
                    name, qualification, specialization, department_id, department_name,
                    available_days, opd_timings, consultation_fee, room_number, floor_number,
                    availability_status, experience_years, languages, initials, avatar_color
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["name"], data["qualification"], data["specialization"],
                    dept["id"], dept["name"], data["available_days"], data["opd_timings"],
                    data["consultation_fee"], data["room_number"], data["floor_number"],
                    data["availability_status"], data["experience_years"], data["languages"],
                    initials, color,
                ),
            )
            conn.commit()
            created = conn.execute("SELECT * FROM doctors WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return jsonify({"status": "ok", "message": f"{data['name']} added successfully.", "doctor": row_to_doctor(created)}), 201
    except sqlite3.IntegrityError:
        return _api_error("A doctor with that name already exists.", 409)
    except Exception:
        app.logger.exception("Failed to add doctor")
        return _api_error("Could not add doctor.", 500)


@app.route("/api/admin/doctors/<int:doctor_id>", methods=["PUT"])
@admin_required
@csrf_protected
def api_admin_edit_doctor(doctor_id):
    payload = request.get_json(silent=True) or {}
    data, errors = _validate_doctor_payload(payload, is_create=False)
    if errors:
        return jsonify({"status": "error", "message": " ".join(errors), "errors": errors}), 400

    try:
        with get_db_connection() as conn:
            existing = conn.execute("SELECT * FROM doctors WHERE id = ?", (doctor_id,)).fetchone()
            if existing is None:
                return _api_error("Doctor not found.", 404)
            dept = conn.execute("SELECT id, name FROM departments WHERE id = ?", (data["department_id"],)).fetchone()
            if dept is None:
                return _api_error("Department not found.", 404)
            initials = _compute_initials(data["name"])
            conn.execute(
                """
                UPDATE doctors SET
                    name = ?, qualification = ?, specialization = ?,
                    department_id = ?, department_name = ?, available_days = ?,
                    opd_timings = ?, consultation_fee = ?, room_number = ?,
                    floor_number = ?, availability_status = ?, experience_years = ?,
                    languages = ?, initials = ?
                WHERE id = ?
                """,
                (
                    data["name"], data["qualification"], data["specialization"],
                    dept["id"], dept["name"], data["available_days"],
                    data["opd_timings"], data["consultation_fee"], data["room_number"],
                    data["floor_number"], data["availability_status"], data["experience_years"],
                    data["languages"], initials, doctor_id,
                ),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM doctors WHERE id = ?", (doctor_id,)).fetchone()
        return jsonify({"status": "ok", "message": f"{data['name']} updated.", "doctor": row_to_doctor(updated)})
    except sqlite3.IntegrityError:
        return _api_error("Another doctor already uses that name.", 409)
    except Exception:
        app.logger.exception("Failed to update doctor")
        return _api_error("Could not update doctor.", 500)


@app.route("/api/admin/doctors/<int:doctor_id>/availability", methods=["PATCH"])
@admin_required
@csrf_protected
def api_admin_update_doctor_availability(doctor_id):
    payload = request.get_json(silent=True) or {}
    new_status = str(payload.get("availability_status", "")).strip()
    if new_status not in DOCTOR_STATUSES:
        return _api_error(f"Availability must be one of: {', '.join(DOCTOR_STATUSES)}.", 400)
    try:
        with get_db_connection() as conn:
            row = conn.execute("SELECT id, name FROM doctors WHERE id = ?", (doctor_id,)).fetchone()
            if row is None:
                return _api_error("Doctor not found.", 404)
            conn.execute("UPDATE doctors SET availability_status = ? WHERE id = ?", (new_status, doctor_id))
            conn.commit()
        return jsonify({"status": "ok", "message": f"{row['name']} status set to {new_status}."})
    except Exception:
        app.logger.exception("Failed to update doctor availability")
        return _api_error("Could not update availability.", 500)


@app.route("/api/admin/doctors/<int:doctor_id>", methods=["DELETE"])
@admin_required
@csrf_protected
def api_admin_delete_doctor(doctor_id):
    try:
        with get_db_connection() as conn:
            row = conn.execute("SELECT id, name FROM doctors WHERE id = ?", (doctor_id,)).fetchone()
            if row is None:
                return _api_error("Doctor not found.", 404)
            appt_count = conn.execute("SELECT COUNT(*) FROM appointments WHERE doctor_id = ?", (doctor_id,)).fetchone()[0]
            if appt_count > 0:
                return _api_error(
                    f"Cannot delete {row['name']} because {appt_count} appointment record(s) reference this doctor.",
                    409,
                )
            conn.execute("DELETE FROM doctors WHERE id = ?", (doctor_id,))
            conn.commit()
        return jsonify({"status": "ok", "message": f"{row['name']} removed."})
    except Exception:
        app.logger.exception("Failed to delete doctor")
        return _api_error("Could not delete doctor.", 500)


# --- Admin Department Management ---

def _validate_department_payload(payload):
    name = str(payload.get("name", "")).strip()
    floor_number = _safe_int(payload.get("floor_number"))
    room_number = str(payload.get("room_number", "")).strip()
    wing = str(payload.get("wing", "Main Wing")).strip() or "Main Wing"
    consultation_fee = _safe_int(payload.get("consultation_fee"))
    opd_timings = str(payload.get("opd_timings", "")).strip()
    available_days = str(payload.get("available_days", "Mon – Sat")).strip() or "Mon – Sat"
    primary_doctor = str(payload.get("primary_doctor", "")).strip() or "To Be Assigned"
    description = str(payload.get("description", "")).strip()
    icon = str(payload.get("icon", "bi-hospital")).strip() or "bi-hospital"
    phone_ext = str(payload.get("phone_ext", "Ext. 100")).strip() or "Ext. 100"
    services_raw = payload.get("services", [])
    if isinstance(services_raw, str):
        services = [s.strip() for s in services_raw.split(",") if s.strip()]
    elif isinstance(services_raw, list):
        services = [str(s).strip() for s in services_raw if str(s).strip()]
    else:
        services = []

    if not re.match(r"^bi-[a-z0-9-]+$", icon):
        icon = "bi-hospital"

    errors = []
    if len(name) < 2 or len(name) > 80:
        errors.append("Department name must be 2–80 characters.")
    if floor_number is None or floor_number < 0 or floor_number > 4:
        errors.append("Floor number must be between 0 and 4.")
    if not room_number or len(room_number) > 20:
        errors.append("Room number is required.")
    if consultation_fee is None or consultation_fee < 0 or consultation_fee > 50000:
        errors.append("Consultation fee must be a valid amount between 0 and 50000.")
    if not opd_timings:
        errors.append("OPD timings are required.")
    if len(description) < 10 or len(description) > 400:
        errors.append("Description must be between 10 and 400 characters.")

    if errors:
        return None, errors
    return {
        "name": name,
        "slug": _slugify(name),
        "floor_number": floor_number,
        "room_number": room_number,
        "wing": wing,
        "consultation_fee": consultation_fee,
        "opd_timings": opd_timings,
        "available_days": available_days,
        "primary_doctor": primary_doctor,
        "description": description,
        "icon": icon,
        "services_json": json.dumps(services or [f"{name} Consultation"]),
        "phone_ext": phone_ext,
    }, []


@app.route("/api/admin/departments", methods=["POST"])
@admin_required
@csrf_protected
def api_admin_add_department():
    payload = request.get_json(silent=True) or {}
    data, errors = _validate_department_payload(payload)
    if errors:
        return jsonify({"status": "error", "message": " ".join(errors), "errors": errors}), 400

    try:
        with get_db_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO departments (
                    name, slug, floor_number, room_number, wing, consultation_fee,
                    opd_timings, available_days, primary_doctor, description,
                    icon, services_json, phone_ext, is_emergency
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    data["name"], data["slug"], data["floor_number"], data["room_number"],
                    data["wing"], data["consultation_fee"], data["opd_timings"],
                    data["available_days"], data["primary_doctor"], data["description"],
                    data["icon"], data["services_json"], data["phone_ext"],
                ),
            )
            conn.commit()
            created = conn.execute("SELECT * FROM departments WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return jsonify({"status": "ok", "message": f"{data['name']} department added.", "department": row_to_department(created)}), 201
    except sqlite3.IntegrityError:
        return _api_error("A department with that name already exists.", 409)
    except Exception:
        app.logger.exception("Failed to add department")
        return _api_error("Could not add department.", 500)


@app.route("/api/admin/departments/<int:dept_id>", methods=["PUT"])
@admin_required
@csrf_protected
def api_admin_edit_department(dept_id):
    payload = request.get_json(silent=True) or {}
    data, errors = _validate_department_payload(payload)
    if errors:
        return jsonify({"status": "error", "message": " ".join(errors), "errors": errors}), 400

    try:
        with get_db_connection() as conn:
            existing = conn.execute("SELECT id FROM departments WHERE id = ?", (dept_id,)).fetchone()
            if existing is None:
                return _api_error("Department not found.", 404)
            conn.execute(
                """
                UPDATE departments SET
                    name = ?, slug = ?, floor_number = ?, room_number = ?, wing = ?,
                    consultation_fee = ?, opd_timings = ?, available_days = ?,
                    primary_doctor = ?, description = ?, icon = ?, services_json = ?,
                    phone_ext = ?
                WHERE id = ?
                """,
                (
                    data["name"], data["slug"], data["floor_number"], data["room_number"],
                    data["wing"], data["consultation_fee"], data["opd_timings"],
                    data["available_days"], data["primary_doctor"], data["description"],
                    data["icon"], data["services_json"], data["phone_ext"], dept_id,
                ),
            )
            # Keep denormalized department name in sync on doctors table
            conn.execute("UPDATE doctors SET department_name = ? WHERE department_id = ?", (data["name"], dept_id))
            conn.commit()
            updated = conn.execute("SELECT * FROM departments WHERE id = ?", (dept_id,)).fetchone()
        return jsonify({"status": "ok", "message": f"{data['name']} updated.", "department": row_to_department(updated)})
    except sqlite3.IntegrityError:
        return _api_error("Another department already uses that name.", 409)
    except Exception:
        app.logger.exception("Failed to update department")
        return _api_error("Could not update department.", 500)


@app.route("/api/admin/departments/<int:dept_id>", methods=["DELETE"])
@admin_required
@csrf_protected
def api_admin_delete_department(dept_id):
    try:
        with get_db_connection() as conn:
            row = conn.execute("SELECT id, name FROM departments WHERE id = ?", (dept_id,)).fetchone()
            if row is None:
                return _api_error("Department not found.", 404)
            doc_count = conn.execute("SELECT COUNT(*) FROM doctors WHERE department_id = ?", (dept_id,)).fetchone()[0]
            if doc_count > 0:
                return _api_error(
                    f"Cannot delete {row['name']} because {doc_count} doctor(s) are assigned to it. Reassign or remove them first.",
                    409,
                )
            appt_count = conn.execute("SELECT COUNT(*) FROM appointments WHERE department_id = ?", (dept_id,)).fetchone()[0]
            if appt_count > 0:
                return _api_error(
                    f"Cannot delete {row['name']} because {appt_count} appointment record(s) reference it.",
                    409,
                )
            conn.execute("DELETE FROM departments WHERE id = ?", (dept_id,))
            conn.commit()
        return jsonify({"status": "ok", "message": f"{row['name']} removed."})
    except Exception:
        app.logger.exception("Failed to delete department")
        return _api_error("Could not delete department.", 500)


# --- Admin Fee Schedule Management ---

def _validate_fee_payload(payload):
    name = str(payload.get("name", "")).strip()
    category = str(payload.get("category", "")).strip()
    price = _safe_int(payload.get("price"))
    unit = str(payload.get("unit", "per visit")).strip() or "per visit"
    department_name = str(payload.get("department_name", "General Medicine")).strip() or "General Medicine"
    floor_number = _safe_int(payload.get("floor_number"))
    description = str(payload.get("description", "")).strip()
    prep_note = str(payload.get("prep_note", "Ask at reception for details.")).strip() or "Ask at reception for details."
    is_featured = 1 if payload.get("is_featured") else 0

    errors = []
    if len(name) < 2 or len(name) > 100:
        errors.append("Service name must be 2–100 characters.")
    if len(category) < 2 or len(category) > 60:
        errors.append("Category is required.")
    if price is None or price < 0 or price > 500000:
        errors.append("Fee price must be a valid amount.")
    if floor_number is None or floor_number < 0 or floor_number > 4:
        errors.append("Floor number must be between 0 and 4.")
    if len(description) < 5 or len(description) > 300:
        errors.append("Description must be 5–300 characters.")

    if errors:
        return None, errors
    return {
        "name": name,
        "category": category,
        "price": price,
        "unit": unit,
        "department_name": department_name,
        "floor_number": floor_number,
        "description": description,
        "prep_note": prep_note,
        "is_featured": is_featured,
    }, []


@app.route("/api/admin/fees", methods=["POST"])
@admin_required
@csrf_protected
def api_admin_add_fee():
    payload = request.get_json(silent=True) or {}
    data, errors = _validate_fee_payload(payload)
    if errors:
        return jsonify({"status": "error", "message": " ".join(errors), "errors": errors}), 400

    try:
        with get_db_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO fees (
                    name, category, price, unit, department_name, floor_number,
                    description, prep_note, is_featured
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["name"], data["category"], data["price"], data["unit"],
                    data["department_name"], data["floor_number"], data["description"],
                    data["prep_note"], data["is_featured"],
                ),
            )
            conn.commit()
            created = conn.execute("SELECT * FROM fees WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return jsonify({"status": "ok", "message": f"{data['name']} added to fee schedule.", "fee": row_to_fee(created)}), 201
    except sqlite3.IntegrityError:
        return _api_error("A service with that name already exists.", 409)
    except Exception:
        app.logger.exception("Failed to add fee")
        return _api_error("Could not add service fee.", 500)


@app.route("/api/admin/fees/<int:fee_id>", methods=["PUT"])
@admin_required
@csrf_protected
def api_admin_edit_fee(fee_id):
    payload = request.get_json(silent=True) or {}
    data, errors = _validate_fee_payload(payload)
    if errors:
        return jsonify({"status": "error", "message": " ".join(errors), "errors": errors}), 400

    try:
        with get_db_connection() as conn:
            existing = conn.execute("SELECT id FROM fees WHERE id = ?", (fee_id,)).fetchone()
            if existing is None:
                return _api_error("Fee item not found.", 404)
            conn.execute(
                """
                UPDATE fees SET
                    name = ?, category = ?, price = ?, unit = ?, department_name = ?,
                    floor_number = ?, description = ?, prep_note = ?, is_featured = ?
                WHERE id = ?
                """,
                (
                    data["name"], data["category"], data["price"], data["unit"],
                    data["department_name"], data["floor_number"], data["description"],
                    data["prep_note"], data["is_featured"], fee_id,
                ),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM fees WHERE id = ?", (fee_id,)).fetchone()
        return jsonify({"status": "ok", "message": f"{data['name']} updated.", "fee": row_to_fee(updated)})
    except sqlite3.IntegrityError:
        return _api_error("Another service already uses that name.", 409)
    except Exception:
        app.logger.exception("Failed to update fee")
        return _api_error("Could not update service fee.", 500)


@app.route("/api/admin/fees/<int:fee_id>", methods=["DELETE"])
@admin_required
@csrf_protected
def api_admin_delete_fee(fee_id):
    try:
        with get_db_connection() as conn:
            row = conn.execute("SELECT id, name FROM fees WHERE id = ?", (fee_id,)).fetchone()
            if row is None:
                return _api_error("Fee item not found.", 404)
            conn.execute("DELETE FROM fees WHERE id = ?", (fee_id,))
            conn.commit()
        return jsonify({"status": "ok", "message": f"{row['name']} deleted."})
    except Exception:
        app.logger.exception("Failed to delete fee")
        return _api_error("Could not delete service fee.", 500)


# ---------------------------------------------------------------------------
# Error Handlers
# ---------------------------------------------------------------------------

@app.errorhandler(404)
def handle_not_found(error):
    if request.path.startswith("/api/"):
        return _api_error("API endpoint not found.", 404)
    return render_template("index.html", active_page="home", page_notice="The page you looked for wasn't found, so we brought you back to the MediGuide home page."), 404


@app.errorhandler(500)
def handle_server_error(error):
    if request.path.startswith("/api/"):
        return _api_error("An unexpected internal error occurred.", 500)
    return render_template("index.html", active_page="home", page_notice="Something went wrong loading that page. Please try again."), 500


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
