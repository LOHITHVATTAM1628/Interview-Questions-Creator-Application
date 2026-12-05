import unittest

from src.question_parser import parse_questions


class ParseQuestionsTests(unittest.TestCase):
    def test_extracts_all_question_types_from_markdown_table(self):
        output = """
## Topic
| # | Type | Question |
|---|---|---|
| **1-MC** | MC | Which approach is correct? A. First B. Second |
| **2-T/F** | T/F | A rational agent considers its performance measure |
| **3-SA** | SA | **Explain** the interaction cycle |
| **4-FIB** | FIB | An agent perceives its environment using _____ |
| **5-CODE** | CODE | Write a short function to reverse a string |
"""

        questions = parse_questions(output)

        self.assertEqual(len(questions), 5)
        self.assertIn("A rational agent considers its performance measure", questions)
        self.assertIn("Write a short function to reverse a string", questions)

    def test_falls_back_to_numbered_plain_text_questions(self):
        output = """
# Practice questions
1. What is a rational agent?
**2-T/F** An agent acts on its environment
Ignore this introductory sentence.
"""

        self.assertEqual(
            parse_questions(output),
            ["What is a rational agent?", "An agent acts on its environment"],
        )

    def test_deduplicates_repeated_table_questions(self):
        output = """
| # | Type | Question |
|---|---|---|
| 1 | SA | What is an agent? |
| # | Type | Question |
|---|---|---|
| 1 | SA | What is an agent? |
"""

        self.assertEqual(parse_questions(output), ["What is an agent?"])

    def test_returns_empty_for_output_without_questions(self):
        self.assertEqual(parse_questions("A topic summary without questions."), [])


if __name__ == "__main__":
    unittest.main()
