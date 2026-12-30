"""
MediGuide – Smart Hospital Information & Navigation System
Flask Backend Application

Note: All hospital details, doctors, timings, and fees are fictional demonstration data
created strictly for a college mini project.
"""

import os
import re
from flask import Flask, jsonify, render_template, request

from database.db import (
    DB_PATH,
    get_db_connection,
    init_db,
    row_to_department,
    row_to_doctor,
    row_to_facility,
    row_to_fee,
    row_to_floor,
    save_inquiry,
)

app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False

# Initialize SQLite database automatically on startup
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


@app.context_processor
def inject_hospital_info():
    """Make fictional hospital metadata available to every Jinja template."""
    return {"hospital": DEMO_HOSPITAL_INFO}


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
