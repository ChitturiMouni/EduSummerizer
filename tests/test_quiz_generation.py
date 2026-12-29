import unittest
from unittest.mock import patch

from backend.local_ai import generate_quiz


class QuizGenerationTest(unittest.TestCase):
    def test_direct_explain_prompt_uses_subject_not_literal_instruction(self):
        with patch(
            "backend.local_ai.answer_question",
            return_value=(
                "Machine learning is a branch of artificial intelligence that learns patterns from data "
                "to make predictions or decisions."
            ),
        ):
            quiz = generate_quiz("explain machine learning", questions=8)

        self.assertEqual(len(quiz), 8)
        self.assertTrue(all("machine learning" in item["question"].lower() for item in quiz))
        self.assertTrue(all("the topic" not in item["question"].lower() for item in quiz))
        self.assertTrue(any("learns patterns from data" in option for item in quiz for option in item["options"]))
        self.assertTrue(all("explain machine learning" not in option.lower() for item in quiz for option in item["options"]))


if __name__ == "__main__":
    unittest.main()
