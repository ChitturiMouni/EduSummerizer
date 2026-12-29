import unittest
from unittest.mock import patch

from backend.auth import send_mail
from config import Config


class EmailDeliveryTest(unittest.TestCase):
    @patch("backend.auth.ssl.create_default_context")
    @patch("backend.auth.smtplib.SMTP")
    def test_send_mail_uses_configured_starttls_smtp(self, smtp_factory, context_factory):
        context = context_factory.return_value
        smtp = smtp_factory.return_value.__enter__.return_value

        with (
            patch.object(Config, "MAIL_SERVER", "smtp.example.com"),
            patch.object(Config, "MAIL_PORT", 587),
            patch.object(Config, "MAIL_USE_TLS", True),
            patch.object(Config, "MAIL_USERNAME", "sender@example.com"),
            patch.object(Config, "MAIL_PASSWORD", "test-password"),
        ):
            send_mail("student@example.com", "Reset password", "Your code is 123456.")

        smtp_factory.assert_called_once_with("smtp.example.com", 587, timeout=15)
        smtp.starttls.assert_called_once_with(context=context)
        smtp.login.assert_called_once_with("sender@example.com", "test-password")
        message = smtp.send_message.call_args.args[0]
        self.assertEqual(message["To"], "student@example.com")
        self.assertEqual(message["Subject"], "Reset password")

    @patch("backend.auth.smtplib.SMTP")
    def test_send_mail_reports_missing_smtp_credentials(self, smtp_factory):
        with (
            patch.object(Config, "MAIL_USERNAME", ""),
            patch.object(Config, "MAIL_PASSWORD", ""),
        ):
            with self.assertRaisesRegex(RuntimeError, "SMTP credentials"):
                send_mail("student@example.com", "Reset password", "Body")

        smtp_factory.assert_not_called()


if __name__ == "__main__":
    unittest.main()
