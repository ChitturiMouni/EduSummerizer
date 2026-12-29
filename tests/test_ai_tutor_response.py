import unittest
import os
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("EDUSUMMERIZER_DATABASE_URI", "sqlite:///test_ai_tutor.db")
from app import app
from database.models import User, db


class AITutorResponseTest(unittest.TestCase):
    def setUp(self):
        self.app = app
        self.app.config.update(TESTING=True, SQLALCHEMY_DATABASE_URI="sqlite://")
        self.client = self.app.test_client()
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.create_all()
            user = User(name="Test Student", email="student_ai@example.com", role="student", mobile="9876543210")
            user.set_password("ValidPass@123")
            db.session.add(user)
            db.session.commit()
            self.user_id = user.id

    def test_answer_question_is_specific_for_common_educational_queries(self):
        from backend.local_ai import answer_question

        checks = [
            ("hello what is AI", ["artificial intelligence", "intelligence"]),
            ("numpy in Python", ["numpy", "array"]),
            ("explain HTML", ["html", "web page", "structure"]),
            ("what is a loop", ["loop", "repeat", "iteration"]),
        ]

        for question, required in checks:
            answer = answer_question(question)
            text = answer.lower()
            self.assertTrue(any(token in text for token in required), f"Question {question!r} produced generic or missing answer: {answer}")
            self.assertNotIn("i am a local study assistant", text)
            self.assertNotIn("here is a simple study answer", text)

    def test_chat_api_returns_separate_roadmap_and_answer_fields(self):
        with self.client.session_transaction() as session:
            session["user_id"] = self.user_id
            session["role"] = "student"

        response = self.client.post("/api/chat", json={"message": "what is a loop"})
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertIn("roadmap", data)
        self.assertIn("answer", data)
        self.assertTrue(data["roadmap"])
        self.assertTrue(data["answer"])
        self.assertNotIn("I am a local study assistant", data["answer"].lower())

    def test_chat_history_persists_reloads_and_clears_for_logged_in_user(self):
        with self.client.session_transaction() as session:
            session["user_id"] = self.user_id
            session["role"] = "student"

        with patch("backend.chatbot.chatbot_service", return_value=(True, "A loop repeats instructions.")):
            sent = self.client.post("/api/chat", json={"message": "What is a loop?"})

        self.assertEqual(sent.status_code, 200)
        self.assertTrue(sent.get_json()["history_saved"])

        loaded = self.client.get("/api/chat/history")
        self.assertEqual(loaded.status_code, 200)
        self.assertEqual(len(loaded.get_json()["history"]), 1)
        self.assertEqual(loaded.get_json()["history"][0]["question"], "What is a loop?")
        self.assertIn("repeats instructions", loaded.get_json()["history"][0]["answer"])

        cleared = self.client.delete("/api/chat/clear")
        self.assertEqual(cleared.status_code, 200)
        self.assertTrue(cleared.get_json()["success"])
        self.assertEqual(self.client.get("/api/chat/history").get_json()["history"], [])

    def test_open_ended_question_uses_general_ai_fallback(self):
        response = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="It means the current subject or idea being discussed."))]
        )
        client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=lambda **kwargs: response)
            )
        )

        with patch("backend.ai_client.get_client", return_value=client), patch("backend.ai_client.get_model", return_value="test-model"):
            with self.client.session_transaction() as session:
                session["user_id"] = self.user_id
                session["role"] = "student"
            result = self.client.post("/api/chat", json={"message": "what is this"})

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.get_json()["answer"], "It means the current subject or idea being discussed.")


if __name__ == '__main__':
    unittest.main()
