import unittest
from pathlib import Path


class LoginDefaultsTest(unittest.TestCase):
    def test_login_js_uses_opt_in_remembered_email_flow(self):
        js = Path("static/js/login.js").read_text(encoding="utf-8")

        self.assertIn("edu_remembered_email", js)
        self.assertIn("localStorage.removeItem", js)
        self.assertIn("sessionStorage.removeItem", js)
        self.assertIn("localStorage.setItem(STORAGE_KEY, email.toLowerCase())", js)
        self.assertNotIn("chitturimounika068@gmail.com", js)
        self.assertNotIn("@gmail.com", js)


if __name__ == "__main__":
    unittest.main()
