import unittest

from backend.local_ai import generate_notes, generate_quiz
from backend.summarizer import generate_summary


class SummaryTopicGroupingTest(unittest.TestCase):
    def test_generate_summary_groups_related_topics_for_readability(self):
        text = """
        Introduction
        This chapter explains the basics of computer science and how it is used in everyday software.

        Data Structures
        Arrays store values in a fixed order and allow fast index-based access.
        Lists can grow dynamically and support insertion and removal of items.
        Stacks follow last-in-first-out order for undo operations and browser history.

        Algorithms
        Sorting arranges items in a sequence using comparison rules.
        Searching finds a value in a collection using a step-by-step method.
        Algorithms help solve repeated tasks efficiently and predictably.

        Data Structures
        Trees connect nodes in a hierarchy for fast searching and organization.
        Graphs represent relationships between connected entities in networks.
        Queues follow first-in-first-out order for task scheduling and customer service.

        Algorithms
        Recursion solves a problem by breaking it into smaller versions of itself.
        Dynamic programming stores intermediate results to avoid repeated work.
        Hashing maps keys to values for quick lookups in large datasets.
        """

        summary = generate_summary(text, language="en")

        self.assertIn("## Introduction", summary)
        self.assertIn("## Data Structures", summary)
        self.assertIn("## Algorithms", summary)
        self.assertIn("## Key points", summary)
        self.assertIn("Data Structures", summary)
        self.assertIn("Algorithms", summary)

    def test_generate_summary_infers_concept_headings_without_source_headings(self):
        text = (
            "Photosynthesis is the process plants use to make food from sunlight. "
            "It takes place mainly in chloroplasts.\n\n"
            "Respiration is the process cells use to release energy from food. "
            "It can occur aerobically or anaerobically."
        )

        summary = generate_summary(text, language="en")

        self.assertIn("## Photosynthesis", summary)
        self.assertIn("## Respiration", summary)

    def test_generate_summary_rejects_application_interface_text(self):
        with self.assertRaisesRegex(ValueError, "interface text"):
            generate_summary(
                "AI Summarizer Upload PDF DOCX Summary Result Choose File No file chosen",
                language="en",
            )

    def test_generate_summary_and_notes_use_requested_language_metadata(self):
        text = """
        Introduction
        Machine learning helps systems learn patterns from data.

        Data Structures
        Arrays store values in order, while trees organize linked information.
        """

        summary = generate_summary(text, language="hi")
        notes = generate_notes(text, max_bullets=3, language="hi")

        self.assertTrue(any(token in summary for token in ["## परिचय", "## मुख्य बिंदु", "## Overview"]))
        self.assertTrue(any(token in notes for token in ["अध्ययन नोट्स", "Study Notes", "मुख्य अवधारणाएँ", "Key Concepts"]))

    def test_generate_quiz_uses_distinct_correct_answers_per_question(self):
        text = (
            "Photosynthesis is the process plants use to make food from sunlight. "
            "A triangle has three sides. "
            "Water boils at 100 degrees Celsius. "
            "The Pythagorean theorem is a formula for right triangles."
        )

        quiz = generate_quiz(text, questions=5)
        self.assertGreaterEqual(len(quiz), 5)

        correct_answers = []
        for question in quiz:
            answer_key = question["answer"]
            answer_index = ord(answer_key) - 65
            self.assertLess(answer_index, len(question["options"]))
            correct_answers.append(question["options"][answer_index])

        self.assertEqual(len(correct_answers), len(set(correct_answers)))


if __name__ == "__main__":
    unittest.main()
