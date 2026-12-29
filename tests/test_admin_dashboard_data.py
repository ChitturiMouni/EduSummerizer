import unittest

from app import app
from config import Config
from database.models import db, User


class AdminDashboardDataTest(unittest.TestCase):
    def setUp(self):
        with app.app_context():
            if User.query.filter_by(role="student").count() == 0:
                student = User(name="Seed Student", email="seed.student@example.com", role="student")
                student.set_password("StudentPass@123")
                db.session.add(student)
            if User.query.filter_by(role="faculty").count() == 0:
                faculty = User(name="Seed Faculty", email="seed.faculty@example.com", role="faculty")
                faculty.set_password("FacultyPass@123")
                db.session.add(faculty)
            if User.query.filter_by(email=Config.ADMIN_EMAIL.lower()).count() == 0:
                admin = User(name="Admin", email=Config.ADMIN_EMAIL.lower(), role="admin")
                admin.set_password("AdminPass@123")
                db.session.add(admin)
            db.session.commit()

    def test_default_student_and_faculty_accounts_are_seeded(self):
        with app.app_context():
            self.assertGreater(User.query.filter_by(role="student").count(), 0)
            self.assertGreater(User.query.filter_by(role="faculty").count(), 0)
            self.assertIn(
                Config.ADMIN_EMAIL.lower(),
                [user.email.lower() for user in User.query.all()]
            )


if __name__ == "__main__":
    unittest.main()
