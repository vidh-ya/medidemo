# MediGuide – Smart Hospital Information & Navigation System

A full-stack college mini project built with **HTML5, CSS3, JavaScript, Bootstrap 5, Python Flask, and SQLite**. MediGuide helps patients and visitors locate departments, floor & room numbers, doctors, facilities, sample fees, **book appointments online**, track appointment status, and manage operations through a **secure Admin Dashboard**.

> **Disclaimer:** All hospital details, doctor profiles, schedules, consultation fees, contact numbers, and appointment records in MediGuide are **fictional demonstration data** created solely for educational purposes.

---

## Features

### Public Patient Portal
- **Home Page (`/`)**: Welcome hero banner, **live department search**, quick appointment CTAs, dynamic database counts, quick access cards, floor-at-a-glance stack, featured departments, and emergency banner.
- **Department Directory (`/departments`)**: All 10 required departments (*General Medicine, Cardiology, Neurology, Orthopaedics, Dermatology, Paediatrics, Gynaecology, Dental, Ophthalmology, ENT*) with search, floor filters, and **Department Details Modal** (with direct *Book Appointment* link).
- **Interactive Floor Directory (`/floors`)**: Visual floor selector (`G` Ground through `4` Fourth Floor) showing wings, rooms, lifts, quick room jump search, diagnostics (`Laboratory`, `X-Ray`, `CT Scan`, `MRI`), and ground essentials (`Reception`, `Emergency`, `Pharmacy`, `Billing`).
- **Doctor Directory (`/doctors`)**: Search and filter doctors by name, specialization, department, and availability status — with direct *Book* button per doctor.
- **Budget & Fees Page (`/budget`)**: Fictional sample pricing in INR (`₹`) with interactive **Budget Calculator**, quick visit presets, contingency buffer, and print view.
- **Facilities Page (`/facilities`)**: All 9 required hospital facilities with category filters and search.
- **Contact & Emergency Page (`/contact`)**: Fictional address, phone, email, working hours, stylized campus arrival map, and validated demo inquiry form persisted in SQLite.
- **Online Appointment Booking (`/appointments`)**:
  - Choose department, available doctor, date (up to 90 days ahead), and live time slot.
  - Prevents duplicate active bookings for the same doctor, date, and time slot (enforced by both API logic and a SQLite partial unique index).
  - Generates a unique Appointment ID (`APT-YYYYMMDD-XXXX`) with printable confirmation slip and one-click ID copy.
  - **Check Status Tab (`/appointments#status`)**: Track status (`Pending`, `Approved`, `Rejected`, `Completed`, `Cancelled`), view hospital remarks, or self-cancel a `Pending`/`Approved` booking after verifying matching email or mobile number.

### Secure Admin Portal
- **Admin Login (`/admin/login`)**: Werkzeug password hashing, Flask session cookies (`HttpOnly`, `SameSite=Lax`), CSRF protection (`X-CSRF-Token`), and `@admin_required` route guards.
- **Admin Dashboard (`/admin`)**: Responsive sidebar healthcare dashboard with:
  - **Overview**: Total appointments, Pending, Approved, Total doctors, Total departments, Registered active bookings, recent requests, and status progress bars.
  - **Appointment Management**: Search, filter by date/department/status, Approve, Reject, Mark Completed, Cancel, and add patient-visible remarks.
  - **Doctor Management**: Add, edit, delete, quick-update availability status, and manage consultation fees.
  - **Department Management**: Add, edit, delete departments, update floor/room numbers, OPD timings, and primary doctors.
  - **Fee Management**: Add, edit, and delete sample service fees.

---

## REST API Endpoints

### Public APIs
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Database status & record counts |
| `GET` | `/api/departments` | List/filter departments (`?floor=`, `?q=`) |
| `GET` | `/api/departments/<id>` | Department details + assigned doctors |
| `GET` | `/api/departments/search` | Search departments by name, doctor, room, service, or floor |
| `GET` | `/api/doctors` | List/filter doctors (`?q=`, `?department=`, `?status=`) |
| `GET` | `/api/floors` | Floor-wise directory with zones, departments & facilities |
| `GET` | `/api/facilities` | List/filter facilities (`?category=`, `?q=`) |
| `GET` | `/api/fees` | Sample consultation, lab, imaging & therapy fees |
| `POST` | `/api/contact` | Save validated demo inquiry |
| `GET` | `/api/appointments/slots` | Live slot availability (`?doctor_id=`, `?date=`) |
| `POST` | `/api/appointments` | Create booking with duplicate protection |
| `GET` | `/api/appointments/status/<code>` | Check appointment status by unique ID |
| `POST` | `/api/appointments/<code>/cancel` | Patient self-cancellation (contact verification) |

### Admin Auth & Protected Management APIs
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/admin/login` | Authenticate admin session (CSRF protected) |
| `POST` | `/api/admin/logout` | Sign out admin session |
| `GET` | `/api/admin/overview` | Dashboard KPI counts & recent bookings |
| `GET` | `/api/admin/appointments` | Search/filter all appointments |
| `PATCH` | `/api/admin/appointments/<id>/status` | Approve/reject/complete/cancel & add remarks |
| `POST` / `PUT` / `DELETE` | `/api/admin/doctors` (`/<id>`) | Doctor CRUD |
| `PATCH` | `/api/admin/doctors/<id>/availability` | Quick update availability status |
| `POST` / `PUT` / `DELETE` | `/api/admin/departments` (`/<id>`) | Department CRUD |
| `POST` / `PUT` / `DELETE` | `/api/admin/fees` (`/<id>`) | Fee schedule CRUD |

---

## Database Schema (SQLite – Auto-Initialized)

`database/mediguide.db` automatically creates and manages:
- `floors`
- `departments`
- `doctors`
- `facilities`
- `fees`
- `inquiries`
- `admins` *(salted Werkzeug password hashes only)*
- `appointments` *(with partial unique index preventing duplicate active bookings per doctor/date/slot)*

---

## Setup & Run Instructions

1. **Open a terminal inside the project folder:**
   ```powershell
   cd c:\Users\USER\OneDrive\Desktop\MediGuide
   ```

2. **(Optional) Create & activate a virtual environment:**
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

3. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

4. **(Recommended) Configure your own secret key and admin account:**
   ```powershell
   # Optional environment variables before first startup
   $env:MEDIGUIDE_SECRET_KEY = "replace-with-a-long-random-secret"
   $env:MEDIGUIDE_ADMIN_USERNAME = "admin"
   $env:MEDIGUIDE_ADMIN_PASSWORD = "ChooseAStrongPassword!"
   ```
   Or create/update an admin account interactively at any time:
   ```powershell
   flask --app app create-admin
   ```

5. **Run the Flask application:**
   ```powershell
   python app.py
   ```

6. **Open in your browser:**
   - Patient Portal: `http://127.0.0.1:5000`
   - Online Appointments: `http://127.0.0.1:5000/appointments`
   - Admin Login: `http://127.0.0.1:5000/admin/login`

---

## Security Notes

- `instance/secret_key` is auto-generated locally on first run when `MEDIGUIDE_SECRET_KEY` is not set and is excluded via `.gitignore`.
- Passwords are never stored in plaintext and are never returned in API responses or HTML templates.
- All SQLite operations use parameterized queries (`?` placeholders) to prevent SQL injection.
- All admin mutations require both an authenticated Flask session and a matching `X-CSRF-Token` header.
