"""
MediGuide - SQLite Database Layer
Automatically creates schema and seeds realistic fictional demonstration data.
All doctors, fees, timings, and contact details are purely fictional for a college mini project.
"""

import json
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mediguide.db")


def get_db_connection():
    """Return a SQLite connection configured with dictionary-like Row access."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _create_tables(conn):
    """Create database tables if they do not already exist."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS floors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            floor_number INTEGER NOT NULL UNIQUE,
            floor_code TEXT NOT NULL,
            name TEXT NOT NULL,
            subtitle TEXT NOT NULL,
            description TEXT NOT NULL,
            color_accent TEXT NOT NULL,
            key_landmark TEXT NOT NULL,
            elevator_info TEXT NOT NULL,
            zones_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS departments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            slug TEXT NOT NULL UNIQUE,
            floor_number INTEGER NOT NULL,
            room_number TEXT NOT NULL,
            wing TEXT NOT NULL,
            consultation_fee INTEGER NOT NULL,
            opd_timings TEXT NOT NULL,
            available_days TEXT NOT NULL,
            primary_doctor TEXT NOT NULL,
            description TEXT NOT NULL,
            icon TEXT NOT NULL,
            services_json TEXT NOT NULL,
            phone_ext TEXT NOT NULL,
            is_emergency INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (floor_number) REFERENCES floors (floor_number)
        );

        CREATE TABLE IF NOT EXISTS doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            qualification TEXT NOT NULL,
            specialization TEXT NOT NULL,
            department_id INTEGER NOT NULL,
            department_name TEXT NOT NULL,
            available_days TEXT NOT NULL,
            opd_timings TEXT NOT NULL,
            consultation_fee INTEGER NOT NULL,
            room_number TEXT NOT NULL,
            floor_number INTEGER NOT NULL,
            availability_status TEXT NOT NULL,
            experience_years INTEGER NOT NULL,
            languages TEXT NOT NULL,
            initials TEXT NOT NULL,
            avatar_color TEXT NOT NULL,
            FOREIGN KEY (department_id) REFERENCES departments (id)
        );

        CREATE TABLE IF NOT EXISTS facilities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            category TEXT NOT NULL,
            floor_number INTEGER,
            location_detail TEXT NOT NULL,
            timings TEXT NOT NULL,
            contact_ext TEXT NOT NULL,
            description TEXT NOT NULL,
            icon TEXT NOT NULL,
            is_24x7 INTEGER NOT NULL DEFAULT 0,
            highlights_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS fees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            category TEXT NOT NULL,
            price INTEGER NOT NULL,
            unit TEXT NOT NULL,
            department_name TEXT NOT NULL,
            floor_number INTEGER NOT NULL,
            description TEXT NOT NULL,
            prep_note TEXT NOT NULL,
            is_featured INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS inquiries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT,
            topic TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'Administrator',
            created_at TEXT NOT NULL,
            last_login_at TEXT
        );

        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            appointment_code TEXT NOT NULL UNIQUE,
            department_id INTEGER NOT NULL,
            department_name TEXT NOT NULL,
            doctor_id INTEGER NOT NULL,
            doctor_name TEXT NOT NULL,
            appointment_date TEXT NOT NULL,
            time_slot TEXT NOT NULL,
            patient_name TEXT NOT NULL,
            mobile_number TEXT NOT NULL,
            email TEXT NOT NULL,
            reason TEXT NOT NULL,
            consultation_fee INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            admin_notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (department_id) REFERENCES departments (id),
            FOREIGN KEY (doctor_id) REFERENCES doctors (id)
        );

        CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_active_booking
        ON appointments (doctor_id, appointment_date, time_slot)
        WHERE status NOT IN ('Rejected', 'Cancelled');
        """
    )


def _seed_floors(conn):
    floors_data = [
        (
            0,
            "G",
            "Ground Floor",
            "Patient Entry, Emergency & Essential Services",
            "Your first point of contact upon entering MediGuide. Houses the Central Reception & Help Desk, 24×7 Emergency Unit, Hospital Pharmacy, Billing & Insurance Counters, Ambulance Bay, and spacious Waiting Lounge.",
            "#0B63CE",
            "Main Entrance Lobby & Help Desk",
            "Elevators A & B (left of Reception) · Wheelchair Ramp at Gate 1",
            json.dumps([
                {"name": "Reception", "room": "G-01", "wing": "Main Atrium", "type": "zone", "icon": "bi-person-workspace", "note": "Registration, appointments & wayfinding help desk"},
                {"name": "Emergency", "room": "G-02", "wing": "East Bay", "type": "emergency", "icon": "bi-heart-pulse-fill", "note": "24×7 trauma care, triage & ambulance entrance"},
                {"name": "Pharmacy", "room": "G-05", "wing": "West Wing", "type": "zone", "icon": "bi-capsule-pill", "note": "24×7 dispensing of prescribed medicines & supplies"},
                {"name": "Billing", "room": "G-08", "wing": "Central Lobby", "type": "zone", "icon": "bi-receipt-cutoff", "note": "Consultation payments, lab billing & demo insurance desk"},
            ]),
        ),
        (
            1,
            "1",
            "First Floor",
            "Internal Medicine, Heart Care & Skin Clinic",
            "Dedicated to everyday primary consultations, preventive heart checkups, and comprehensive dermatology care. Quiet waiting pods and nurse vitals stations sit right beside the elevator lobby.",
            "#0D9488",
            "Vitals & Nursing Station (Wing A)",
            "Elevators A & B · Main Central Staircase",
            json.dumps([
                {"name": "General Medicine", "room": "101", "wing": "East Wing", "type": "department", "icon": "bi-clipboard2-pulse", "note": "Primary care, fever, diabetes & routine checkups"},
                {"name": "Cardiology", "room": "104", "wing": "North Wing", "type": "department", "icon": "bi-heart-pulse", "note": "ECG, echocardiogram & cardiac consultations"},
                {"name": "Dermatology", "room": "108", "wing": "West Wing", "type": "department", "icon": "bi-droplet-half", "note": "Skin, hair & allergy evaluations"},
            ]),
        ),
        (
            2,
            "2",
            "Second Floor",
            "Neuro, Bone & Joint, ENT & Eye Specialties",
            "Home to specialized outpatient clinics for neurological care, orthopaedic consultations and physiotherapy referrals, ENT examinations, and comprehensive ophthalmology testing.",
            "#2563EB",
            "Specialty Waiting Lounge (Center)",
            "Elevators A & B · Accessible Restrooms beside Room 206",
            json.dumps([
                {"name": "Neurology", "room": "201", "wing": "East Wing", "type": "department", "icon": "bi-activity", "note": "Brain, nerve, migraine & spine evaluations"},
                {"name": "Orthopaedics", "room": "204", "wing": "North Wing", "type": "department", "icon": "bi-bandaid", "note": "Bone, joint, sports injury & fracture care"},
                {"name": "ENT", "room": "207", "wing": "South Wing", "type": "department", "icon": "bi-ear", "note": "Ear, nose, throat & hearing assessments"},
                {"name": "Ophthalmology", "room": "210", "wing": "West Wing", "type": "department", "icon": "bi-eye", "note": "Vision testing, eye exams & cataract screening"},
            ]),
        ),
        (
            3,
            "3",
            "Third Floor",
            "Family Care: Paediatrics, Gynaecology & Dental",
            "Designed for comfortable, family-friendly visits with warm waiting areas, a child play nook, private women's health consultation suites, and modern dental treatment bays.",
            "#0F766E",
            "Family Help Counter & Play Corner",
            "Elevators A & B · Baby Care Room near Room 302",
            json.dumps([
                {"name": "Paediatrics", "room": "301", "wing": "East Wing", "type": "department", "icon": "bi-emoji-smile", "note": "Child wellness, immunisations & growth checks"},
                {"name": "Gynaecology", "room": "304", "wing": "North Wing", "type": "department", "icon": "bi-person-hearts", "note": "Women's health, prenatal & wellness clinics"},
                {"name": "Dental", "room": "308", "wing": "West Wing", "type": "department", "icon": "bi-shield-check", "note": "Preventive dental checkups, scaling & care"},
            ]),
        ),
        (
            4,
            "4",
            "Fourth Floor",
            "Diagnostics, Medical Laboratory & Imaging Centre",
            "Integrated diagnostic wing uniting sample collection, clinical pathology, digital X-Ray, CT Scan, and high-resolution MRI suites with streamlined digital report pickup counters.",
            "#1D4ED8",
            "Report Collection & Fasting Lounge",
            "Elevators A, B & Bed Lift C · Direct Pharmacy Link",
            json.dumps([
                {"name": "Laboratory", "room": "401", "wing": "East Wing", "type": "diagnostic", "icon": "bi-eyedropper", "note": "Blood tests, urine panels & pathology reporting"},
                {"name": "X-Ray", "room": "405", "wing": "Central Wing", "type": "diagnostic", "icon": "bi-file-earmark-medical", "note": "Digital chest, limb & dental radiography"},
                {"name": "CT Scan", "room": "408", "wing": "North Wing", "type": "diagnostic", "icon": "bi-bullseye", "note": "Multi-slice diagnostic CT imaging"},
                {"name": "MRI", "room": "412", "wing": "West Wing", "type": "diagnostic", "icon": "bi-magnet", "note": "Non-radiation soft tissue, brain & spine MRI"},
            ]),
        ),
    ]

    conn.executemany(
        """
        INSERT OR IGNORE INTO floors (
            floor_number, floor_code, name, subtitle, description,
            color_accent, key_landmark, elevator_info, zones_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        floors_data,
    )


def _seed_departments(conn):
    departments_data = [
        (
            "General Medicine",
            "general-medicine",
            1,
            "101",
            "East Wing",
            300,
            "09:00 AM – 05:00 PM",
            "Mon – Sat",
            "Dr. Aarav Kulkarni",
            "Primary outpatient care for everyday illnesses, chronic condition management, preventive screenings, and specialist referrals.",
            "bi-clipboard2-pulse",
            json.dumps(["General Consultation", "Fever & Infection Care", "Diabetes & BP Management", "Preventive Health Check"]),
            "Ext. 101",
            0,
        ),
        (
            "Cardiology",
            "cardiology",
            1,
            "104",
            "North Wing",
            700,
            "09:30 AM – 04:00 PM",
            "Mon – Sat",
            "Dr. Meera Nair",
            "Comprehensive heart care including blood pressure evaluation, ECG interpretation, preventive cardiac screening, and follow-up clinics.",
            "bi-heart-pulse",
            json.dumps(["Specialist Cardiac Consult", "12-Lead ECG Review", "Cholesterol & Risk Counseling", "Hypertension Follow-up"]),
            "Ext. 104",
            0,
        ),
        (
            "Dermatology",
            "dermatology",
            1,
            "108",
            "West Wing",
            550,
            "10:00 AM – 04:30 PM",
            "Mon – Fri",
            "Dr. Riya Deshmukh",
            "Evidence-based diagnosis and care for common skin conditions, rashes, allergies, scalp concerns, and nail disorders.",
            "bi-droplet-half",
            json.dumps(["Skin Consultation", "Allergy & Rash Assessment", "Acne & Eczema Care", "Scalp & Hair Evaluation"]),
            "Ext. 108",
            0,
        ),
        (
            "Neurology",
            "neurology",
            2,
            "201",
            "East Wing",
            800,
            "10:00 AM – 03:30 PM",
            "Mon, Wed, Fri, Sat",
            "Dr. Vikramaditya Rao",
            "Specialist outpatient assessments for headaches, migraines, dizziness, nerve tingling, sleep concerns, and neurological follow-ups.",
            "bi-activity",
            json.dumps(["Neurology Consultation", "Migraine & Headache Clinic", "Nerve Evaluation", "Post-Stroke Follow-up"]),
            "Ext. 201",
            0,
        ),
        (
            "Orthopaedics",
            "orthopaedics",
            2,
            "204",
            "North Wing",
            650,
            "09:00 AM – 05:00 PM",
            "Mon – Sat",
            "Dr. Siddharth Menon",
            "Diagnosis and non-surgical or follow-up care for bone, joint, back pain, sports injuries, sprains, and mobility recovery.",
            "bi-bandaid",
            json.dumps(["Bone & Joint Consultation", "Back & Neck Pain Care", "Sports Injury Review", "Physiotherapy Referral"]),
            "Ext. 204",
            0,
        ),
        (
            "ENT",
            "ent",
            2,
            "207",
            "South Wing",
            500,
            "09:30 AM – 04:30 PM",
            "Mon – Sat",
            "Dr. Ananya Bose",
            "Ear, nose, and throat consultations covering sinus discomfort, ear infections, voice concerns, tonsillitis, and basic hearing checks.",
            "bi-ear",
            json.dumps(["ENT Consultation", "Sinus & Allergy Care", "Ear Wax & Infection Check", "Hearing Screening"]),
            "Ext. 207",
            0,
        ),
        (
            "Ophthalmology",
            "ophthalmology",
            2,
            "210",
            "West Wing",
            550,
            "09:00 AM – 04:00 PM",
            "Mon – Sat",
            "Dr. Karan Malhotra",
            "Routine eye checkups, power testing, dry-eye counseling, cataract screening, and diabetic eye evaluations in a calm clinical suite.",
            "bi-eye",
            json.dumps(["Comprehensive Eye Exam", "Vision & Refraction Test", "Cataract Screening", "Dry Eye Evaluation"]),
            "Ext. 210",
            0,
        ),
        (
            "Paediatrics",
            "paediatrics",
            3,
            "301",
            "East Wing",
            450,
            "09:00 AM – 05:30 PM",
            "Mon – Sat",
            "Dr. Neha Verma",
            "Compassionate healthcare for infants, children, and adolescents including growth tracking, routine immunisation guidance, and illness care.",
            "bi-emoji-smile",
            json.dumps(["Child Wellness Check", "Immunisation Guidance", "Newborn Follow-up", "Nutrition & Growth Review"]),
            "Ext. 301",
            0,
        ),
        (
            "Gynaecology",
            "gynaecology",
            3,
            "304",
            "North Wing",
            600,
            "09:30 AM – 04:30 PM",
            "Mon – Sat",
            "Dr. Priya Subramanian",
            "Private, supportive women's health services covering preventive checkups, menstrual health, prenatal guidance, and wellness counseling.",
            "bi-person-hearts",
            json.dumps(["Women's Health Consult", "Prenatal Guidance", "PCOS & Hormonal Review", "Preventive Screening"]),
            "Ext. 304",
            0,
        ),
        (
            "Dental",
            "dental",
            3,
            "308",
            "West Wing",
            400,
            "09:30 AM – 06:00 PM",
            "Mon – Sat",
            "Dr. Rohan Joshi",
            "Preventive and restorative oral healthcare including routine dental checkups, cleaning, toothache evaluation, and oral hygiene advice.",
            "bi-shield-check",
            json.dumps(["Oral Checkup & Consult", "Scaling & Polishing", "Cavity Evaluation", "Gum Care Counseling"]),
            "Ext. 308",
            0,
        ),
    ]

    conn.executemany(
        """
        INSERT OR IGNORE INTO departments (
            name, slug, floor_number, room_number, wing, consultation_fee,
            opd_timings, available_days, primary_doctor, description,
            icon, services_json, phone_ext, is_emergency
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        departments_data,
    )


def _seed_doctors(conn):
    dept_map = {
        row["name"]: row["id"]
        for row in conn.execute("SELECT id, name FROM departments").fetchall()
    }

    doctors_data = [
        ("Dr. Aarav Kulkarni", "MBBS, MD (Internal Medicine)", "Senior Physician & Preventive Care", "General Medicine", "Mon – Sat", "09:00 AM – 02:00 PM", 300, "101", 1, "Available Today", 12, "English, Hindi, Kannada", "AK", "#0B63CE"),
        ("Dr. Kavita Shetty", "MBBS, DNB (Family Medicine)", "Family & Lifestyle Physician", "General Medicine", "Mon – Fri", "01:00 PM – 05:00 PM", 300, "102", 1, "Afternoon OPD", 8, "English, Hindi, Tulu", "KS", "#0D9488"),
        ("Dr. Meera Nair", "MBBS, MD, DM (Cardiology)", "Non-Invasive Cardiologist", "Cardiology", "Mon – Fri", "09:30 AM – 03:30 PM", 700, "104", 1, "Available Today", 15, "English, Malayalam, Hindi", "MN", "#1D4ED8"),
        ("Dr. Arjun Kapoor", "MBBS, MD (Medicine), Fellowship Cardio", "Preventive Heart Specialist", "Cardiology", "Tue, Thu, Sat", "10:00 AM – 04:00 PM", 750, "105", 1, "Limited Slots", 10, "English, Hindi, Punjabi", "AK", "#0369A1"),
        ("Dr. Riya Deshmukh", "MBBS, MD (Dermatology)", "Clinical Dermatologist", "Dermatology", "Mon – Fri", "10:00 AM – 04:30 PM", 550, "108", 1, "Available Today", 9, "English, Marathi, Hindi", "RD", "#0F766E"),
        ("Dr. Vikramaditya Rao", "MBBS, MD, DM (Neurology)", "Neurologist & Headache Specialist", "Neurology", "Mon, Wed, Fri", "10:00 AM – 03:30 PM", 800, "201", 2, "Available Today", 14, "English, Telugu, Kannada", "VR", "#2563EB"),
        ("Dr. Sneha Chatterjee", "MBBS, MD (Neurology)", "Clinical Neurologist", "Neurology", "Tue, Thu, Sat", "11:00 AM – 03:30 PM", 750, "202", 2, "On Call", 7, "English, Bengali, Hindi", "SC", "#0284C7"),
        ("Dr. Siddharth Menon", "MBBS, MS (Orthopaedics)", "Joint & Sports Injury Specialist", "Orthopaedics", "Mon – Sat", "09:00 AM – 02:30 PM", 650, "204", 2, "Available Today", 13, "English, Malayalam, Hindi", "SM", "#0B63CE"),
        ("Dr. Devika Rao", "MBBS, DNB (Orthopaedics)", "Spine & Mobility Consultant", "Orthopaedics", "Mon – Fri", "02:00 PM – 05:00 PM", 600, "205", 2, "Afternoon OPD", 8, "English, Kannada, Hindi", "DR", "#0D9488"),
        ("Dr. Ananya Bose", "MBBS, MS (ENT)", "ENT & Audiology Consultant", "ENT", "Mon – Sat", "09:30 AM – 04:30 PM", 500, "207", 2, "Available Today", 10, "English, Bengali, Hindi", "AB", "#0F766E"),
        ("Dr. Karan Malhotra", "MBBS, MS (Ophthalmology)", "Comprehensive Ophthalmologist", "Ophthalmology", "Mon – Sat", "09:00 AM – 04:00 PM", 550, "210", 2, "Available Today", 11, "English, Hindi, Punjabi", "KM", "#1D4ED8"),
        ("Dr. Neha Verma", "MBBS, MD (Paediatrics)", "Child Health Specialist", "Paediatrics", "Mon – Sat", "09:00 AM – 03:00 PM", 450, "301", 3, "Available Today", 11, "English, Hindi", "NV", "#0D9488"),
        ("Dr. Farhan Ahmed", "MBBS, DCH (Paediatrics)", "Paediatric Wellness Consultant", "Paediatrics", "Mon – Sat", "02:00 PM – 05:30 PM", 450, "302", 3, "Afternoon OPD", 7, "English, Hindi, Urdu", "FA", "#0369A1"),
        ("Dr. Priya Subramanian", "MBBS, MS (OBG)", "Gynaecologist & Women's Health", "Gynaecology", "Mon – Sat", "09:30 AM – 04:30 PM", 600, "304", 3, "Available Today", 14, "English, Tamil, Kannada", "PS", "#0F766E"),
        ("Dr. Rohan Joshi", "BDS, MDS (Conservative Dentistry)", "Preventive & Restorative Dentist", "Dental", "Mon – Sat", "09:30 AM – 06:00 PM", 400, "308", 3, "Available Today", 9, "English, Marathi, Hindi", "RJ", "#2563EB"),
    ]

    rows_to_insert = []
    for doc in doctors_data:
        dept_name = doc[3]
        dept_id = dept_map.get(dept_name)
        if dept_id is None:
            continue
        rows_to_insert.append(
            (doc[0], doc[1], doc[2], dept_id, dept_name, doc[4], doc[5], doc[6], doc[7], doc[8], doc[9], doc[10], doc[11], doc[12], doc[13])
        )

    conn.executemany(
        """
        INSERT OR IGNORE INTO doctors (
            name, qualification, specialization, department_id, department_name,
            available_days, opd_timings, consultation_fee, room_number, floor_number,
            availability_status, experience_years, languages, initials, avatar_color
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows_to_insert,
    )


def _seed_facilities(conn):
    facilities_data = [
        (
            "Emergency Services",
            "Clinical & Urgent Care",
            0,
            "Ground Floor · Room G-02, East Bay",
            "Open 24 × 7 (All Days)",
            "Ext. 911",
            "Dedicated rapid-triage unit with trained duty doctors, basic life support bays, observation beds, and direct ambulance entrance.",
            "bi-heart-pulse-fill",
            1,
            json.dumps(["24×7 Duty Medical Team", "Direct Ambulance Bay", "Priority Triage Desk"]),
        ),
        (
            "Pharmacy",
            "Medicines & Supplies",
            0,
            "Ground Floor · Room G-05, West Wing",
            "Open 24 × 7 (All Days)",
            "Ext. 055",
            "In-house dispensing pharmacy stocked with essential medicines, surgical supplies, and patient counseling for safe dosage guidance.",
            "bi-capsule-pill",
            1,
            json.dumps(["Prescription Dispensing", "Digital Billing Queue", "Essential Care Supplies"]),
        ),
        (
            "Laboratory",
            "Diagnostics",
            4,
            "Fourth Floor · Room 401, East Wing",
            "07:00 AM – 08:00 PM (Mon – Sun)",
            "Ext. 401",
            "Clinical pathology and biochemistry lab offering routine blood panels, urine tests, diabetes checks, and rapid report turnaround.",
            "bi-eyedropper",
            0,
            json.dumps(["Early Fasting Collection", "Digital Report Pickup", "Quality-Checked Sample Desk"]),
        ),
        (
            "X-Ray and Scanning",
            "Diagnostics",
            4,
            "Fourth Floor · Rooms 405–412",
            "07:30 AM – 09:00 PM (Mon – Sun)",
            "Ext. 405",
            "Integrated imaging wing featuring low-dose digital X-Ray, multi-slice CT Scan, MRI suites, and ultrasound support rooms.",
            "bi-file-earmark-medical",
            0,
            json.dumps(["Digital X-Ray (405)", "CT Scan Suite (408)", "MRI Suite (412)"]),
        ),
        (
            "Wheelchair Accessibility",
            "Accessibility & Comfort",
            0,
            "All Floors · Gate 1 Ramp & Elevators A–C",
            "Available 24 × 7",
            "Ext. 001",
            "Step-free entry ramps, wide-door lifts with audio floor announcements, accessible restrooms on every floor, and free wheelchair loans.",
            "bi-universal-access-circle",
            1,
            json.dumps(["Free Lobby Wheelchairs", "Step-Free Elevator Access", "Accessible Restrooms"]),
        ),
        (
            "Parking",
            "Visitor Convenience",
            0,
            "Basement B1 & North Courtyard",
            "Open 24 × 7 (All Days)",
            "Ext. 012",
            "Well-lit visitor parking with dedicated bays for emergency drop-off, senior citizens, two-wheelers, and wheelchair-accessible vans.",
            "bi-p-circle",
            1,
            json.dumps(["Dedicated Drop-Off Lane", "Reserved Accessible Bays", "Security Assistance"]),
        ),
        (
            "Cafeteria",
            "Visitor Convenience",
            0,
            "Ground Floor · South Courtyard Pavilion",
            "07:00 AM – 09:30 PM (Daily)",
            "Ext. 030",
            "Clean, brightly lit dining area serving hygienic vegetarian meals, warm soups, fresh snacks, tea, and filtered drinking water.",
            "bi-cup-hot",
            0,
            json.dumps(["Hygienic Fresh Meals", "Filtered Water Stations", "Comfortable Seating"]),
        ),
        (
            "Ambulance",
            "Clinical & Urgent Care",
            0,
            "Ground Floor · East Emergency Driveway",
            "Open 24 × 7 (Dispatch Line)",
            "Ext. 912",
            "Round-the-clock demo emergency transport desk equipped with basic life support ambulances for quick patient transfers.",
            "bi-truck",
            1,
            json.dumps(["24×7 Dispatch Desk", "Oxygen-Equipped Vans", "Trained Support Staff"]),
        ),
        (
            "Waiting Lounge",
            "Accessibility & Comfort",
            0,
            "Ground Floor Lobby & All Floor Hubs",
            "Open 24 × 7 (All Days)",
            "Ext. 002",
            "Air-conditioned seating zones with live token displays, charging points, drinking water, and family-friendly seating on Floor 3.",
            "bi-people",
            1,
            json.dumps(["Cushioned Seating", "USB Charging Points", "Clean Drinking Water"]),
        ),
    ]

    conn.executemany(
        """
        INSERT OR IGNORE INTO facilities (
            name, category, floor_number, location_detail, timings,
            contact_ext, description, icon, is_24x7, highlights_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        facilities_data,
    )


def _seed_fees(conn):
    fees_data = [
        ("General Consultation", "Consultations", 300, "per visit", "General Medicine", 1, "Outpatient consultation with a general physician including basic vitals check and prescription.", "Walk-in or book at Ground Floor Reception.", 1),
        ("Specialist Consultation", "Consultations", 650, "per visit", "Specialty OPDs", 2, "Average demonstration fee for specialist visits across Cardiology, Neurology, Orthopaedics, ENT, Eye, Skin & Family clinics.", "Actual sample fees vary ₹400–₹800 by specialty.", 1),
        ("Blood Tests (Complete Blood Count)", "Blood Tests", 350, "per test", "Laboratory", 4, "Standard CBC panel checking haemoglobin, white cells, red cells, and platelet counts.", "No fasting needed. Reports usually same day.", 1),
        ("Lipid Profile & Sugar Panel", "Blood Tests", 650, "per panel", "Laboratory", 4, "Combined cholesterol profile with fasting blood glucose screening.", "10–12 hours overnight fasting recommended.", 0),
        ("Thyroid Profile (T3, T4, TSH)", "Blood Tests", 550, "per panel", "Laboratory", 4, "Routine thyroid hormone screening panel performed at the 4th Floor Laboratory.", "Morning sample collection preferred.", 0),
        ("HbA1c (3-Month Diabetes Test)", "Blood Tests", 450, "per test", "Laboratory", 4, "Measures average blood sugar levels over the past 2 to 3 months.", "No fasting required.", 0),
        ("X-Ray (Chest / Limb – Single View)", "Imaging & Scans", 450, "per scan", "X-Ray", 4, "Low-dose digital radiography with printed film or digital copy.", "Remove metallic accessories before scan.", 1),
        ("ECG (12-Lead Electrocardiogram)", "Cardiac & Diagnostics", 300, "per test", "Cardiology", 1, "Quick, painless test recording the electrical activity and rhythm of the heart.", "Takes approximately 10 minutes.", 1),
        ("Physiotherapy Session", "Therapy & Rehab", 500, "per session", "Orthopaedics", 2, "Guided 45-minute mobility, posture, pain-relief, and strengthening session.", "Wear comfortable, loose clothing.", 1),
        ("CT Scan (Routine Plain)", "Imaging & Scans", 2800, "per scan", "CT Scan", 4, "Multi-slice diagnostic CT scan for detailed cross-sectional imaging (fictional estimate).", "Prior doctor advice required.", 0),
        ("MRI Scan (Single Region)", "Imaging & Scans", 5500, "per scan", "MRI", 4, "High-resolution radiation-free MRI scan of a single region such as brain, knee, or spine (fictional estimate).", "Inform staff of any metal implants.", 0),
        ("Dental Checkup & Consultation", "Consultations", 400, "per visit", "Dental", 3, "Routine oral exam, cavity inspection, and gum health guidance.", "Brush normally before appointment.", 0),
    ]

    conn.executemany(
        """
        INSERT OR IGNORE INTO fees (
            name, category, price, unit, department_name, floor_number,
            description, prep_note, is_featured
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        fees_data,
    )


def _seed_default_admin(conn):
    """
    Create an initial administrator account only if the admins table is empty.
    Credentials can be customized via MEDIGUIDE_ADMIN_USERNAME, MEDIGUIDE_ADMIN_EMAIL,
    and MEDIGUIDE_ADMIN_PASSWORD environment variables.
    """
    existing = conn.execute("SELECT COUNT(*) FROM admins").fetchone()[0]
    if existing > 0:
        return

    username = os.environ.get("MEDIGUIDE_ADMIN_USERNAME", "admin").strip() or "admin"
    email = os.environ.get("MEDIGUIDE_ADMIN_EMAIL", "admin@mediguide-demo.example").strip()
    full_name = os.environ.get("MEDIGUIDE_ADMIN_FULLNAME", "MediGuide Administrator").strip()
    env_password = os.environ.get("MEDIGUIDE_ADMIN_PASSWORD")
    if env_password and len(env_password) >= 6:
        raw_password = env_password
    else:
        # Local demo fallback password stored only as a strong Werkzeug hash
        raw_password = "Admin@123"

    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    conn.execute(
        """
        INSERT OR IGNORE INTO admins (
            username, full_name, email, password_hash, role, created_at
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        (username, full_name, email, generate_password_hash(raw_password), "Administrator", now_iso),
    )


def init_db():
    """Initialize SQLite database file, schema, and seed fictional demo data."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with get_db_connection() as conn:
        _create_tables(conn)
        _seed_floors(conn)
        _seed_departments(conn)
        _seed_doctors(conn)
        _seed_facilities(conn)
        _seed_fees(conn)
        _seed_default_admin(conn)
        conn.commit()


def row_to_floor(row):
    item = dict(row)
    item["zones"] = json.loads(item.pop("zones_json", "[]"))
    return item


def row_to_department(row):
    item = dict(row)
    item["services"] = json.loads(item.pop("services_json", "[]"))
    item["is_emergency"] = bool(item["is_emergency"])
    item["floor_label"] = "Ground Floor" if item["floor_number"] == 0 else f"Floor {item['floor_number']}"
    return item


def row_to_doctor(row):
    item = dict(row)
    item["floor_label"] = "Ground Floor" if item["floor_number"] == 0 else f"Floor {item['floor_number']}"
    return item


def row_to_facility(row):
    item = dict(row)
    item["highlights"] = json.loads(item.pop("highlights_json", "[]"))
    item["is_24x7"] = bool(item["is_24x7"])
    if item["floor_number"] is None:
        item["floor_label"] = "All Floors"
    elif item["floor_number"] == 0:
        item["floor_label"] = "Ground Floor"
    else:
        item["floor_label"] = f"Floor {item['floor_number']}"
    return item


def row_to_fee(row):
    item = dict(row)
    item["is_featured"] = bool(item["is_featured"])
    item["floor_label"] = "Ground Floor" if item["floor_number"] == 0 else f"Floor {item['floor_number']}"
    return item


def save_inquiry(full_name, email, phone, topic, message):
    """Persist a fictional contact form inquiry in SQLite for demo verification."""
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with get_db_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO inquiries (full_name, email, phone, topic, message, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (full_name, email, phone, topic, message, created_at),
        )
        conn.commit()
        return cursor.lastrowid


def generate_appointment_code(appointment_date_str):
    """Generate a unique, readable appointment reference ID like APT-20261230-A4F9."""
    compact_date = appointment_date_str.replace("-", "")
    suffix = secrets.token_hex(2).upper()
    return f"APT-{compact_date}-{suffix}"


def row_to_appointment(row):
    """Convert an appointment SQLite Row into a JSON-safe dict."""
    return dict(row)


def row_to_admin(row):
    """Convert an admin row into a safe dict without ever exposing password_hash."""
    return {
        "id": row["id"],
        "username": row["username"],
        "full_name": row["full_name"],
        "email": row["email"],
        "role": row["role"],
        "created_at": row["created_at"],
        "last_login_at": row["last_login_at"],
    }


def upsert_admin_account(username, password, full_name="MediGuide Administrator", email="admin@mediguide-demo.example"):
    """CLI helper to create or reset an administrator account securely."""
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    pw_hash = generate_password_hash(password)
    with get_db_connection() as conn:
        existing = conn.execute("SELECT id FROM admins WHERE LOWER(username) = LOWER(?)", (username,)).fetchone()
        if existing:
            conn.execute(
                "UPDATE admins SET password_hash = ?, full_name = ?, email = ? WHERE id = ?",
                (pw_hash, full_name, email, existing["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO admins (username, full_name, email, password_hash, role, created_at)
                VALUES (?, ?, ?, ?, 'Administrator', ?)
                """,
                (username, full_name, email, pw_hash, now_iso),
            )
        conn.commit()


if __name__ == "__main__":
    init_db()
    print(f"MediGuide database initialized at: {DB_PATH}")
