import unittest
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from app import app


class PublicQrTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.original_public_base_url = app.config.get("PUBLIC_BASE_URL", "")

    def tearDown(self):
        app.config["PUBLIC_BASE_URL"] = self.original_public_base_url

    def test_home_shows_qr_and_download_action(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("/app-qr.png", html)
        self.assertIn("Install EduSummerizer", html)
        self.assertIn("/install", html)

    def test_install_page_explains_device_install_steps(self):
        response = self.client.get("/install")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Add to Home Screen", html)
        self.assertIn("Install app", html)
        self.assertIn("Open EduSummerizer in browser", html)

    def test_manifest_and_root_scoped_service_worker_are_available(self):
        manifest_response = self.client.get("/static/manifest.webmanifest")
        worker_response = self.client.get("/service-worker.js")

        self.assertEqual(manifest_response.status_code, 200)
        self.assertEqual(manifest_response.mimetype, "application/manifest+json")
        self.assertEqual(worker_response.status_code, 200)
        self.assertEqual(worker_response.headers["Service-Worker-Allowed"], "/")

    def test_qr_uses_configured_public_url_and_can_be_downloaded(self):
        app.config["PUBLIC_BASE_URL"] = "https://learn.example/"
        encoded_urls = []

        def make_qr(value):
            encoded_urls.append(value)
            return Image.new("RGB", (2, 2), "white")

        with patch("app.qrcode.make", side_effect=make_qr):
            response = self.client.get("/app-qr.png?download=1")

        self.assertEqual(encoded_urls, ["https://learn.example/install"])
        self.assertEqual(response.mimetype, "image/png")
        self.assertIn("attachment", response.headers["Content-Disposition"])

    def test_qr_response_is_a_valid_png(self):
        response = self.client.get("/app-qr.png")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[:8], b"\x89PNG\r\n\x1a\n")
        with Image.open(BytesIO(response.data)) as qr_image:
            qr_image.verify()

    def test_qr_uses_the_current_network_host_when_no_public_url_is_set(self):
        app.config["PUBLIC_BASE_URL"] = ""
        encoded_urls = []

        def make_qr(value):
            encoded_urls.append(value)
            return Image.new("RGB", (2, 2), "white")

        with patch("app.qrcode.make", side_effect=make_qr):
            response = self.client.get(
                "/app-qr.png",
                base_url="http://192.168.1.25:5000"
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(encoded_urls, ["http://192.168.1.25:5000/install"])


if __name__ == "__main__":
    unittest.main()
