"""Regression tests for Stage 2 rule-based natural-language parser."""

import unittest

from calculator.nlp_parser import (
    extract_numbers,
    looks_like_math_request,
    parse_math_request,
    to_float,
)
from calculator.operations import calculate, format_number


class TestNLPParser(unittest.TestCase):
    def test_valid_natural_language_and_symbol_requests(self):
        cases = [
            # Core Stage 2 examples
            ("Calculate 25 plus 35", "addition", 25.0, 35.0, "60"),
            ("Multiply 12 by 8", "multiplication", 12.0, 8.0, "96"),
            ("Divide 100 by 4", "division", 100.0, 4.0, "25"),
            ("Subtract 25 from 90", "subtraction", 90.0, 25.0, "65"),
            # Extra English phrasings
            ("What is 25 plus 35?", "addition", 25.0, 35.0, "60"),
            ("Add 10 and 5", "addition", 10.0, 5.0, "15"),
            ("Add 10 to 5", "addition", 10.0, 5.0, "15"),
            ("Please find the sum of 4.5 and 5.5.", "addition", 4.5, 5.5, "10"),
            ("Take 15 away from 40", "subtraction", 40.0, 15.0, "25"),
            ("Take away 15 from 40", "subtraction", 40.0, 15.0, "25"),
            ("5 less than 20", "subtraction", 20.0, 5.0, "15"),
            ("25 subtracted from 90", "subtraction", 90.0, 25.0, "65"),
            ("Difference between 90 and 25", "subtraction", 90.0, 25.0, "65"),
            ("90 minus 25", "subtraction", 90.0, 25.0, "65"),
            ("12 times 8", "multiplication", 12.0, 8.0, "96"),
            ("12 multiplied by 8", "multiplication", 12.0, 8.0, "96"),
            ("Product of 6 and 7", "multiplication", 6.0, 7.0, "42"),
            ("100 divided by 4", "division", 100.0, 4.0, "25"),
            ("Quotient of 20 and 5", "division", 20.0, 5.0, "4"),
            ("Can you divide 15 by 4?", "division", 15.0, 4.0, "3.75"),
            # Symbols, negatives, decimals, commas
            ("25 + 35", "addition", 25.0, 35.0, "60"),
            ("90-25", "subtraction", 90.0, 25.0, "65"),
            ("-90 - -25", "subtraction", -90.0, -25.0, "-65"),
            ("12x8", "multiplication", 12.0, 8.0, "96"),
            ("12 x 8", "multiplication", 12.0, 8.0, "96"),
            ("12 × 8", "multiplication", 12.0, 8.0, "96"),
            ("12 * -2.5", "multiplication", 12.0, -2.5, "-30"),
            ("100 / 4", "division", 100.0, 4.0, "25"),
            ("15 ÷ 4", "division", 15.0, 4.0, "3.75"),
            ("1,000 + 2,500", "addition", 1000.0, 2500.0, "3500"),
            ("0.1 + 0.2", "addition", 0.1, 0.2, "0.3"),
        ]

        for text, exp_op, exp_a, exp_b, exp_fmt in cases:
            with self.subTest(text=text):
                parsed = parse_math_request(text)
                self.assertIsNotNone(parsed)
                self.assertEqual(parsed["operation"], exp_op)
                self.assertEqual(parsed["first_number"], exp_a)
                self.assertEqual(parsed["second_number"], exp_b)
                result = calculate(
                    parsed["operation"], parsed["first_number"], parsed["second_number"]
                )
                self.assertEqual(format_number(result), exp_fmt)

    def test_division_by_zero_parses_for_operations_guard(self):
        parsed = parse_math_request("Divide 100 by 0")
        self.assertEqual(
            parsed,
            {"operation": "division", "first_number": 100.0, "second_number": 0.0},
        )
        with self.assertRaises(ValueError):
            calculate(
                parsed["operation"], parsed["first_number"], parsed["second_number"]
            )

    def test_invalid_or_unsupported_inputs_return_none(self):
        invalid_cases = [
            "",
            "   ",
            "hello",
            "1",
            "Addition",
            "square root of 16",
            "add twenty and five",
            "2 + 3 * 4",
            "add 1, 2, and 3",
            "90-25-10",
            "1.2.3 + 4",
            "minus 5 and 3",
            "12 hex 8",
        ]
        for text in invalid_cases:
            with self.subTest(text=text):
                self.assertIsNone(parse_math_request(text))

    def test_helper_functions(self):
        self.assertEqual(extract_numbers("2 + 3 * 4"), ["2", "3", "4"])
        self.assertEqual(extract_numbers("1,000 + 2,500"), ["1,000", "2,500"])
        self.assertTrue(looks_like_math_request("2 + 3 * 4"))
        self.assertFalse(looks_like_math_request("good morning"))
        self.assertEqual(to_float("1,250.5"), 1250.5)
        self.assertIsNone(to_float("nan"))
        self.assertIsNone(to_float("inf"))
        self.assertIsNone(to_float("abc"))


if __name__ == "__main__":
    unittest.main()
