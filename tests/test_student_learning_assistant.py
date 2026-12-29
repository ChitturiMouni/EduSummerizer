import unittest

from app import app
from database.models import db, User, Performance, StudentActivity


class StudentLearningAssistantTest(unittest.TestCase):
    def setUp(self):
        self.app = app
        self.app.config.update(TESTING=True, SECRET_KEY="test-secret-key", SQLALCHEMY_DATABASE_URI="sqlite://")
        self.client = self.app.test_client()

        with self.app.app_context():
            db.drop_all()
            db.create_all()
            user = User(name="Test Student", email="student@example.com", role="student")
            user.set_password("StrongPass!123")
            db.session.add(user)
            db.session.commit()
            self.user_id = user.id

            performance = Performance(student_id=user.id, learning_progress=55.0, quiz_score=42.0, completed_tasks=3, total_tasks=8)
            db.session.add(performance)
            db.session.add(StudentActivity(student_id=user.id, activity_type="quiz", detail="Python functions and loops"))
            db.session.add(StudentActivity(student_id=user.id, activity_type="summary", detail="Data structures review"))
            db.session.commit()

    def test_student_learning_assistant_returns_recommendations(self):
        with self.client.session_transaction() as session:
            session["user_id"] = self.user_id
            session["role"] = "student"

        response = self.client.get("/api/student/assistant")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertIn("recommendations", data)
        self.assertIn("weak_topics", data)
        self.assertIn("focus_area", data)

    def test_student_dashboard_renders_dashboard_assets(self):
        with self.client.session_transaction() as session:
            session["user_id"] = self.user_id
            session["role"] = "student"

        response = self.client.get("/student/dashboard")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("<head>", html)
        self.assertIn("css/dashboard.css", html)
        self.assertIn("js/theme.js", html)
        self.assertIn("js/dashboard.js", html)
        self.assertIn("Welcome, Test Student", html)


if __name__ == "__main__":
    unittest.main()
