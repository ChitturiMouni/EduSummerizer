import unittest
from unittest.mock import patch

from backend.notes_generator import generate_ai_notes


class NotesGenerationContractTest(unittest.TestCase):
    def test_each_topic_gets_selected_marks_and_topic_specific_content(self):
        source = """# UNIT-I: BASICS

## 1. Linear Perceptron
A linear perceptron separates two classes using a linear decision boundary.

## 2. Thresholding Logic
Thresholding converts a weighted input into a binary output.
"""

        notes = generate_ai_notes(source, marks=3)

        self.assertEqual(notes.count("Answer (3 marks):"), 2)
        self.assertIn("## Linear Perceptron", notes)
        self.assertIn("## Thresholding Logic", notes)
        self.assertIn("Linear Perceptron: A linear perceptron", notes)
        self.assertIn("Thresholding Logic: Thresholding converts", notes)

    def test_heading_only_topic_reports_insufficient_source_instead_of_inventing(self):
        source = """# UNIT-II: TOPICS

## 1. Unknown Course Topic
"""

        with patch("backend.notes_generator._ai_topic_points", return_value=[]):
            notes = generate_ai_notes(source, marks=5)

        self.assertIn("Insufficient information in the provided source", notes)
        self.assertNotIn("Adam combines momentum", notes)
        self.assertNotIn("No formula or rule was provided", notes)
        self.assertNotIn("No numeric problem was provided", notes)

    def test_known_heading_variants_use_topic_explanations(self):
        source = """# UNIT-II: OPTIMIZATION

    ## Thresholding logic
    Thresholding converts a weighted input into a binary output.

    ## auto encoders
    An autoencoder learns to reconstruct its input through a compressed latent representation.

    ## Bidirectional LSTMs
    A bidirectional LSTM reads a sequence from left to right and right to left.
"""

        notes = generate_ai_notes(source, marks=5)

        self.assertIn("Thresholding converts a weighted input", notes)
        self.assertIn("An autoencoder learns to reconstruct its input", notes)
        self.assertIn("A bidirectional LSTM reads a sequence", notes)
        self.assertNotIn("Insufficient information in the supplied material", notes)

    def test_numeric_expression_has_verified_solution(self):
        source = """# UNIT-I: MATH

## 1. Weighted Sum
Calculate x = 2 + 3.
"""

        notes = generate_ai_notes(source, marks=5)

        self.assertIn("2 + 3 = 5 (verified)", notes)

    def test_instruction_style_topic_gets_requested_topic_explanation(self):
        python_points = [
            "Python is a high-level programming language with readable syntax.",
            "Python programs use variables, data types, conditions, and loops.",
            "Functions organize reusable logic in Python.",
        ]
        with patch("backend.notes_generator._ai_topic_points", return_value=python_points):
            notes = generate_ai_notes("explain python", marks=5)

        self.assertIn("## python", notes)
        self.assertIn("Python is a high-level programming language", notes)
        self.assertIn("Functions organize reusable logic in Python", notes)
        self.assertNotIn("Insufficient information in the supplied material", notes)

    def test_plain_topic_has_no_fake_unit_or_diagram_and_does_not_repeat_points(self):
        points = [
            "Python is a programming language with readable syntax.",
            "Variables store values such as numbers, text, and collections.",
            "Functions group reusable instructions.",
        ]
        with patch("backend.notes_generator._ai_topic_points", return_value=points):
            notes = generate_ai_notes("Python", marks=5)

        self.assertNotIn("# Unit 1", notes)
        self.assertNotIn("Diagram / flowchart:", notes)
        self.assertEqual(notes.count("Variables store values"), 1)

    def test_higher_marks_include_more_distinct_source_points(self):
        source = """Python uses variables to store values. Functions group reusable instructions. Loops repeat instructions. Modules organize code. Testing checks behavior. Documentation explains usage."""

        concise = generate_ai_notes(source, marks=5)
        detailed = generate_ai_notes(source, marks=10)

        self.assertGreater(len(detailed), len(concise))
        self.assertIn("Modules organize code", detailed)

    def test_related_topics_keep_distinct_source_based_answers(self):
        source = """# Unit I: Neural Models

## Thresholding Logic
Thresholding converts a weighted input into a binary output. The output is 1 when the input reaches the threshold and 0 otherwise.

## Linear Perceptron
A linear perceptron separates two classes using a linear decision boundary. It cannot represent XOR because XOR is not linearly separable.

## Perceptron Learning Algorithm
The perceptron predicts using a weighted sum and step activation. When a prediction is wrong, weights and bias are updated using the learning rate and error.
"""

        notes = generate_ai_notes(source, marks=5)

        self.assertIn("Thresholding converts a weighted input", notes)
        self.assertIn("separates two classes using a linear decision boundary", notes)
        self.assertIn("weights and bias are updated using the learning rate", notes)
        self.assertNotIn("- Thresholding Logic: Thresholding Logic", notes)
        self.assertNotIn("- Linear Perceptron: Linear Perceptron", notes)
        self.assertNotIn("- Perceptron Learning Algorithm: Perceptron Learning Algorithm", notes)

    def test_unit_topic_subtopic_hierarchy_is_preserved(self):
        source = """# Unit II: Python

## Functions
### Parameters
Parameters receive values passed into a function.

### Return values
Return values send a result back to the caller.
"""

        notes = generate_ai_notes(source, marks=5)

        self.assertIn("# Unit 2", notes)
        self.assertIn("## Functions", notes)
        self.assertIn("### Parameters", notes)
        self.assertIn("### Return values", notes)
        self.assertIn("Parameters receive values", notes)
        self.assertIn("Return values send a result", notes)

    def test_contiguous_numbered_topics_keep_their_own_source(self):
        source = """UNIT-I: BASICS
1. First Topic
First topic facts are present here.
2. Second Topic
Second topic facts are present here.
"""

        notes = generate_ai_notes(source, marks=5)

        self.assertIn("# Unit 1: BASICS", notes)
        self.assertIn("First topic facts are present here", notes)
        self.assertIn("Second topic facts are present here", notes)
        self.assertEqual(notes.count("Answer (5 marks):"), 2)

    def test_roman_numeral_unit_heading_is_not_treated_as_topic_content(self):
        source = """I: Basics- Biological Neuron

Idea of computational units

McCulloch-Pitts unit

Thresholding logic

Linear Perceptron

Perceptron Learning Algorithm
"""

        notes = generate_ai_notes(source, marks=5)

        self.assertIn("# Unit 1: Basics- Biological Neuron", notes)
        self.assertIn("## Idea of computational units", notes)
        self.assertIn("## McCulloch-Pitts unit", notes)
        self.assertNotIn("Basics- Biological Neuron: Basics- Biological Neuron", notes)
        self.assertEqual(notes.count("Insufficient information in the provided source"), 5)

    def test_repeated_topic_headings_are_not_skipped(self):
        source = """# Unit I: Review
## Definitions
The first definition is stated here.

## Definitions
The second definition is stated here.
"""

        notes = generate_ai_notes(source, marks=5)

        self.assertEqual(notes.count("## Definitions"), 2)
        self.assertIn("The first definition is stated here", notes)
        self.assertIn("The second definition is stated here", notes)

    def test_direct_programming_request_returns_answer_not_topic_definition(self):
        answer = """```python
n = int(input())
total = n * (n + 1) // 2
print(total)
```

The formula adds the integers from 1 through n in constant time."""
        with patch("backend.notes_generator._ai_direct_answer", return_value=answer) as generator:
            notes = generate_ai_notes("create a python program sum of n numbers", marks=10)

        generator.assert_called_once()
        self.assertIn("Answer (10 marks):", notes)
        self.assertIn("n * (n + 1) // 2", notes)
        self.assertNotIn("Definition: create a python program sum of n numbers", notes)
        self.assertNotIn("Define create a python program sum of n numbers", notes)


if __name__ == "__main__":
    unittest.main()
