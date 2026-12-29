import os
import unittest
import importlib
from unittest.mock import patch

from app import app
from database.models import User, db


class ConfigSecurityTest(unittest.TestCase):
    def test_vercel_runtime_defaults_writable_data_to_tmp(self):
        import config

        try:
            with patch.dict(
                os.environ,
                {
                    "VERCEL": "1",
                    "EDUSUMMERIZER_DATABASE_URI": "",
                    "EDUSUMMERIZER_UPLOAD_FOLDER": "",
                },
            ), patch("dotenv.load_dotenv"):
                importlib.reload(config)

                self.assertEqual(
                    config.Config.SQLALCHEMY_DATABASE_URI,
                    "sqlite:////tmp/edusummerizer.db",
                )
                self.assertEqual(config.Config.UPLOAD_FOLDER, "/tmp/uploads")
                self.assertTrue(config.Config.DATABASE_IS_EPHEMERAL)
        finally:
            importlib.reload(config)

    def test_vercel_postgres_uri_uses_psycopg_and_secure_session_cookie(self):
        import config

        try:
            with patch.dict(
                os.environ,
                {
                    "VERCEL": "1",
                    "EDUSUMMERIZER_DATABASE_URI": "postgres://user:pass@example.com/app",
                    "EDUSUMMERIZER_UPLOAD_FOLDER": "",
                },
                clear=True,
            ), patch("dotenv.load_dotenv"):
                importlib.reload(config)
                self.assertEqual(
                    config.Config.SQLALCHEMY_DATABASE_URI,
                    "postgresql+psycopg://user:pass@example.com/app",
                )
                self.assertTrue(config.Config.SESSION_COOKIE_SECURE)
        finally:
            importlib.reload(config)

    def test_vercel_mysql_uri_uses_pymysql_and_is_not_ephemeral(self):
        import config

        try:
            with patch.dict(
                os.environ,
                {
                    "VERCEL": "1",
                    "MYSQL_DATABASE_URI": "mysql://user:pass@example.com/app",
                },
                clear=True,
            ), patch("dotenv.load_dotenv"):
                importlib.reload(config)
                self.assertEqual(
                    config.Config.SQLALCHEMY_DATABASE_URI,
                    "mysql+pymysql://user:pass@example.com/app",
                )
                self.assertFalse(config.Config.DATABASE_IS_EPHEMERAL)
        finally:
            importlib.reload(config)

    def test_default_credentials_are_not_hardcoded(self):
        import config
        importlib.reload(config)

        self.assertTrue(config.Config.ADMIN_EMAIL and config.Config.ADMIN_EMAIL.lower() != "admin@edusummerizer.local")
        self.assertTrue(config.Config.ADMIN_PASSWORD)
        self.assertTrue(config.Config.FACULTY_LOGIN_PASSWORD)
        self.assertNotEqual(config.Config.ADMIN_PASSWORD, "admin123")
        self.assertNotEqual(config.Config.FACULTY_LOGIN_PASSWORD, "faculty123")

    def test_admin_is_not_displayed_as_a_user_selectable_login_role(self):
        client = app.test_client()
        response = client.get('/login')
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertNotIn('data-role="admin"', html.lower())
        self.assertNotIn('>Admin<', html)

    def test_health_reports_production_configuration_without_secret_values(self):
        response = app.test_client().get("/health")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIsInstance(data["persistent_storage"], bool)
        self.assertIsInstance(data["email_configured"], bool)
        self.assertIsInstance(data["admin_login_configured"], bool)
        self.assertNotIn("MAIL_PASSWORD", data)
        self.assertNotIn("ADMIN_PASSWORD", data)

    def test_admin_cannot_be_created_via_registration(self):
        client = app.test_client()
        payload = {
            "name": "Admin Attempt",
            "college": "Sample College",
            "department": "Computer Science",
            "mobile": "9876543210",
            "email": "adminattempt@example.com",
            "roll_number": "ADM-1",
            "year": "1st Year",
            "password": "ValidPass@123",
            "confirm_password": "ValidPass@123",
            "role": "admin"
        }

        response = client.post('/api/register', json=payload)
        self.assertEqual(response.status_code, 400)
        data = response.get_json()
        self.assertIn('student or faculty', data['message'].lower())

        with app.app_context():
            self.assertIsNone(User.query.filter_by(email="adminattempt@example.com").first())


if __name__ == "__main__":
    unittest.main()
