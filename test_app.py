import os
import tempfile
import unittest

from app import app
import database.db as database


class MediGuideTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.original_db_path = database.DB_PATH
        database.DB_PATH = os.path.join(cls.temp_dir.name, "test_mediguide.db")
        database.init_db()

    @classmethod
    def tearDownClass(cls):
        database.DB_PATH = cls.original_db_path
        cls.temp_dir.cleanup()

    def setUp(self):
        app.config.update(TESTING=True)
        self.client = app.test_client()

    def test_health_endpoint(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["status"], "ok")
        self.assertGreaterEqual(payload["counts"]["departments"], 10)
        self.assertGreaterEqual(payload["counts"]["doctors"], 15)

    def test_public_pages_render(self):
        for path in (
            "/",
            "/departments",
            "/floors",
            "/doctors",
            "/budget",
            "/facilities",
            "/contact",
            "/appointments",
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)

    def test_department_api_and_search(self):
        response = self.client.get("/api/departments")
        self.assertEqual(response.status_code, 200)
        departments = response.get_json()["departments"]
        self.assertGreaterEqual(len(departments), 10)
        self.assertTrue(all("room_number" in dept for dept in departments))

        search = self.client.get("/api/departments/search?q=cardiology")
        self.assertEqual(search.status_code, 200)
        names = [dept["name"] for dept in search.get_json()["departments"]]
        self.assertIn("Cardiology", names)

    def test_appointment_validation_rejects_past_date(self):
        response = self.client.post("/api/appointments", json={
            "department_id": 1,
            "doctor_id": 1,
            "appointment_date": "2020-01-01",
            "time_slot": "09:00 AM",
            "patient_name": "Test Patient",
            "mobile_number": "9876543210",
            "email": "patient@example.com",
            "reason": "General health checkup",
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn("past", response.get_json()["message"].lower())

    def test_admin_login_requires_csrf(self):
        response = self.client.post("/api/admin/login", json={
            "username": "admin",
            "password": "wrong",
        })
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
