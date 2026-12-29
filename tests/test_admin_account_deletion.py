import unittest

from app import app
from config import Config
from database.models import db, User, StudentProfile, FacultyProfile


class AdminAccountDeletionTest(unittest.TestCase):
    def setUp(self):
        self.app = app
        self.app.config.update(TESTING=True, SECRET_KEY="test-secret-key")
        self.client = self.app.test_client()

        with self.app.app_context():
            db.drop_all()
            db.create_all()
            admin = User(name="Admin", email=Config.ADMIN_EMAIL.lower(), role="admin")
            admin.set_password("AdminPass@123")
            student = User(name="Delete Student", email="delete.student@example.com", role="student", mobile="9876543210")
            student.set_password("StudentPass@123")
            faculty = User(name="Delete Faculty", email="delete.faculty@example.com", role="faculty", mobile="9876543211")
            faculty.set_password("FacultyPass@123")
            db.session.add_all([admin, student, faculty])
            db.session.flush()
            db.session.add(StudentProfile(user_id=student.id, college="Test College", department="Computer Science", year="2nd Year"))
            db.session.add(FacultyProfile(user_id=faculty.id, college="Test College", department="Computer Science"))
            db.session.commit()
            self.admin_id = admin.id
            self.student_id = student.id
            self.faculty_id = faculty.id

        with self.client.session_transaction() as session:
            session["user_id"] = self.admin_id
            session["role"] = "admin"
            session["admin_verified"] = True

    def test_deleting_accounts_removes_login_records_and_profiles(self):
        student_response = self.client.delete(f"/api/admin/user/{self.student_id}")
        self.assertEqual(student_response.status_code, 200)
        self.assertTrue(student_response.get_json()["success"])

        faculty_response = self.client.delete(f"/api/admin/user/{self.faculty_id}")
        self.assertEqual(faculty_response.status_code, 200)
        self.assertTrue(faculty_response.get_json()["success"])

        monitoring = self.client.get("/api/admin/login-monitoring")
        self.assertEqual(monitoring.status_code, 200)
        payload = monitoring.get_json()
        self.assertFalse(any(item["id"] == self.student_id for item in payload["students"]))
        self.assertFalse(any(item["id"] == self.faculty_id for item in payload["faculty"]))

        with self.app.app_context():
            self.assertIsNone(User.query.get(self.student_id))
            self.assertIsNone(User.query.get(self.faculty_id))
            self.assertEqual(StudentProfile.query.count(), 0)
            self.assertEqual(FacultyProfile.query.count(), 0)

    def test_admin_account_cannot_be_deleted(self):
        with self.app.app_context():
            admin_id = User.query.filter_by(role="admin").one().id

        response = self.client.delete(f"/api/admin/user/{admin_id}")

        self.assertEqual(response.status_code, 400)
        self.assertIn("cannot delete", response.get_json()["message"].lower())


if __name__ == "__main__":
    unittest.main()
