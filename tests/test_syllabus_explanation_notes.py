import unittest
from unittest.mock import patch

from app import app
from backend.summarizer import enrich_syllabus_study_aids
from database.models import db, User, Notes


class SyllabusExplanationNotesTest(unittest.TestCase):
    def setUp(self):
        self.app = app
        self.app.config.update(TESTING=True, SECRET_KEY="test-secret-key")
        self.client = self.app.test_client()

        with self.app.app_context():
            db.drop_all()
            db.create_all()
            user = User(name="Test Student", email="syllabus@example.com", role="student")
            user.set_password("StrongPass!123")
            db.session.add(user)
            db.session.commit()
            self.user_id = user.id

        with self.client.session_transaction() as session:
            session["user_id"] = self.user_id
            session["role"] = "student"

    def test_topic_explanation_is_available_in_my_notes(self):
        with patch(
            "backend.summarizer.generate_structured_syllabus_notes",
            return_value="Definition\nPhotosynthesis uses light energy.",
        ):
            response = self.client.post(
                "/api/syllabus/explain",
                json={"topic": "Photosynthesis", "language": "en"},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertTrue(payload["notes_id"])

        with self.app.app_context():
            note = Notes.query.filter_by(id=payload["notes_id"], user_id=self.user_id).one()
            self.assertEqual(note.title, "Photosynthesis")
            self.assertIn("Photosynthesis uses light energy", note.generated_notes)

        notes_response = self.client.get("/api/student/notes")
        self.assertEqual(notes_response.status_code, 200)
        notes = notes_response.get_json()["notes"]
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["title"], "Photosynthesis")

    @patch(
        "backend.summarizer._google_image_references",
        return_value=[{"title": "Photosynthesis diagram", "url": "https://example.com/photo.png"}],
    )
    def test_study_aids_are_derived_from_source(self, image_search):
        source = (
            "Photosynthesis has two stages. The light-dependent stage captures energy. "
            "The Calvin cycle produces glucose. Formula: E = mc2. "
            "Example: a plant uses sunlight to make food."
        )

        enriched = enrich_syllabus_study_aids("Core idea", source, include_images=True)

        self.assertIn("Formula / rule:", enriched)
        self.assertIn("Diagram / flowchart:", enriched)
        self.assertIn("Photosynthesis diagram", enriched)
        self.assertIn("https://example.com/photo.png", enriched)
        image_search.assert_called_once()

    def test_interface_text_does_not_become_a_flowchart(self):
        interface_text = (
            "AI Summarizer - Turn your study material into concise summaries. "
            "AI Summarizer Upload PDF DOCX PPT Excel Image. Input Summary Result "
            "Choose File No file chosen Upload Summarize."
        )

        enriched = enrich_syllabus_study_aids("Core idea", interface_text)

        self.assertNotIn("Diagram / flowchart:", enriched)
        self.assertNotIn("N1[", enriched)

    def test_interface_topic_is_rejected_before_saving_notes(self):
        response = self.client.post(
            "/api/syllabus/explain",
            json={
                "topic": "AI Summarizer Upload PDF DOCX Summary Result Choose File No file chosen",
                "language": "en",
            },
        )

        self.assertEqual(response.status_code, 422)
        self.assertIn("interface text", response.get_json()["message"])
        with self.app.app_context():
            self.assertEqual(Notes.query.count(), 0)

    def test_real_process_text_gets_a_meaningful_flowchart(self):
        process_text = (
            "The water cycle is a process with four stages. "
            "Evaporation changes liquid water into vapor. "
            "Condensation forms clouds. Precipitation returns water to Earth."
        )

        enriched = enrich_syllabus_study_aids("Core idea", process_text)

        self.assertIn("Diagram / flowchart:", enriched)
        self.assertIn("Evaporation changes liquid water into vapor", enriched)
        self.assertNotIn("Choose File", enriched)


if __name__ == "__main__":
    unittest.main()
