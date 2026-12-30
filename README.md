# MediGuide – Smart Hospital Information & Navigation System

A full-stack college mini project built with **HTML5, CSS3, JavaScript, Bootstrap 5, Python Flask, and SQLite**. MediGuide helps patients and visitors quickly locate hospital departments, floor & room numbers, doctors, facilities, sample fees, and emergency contact information.

> **Disclaimer:** All hospital details, doctor profiles, schedules, consultation fees, and contact numbers in MediGuide are **fictional demonstration data** created solely for educational purposes.

---

## Features

- **Home Page (`/`)**: Welcome hero banner, **live department search** powered by `/api/departments/search`, dynamic database counts, quick access cards, floor-at-a-glance stack, featured departments, and emergency call banner.
- **Department Directory (`/departments`)**: All 10 required departments (*General Medicine, Cardiology, Neurology, Orthopaedics, Dermatology, Paediatrics, Gynaecology, Dental, Ophthalmology, ENT*) with search, floor filters, and a rich **Department Details Modal**.
- **Interactive Floor Directory (`/floors`)**: Visual floor selector from **Fourth Floor (4)** down to **Ground Floor (G)** showing rooms, wings, lifts, quick-jump room search, diagnostic zones (`Laboratory`, `X-Ray`, `CT Scan`, `MRI`), and ground-floor essentials (`Reception`, `Emergency`, `Pharmacy`, `Billing`).
- **Doctor Directory (`/doctors`)**: Search and filter 15 fictional demo doctors by name, specialization, department, and availability status.
- **Budget & Fees Page (`/budget`)**: Transparent sample pricing in INR (`₹`) covering general & specialist consultations, blood tests, X-Ray, ECG, physiotherapy, CT, and MRI — with an interactive **Budget Calculator**, quick visit presets, contingency buffer, and print support.
- **Facilities Page (`/facilities`)**: All 9 required hospital facilities (*Emergency services, Pharmacy, Laboratory, X-Ray and scanning, Wheelchair accessibility, Parking, Cafeteria, Ambulance, Waiting lounge*) with category filters and search.
- **Contact & Emergency Page (`/contact`)**: Fictional hospital address, phone, email, working hours, stylized campus arrival map, and a validated **Demo Inquiry Form** persisted in SQLite (`POST /api/contact`).

---

## REST API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Database status & record counts |
| `GET` | `/api/departments` | List all departments (supports `?floor=` and `?q=`) |
| `GET` | `/api/departments/<id>` | Single department details + assigned doctors |
| `GET` | `/api/departments/search` | Search departments by name, doctor, room, service, or floor |
| `GET` | `/api/doctors` | List/filter doctors (`?q=`, `?department=`, `?status=`) |
| `GET` | `/api/floors` | Floor-wise directory with zones, departments & facilities |
| `GET` | `/api/facilities` | List/filter hospital facilities (`?category=`, `?q=`) |
| `GET` | `/api/fees` | Sample consultation, lab, imaging & therapy fees |
| `POST` | `/api/contact` | Validate and store a fictional visitor inquiry |

---

## Folder Structure

```text
MediGuide/
├── app.py
├── requirements.txt
├── README.md
├── database/
│   ├── __init__.py
│   ├── db.py
│   └── mediguide.db        # Auto-created on startup
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── departments.html
│   ├── floors.html
│   ├── doctors.html
│   ├── budget.html
│   ├── facilities.html
│   └── contact.html
└── static/
    ├── css/
    │   └── style.css
    ├── js/
    │   └── script.js
    └── images/
        ├── logo.svg
        ├── campus-map.svg
        ├── hero-hospital.jpg
        └── hospital-facilities.jpg
```

---

## Setup & Run Instructions

1. **Open a terminal inside the project folder:**
   ```bash
   cd MediGuide
   ```

2. **(Optional but recommended) Create & activate a virtual environment:**
   - **Windows (PowerShell):**
     ```powershell
     python -m venv .venv
     .venv\Scripts\Activate.ps1
     ```
   - **macOS / Linux:**
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Run the Flask application:**
   ```bash
   python app.py
   ```
   The SQLite database (`database/mediguide.db`) is created and seeded automatically on the first run.

5. **Open in your browser:**
   Navigate to `http://127.0.0.1:5000`
