"""Unit tests for Stage 4A.4 safe AST BODMAS expression engine."""

import json
import unittest

from calculator.expression_engine import (
    MAX_AST_NODES,
    MAX_EXPRESSION_LENGTH,
    MAX_LITERAL_VALUE,
    MAX_NESTING_DEPTH,
    evaluate_expression,
)
from calculator.models import CalculationResult


class TestExpressionEngine(unittest.TestCase):
    def test_all_supported_operators(self):
        cases = [
            ("10 + 5", 15.0, "15"),
            ("10 - 5", 5.0, "5"),
            ("10 * 5", 50.0, "50"),
            ("10 × 5", 50.0, "50"),
            ("10 / 4", 2.5, "2.5"),
            ("10 ÷ 4", 2.5, "2.5"),
            ("10 // 3", 3.0, "3"),
            ("10 % 3", 1.0, "1"),
            ("2 ** 5", 32.0, "32"),
            ("2 ^ 5", 32.0, "32"),
            ("10 − 4", 6.0, "6"),
        ]
        for expr, expected_num, expected_fmt in cases:
            with self.subTest(expr=expr):
                res = evaluate_expression(expr)
                self.assertEqual(res.result, expected_num)
                self.assertEqual(res.formatted_result, expected_fmt)

    def test_bodmas_precedence_and_associativity(self):
        self.assertEqual(evaluate_expression("10 + 5 * 2").result, 20.0)
        self.assertEqual(evaluate_expression("20 - 10 / 2").result, 15.0)
        self.assertEqual(evaluate_expression("2 * 3 ^ 2").result, 18.0)
        # Right-associative exponentiation: 2^(3^2) = 2^9 = 512
        self.assertEqual(evaluate_expression("2 ^ 3 ^ 2").result, 512.0)
        # Unary minus binds looser than power: -(2^2) = -4, (-2)^2 = 4
        self.assertEqual(evaluate_expression("-2 ^ 2").result, -4.0)
        self.assertEqual(evaluate_expression("(-2) ^ 2").result, 4.0)

    def test_nested_parentheses(self):
        res = evaluate_expression("((2 + 3) * (4 - 1)) ^ 2")
        self.assertEqual(res.result, 225.0)
        self.assertEqual(res.formatted_result, "225")

    def test_negative_decimal_and_unary_values(self):
        self.assertEqual(evaluate_expression("-5 + 2.5").result, -2.5)
        self.assertEqual(evaluate_expression("+(3.5)").result, 3.5)
        self.assertEqual(evaluate_expression("-(3 + 4)").result, -7.0)
        self.assertEqual(evaluate_expression("0.1 + 0.2").formatted_result, "0.3")
        self.assertEqual(evaluate_expression("-0").result, 0.0)
        self.assertEqual(evaluate_expression("42").formatted_result, "42")
        self.assertEqual(evaluate_expression("-5").formatted_result, "-5")

    def test_powers_and_roots_via_exponent(self):
        self.assertEqual(evaluate_expression("2 ^ -3").result, 0.125)
        self.assertEqual(evaluate_expression("9 ^ 0.5").result, 3.0)
        self.assertEqual(evaluate_expression("16 ^ (1 / 4)").result, 2.0)

        with self.assertRaisesRegex(ValueError, "zero to a negative power"):
            evaluate_expression("0 ^ -1")
        with self.assertRaisesRegex(ValueError, "negative number"):
            evaluate_expression("(-4) ^ 0.5")

    def test_zero_division_and_modulo(self):
        with self.assertRaisesRegex(ValueError, "divide by zero"):
            evaluate_expression("10 / 0")
        with self.assertRaisesRegex(ValueError, "divide by zero"):
            evaluate_expression("10 // 0")
        with self.assertRaisesRegex(ValueError, "modulo by zero"):
            evaluate_expression("10 % 0")
        with self.assertRaisesRegex(ValueError, "divide by zero"):
            evaluate_expression("10 / (5 - 5)")

    def test_invalid_syntax(self):
        bad_syntax = [
            "",
            "   ",
            "10 +",
            "()",
            "((2 + 3)",
            "(2 + 3))",
            "2 3",
            "1; 2",
        ]
        for expr in bad_syntax:
            with self.subTest(expr=expr):
                with self.assertRaises(ValueError):
                    evaluate_expression(expr)

        with self.assertRaisesRegex(ValueError, "string"):
            evaluate_expression(123)

    def test_unsupported_ast_nodes_and_malicious_expressions(self):
        rejected = [
            "x + 1",
            "sqrt(16)",
            "abs(-5)",
            "[1, 2]",
            "{'a': 1}",
            "'hello'",
            "True + 1",
            "False * 5",
            "None",
            "1j + 2",
            "a.b",
            "1 < 2",
            "1 and 2",
            "lambda x: x",
            "__import__('os').system('echo hi')",
            "eval('1 + 1')",
            "exec('x = 1')",
            "open('file.txt')",
            "(lambda: 1)()",
            "().__class__.__bases__",
        ]
        for expr in rejected:
            with self.subTest(expr=expr):
                with self.assertRaises(ValueError):
                    evaluate_expression(expr)

    def test_security_limits(self):
        # Expression length limit
        with self.assertRaisesRegex(ValueError, "too long"):
            evaluate_expression("1+" * (MAX_EXPRESSION_LENGTH // 2) + "1")

        # Parenthesis depth limit
        deep_parens = "(" * (MAX_NESTING_DEPTH + 1) + "1" + ")" * (MAX_NESTING_DEPTH + 1)
        with self.assertRaisesRegex(ValueError, "too deep"):
            evaluate_expression(deep_parens)

        # AST nesting depth limit without parentheses
        deep_chain = " + ".join(["1"] * (MAX_NESTING_DEPTH + 2))
        with self.assertRaisesRegex(ValueError, "too deep"):
            evaluate_expression(deep_chain)

        # AST node count limit
        many_nodes = " + ".join(["1"] * 10)
        with self.assertRaisesRegex(ValueError, "too complex"):
            evaluate_expression(many_nodes, max_nodes=5)

        # Literal magnitude limit
        too_big_literal = f"{int(MAX_LITERAL_VALUE)}0"
        with self.assertRaisesRegex(ValueError, "maximum allowed size"):
            evaluate_expression(too_big_literal)

        # Exponent limit and float overflow
        with self.assertRaisesRegex(ValueError, "Exponent is out of range"):
            evaluate_expression("2 ^ 1001")
        with self.assertRaisesRegex(ValueError, "overflow"):
            evaluate_expression("10 ^ 400")

    def test_step_by_step_order_and_accuracy(self):
        # Example from specification: 10 + 5 * 2
        res = evaluate_expression("10 + 5 * 2")
        self.assertEqual(len(res.steps), 2)
        self.assertIn("Multiply 5 × 2 = 10.", res.steps[0])
        self.assertIn("Add 10 + 10 = 20.", res.steps[1])

        # Innermost brackets evaluated first: (10 + 5) * 2
        res_paren = evaluate_expression("(10 + 5) * 2")
        self.assertEqual(len(res_paren.steps), 2)
        self.assertIn("Add 10 + 5 = 15.", res_paren.steps[0])
        self.assertIn("Multiply 15 × 2 = 30.", res_paren.steps[1])

        # Compound brackets: ((2 + 3) * (4 - 1))
        res_comp = evaluate_expression("((2 + 3) * (4 - 1))")
        self.assertEqual(len(res_comp.steps), 3)
        self.assertIn("Add 2 + 3 = 5.", res_comp.steps[0])
        self.assertIn("Subtract 4 - 1 = 3.", res_comp.steps[1])
        self.assertIn("Multiply 5 × 3 = 15.", res_comp.steps[2])

        # Negation of compound expression (no double parens in step_records)
        res_neg = evaluate_expression("-(3 + 4)")
        self.assertEqual(len(res_neg.steps), 2)
        self.assertIn("Add 3 + 4 = 7.", res_neg.steps[0])
        self.assertIn("Negate 7 = -7.", res_neg.steps[1])
        self.assertEqual(res_neg.details["step_records"][1]["expression"], "-7")

        # Negation of a negative sub-expression must use single parens, never "-((-3))"
        res_double_neg = evaluate_expression("-(2 - 5)")
        self.assertEqual(res_double_neg.result, 3.0)
        self.assertEqual(res_double_neg.details["step_records"][1]["expression"], "-(-3)")
        self.assertIn("Negate (-3) = 3.", res_double_neg.steps[1])

        res_triple_neg = evaluate_expression("-(-(-3 + 1))")
        self.assertEqual(res_triple_neg.result, -2.0)
        self.assertEqual(res_triple_neg.details["step_records"][1]["expression"], "-(-2)")
        self.assertEqual(res_triple_neg.details["step_records"][2]["expression"], "-2")

        # Negative right-hand operands wrapped clearly in parentheses
        res_neg_rhs = evaluate_expression("(-5) + (-3)")
        self.assertIn("Add -5 + (-3) = -8.", res_neg_rhs.steps[0])
        res_neg_pow = evaluate_expression("2 ^ (-3)")
        self.assertIn("Power 2^(-3) = 0.125.", res_neg_pow.steps[0])

        # Single literal still produces a clean truthful step
        res_lit = evaluate_expression("42")
        self.assertEqual(len(res_lit.steps), 1)
        self.assertIn("**42**", res_lit.steps[0])

    def test_calculation_result_fields_and_serialization(self):
        res = evaluate_expression("(2 + 3) ^ 2")
        self.assertIsInstance(res, CalculationResult)
        self.assertEqual(res.kind, "expression")
        # Original expression must be preserved verbatim (with '^', not '**')
        self.assertEqual(res.expression, "(2 + 3) ^ 2")
        self.assertEqual(res.details["normalized_expression"], "(2 + 3) ** 2")
        self.assertEqual(res.result, 25.0)
        self.assertEqual(res.formatted_result, "25")
        self.assertEqual(res.details["result_meaning"], "expression_value")
        self.assertEqual(res.details["float_result"], "25.0")
        self.assertNotIn("exact_result", res.details)
        self.assertEqual(res.details["precision"], "float")
        self.assertEqual(res.details["step_count"], 2)
        self.assertEqual(res.source, "local")
        self.assertIsNone(res.graph_spec)

        payload = json.loads(json.dumps(res.to_dict()))
        self.assertEqual(payload["kind"], "expression")
        self.assertEqual(payload["expression"], "(2 + 3) ^ 2")
        self.assertEqual(payload["details"]["float_result"], "25.0")
        self.assertEqual(payload["details"]["step_records"][-1]["result"], 25.0)

    def test_scientific_notation_formatting_for_extreme_values(self):
        huge = evaluate_expression("1e100 ^ 3")
        self.assertEqual(huge.formatted_result, "1e+300")
        self.assertEqual(huge.details["float_result"], "1e+300")
        self.assertNotIn("0000000000000000", huge.steps[0])

        tiny = evaluate_expression("1e-6 * 1e-6")
        self.assertEqual(tiny.formatted_result, "1e-12")
        self.assertIn("1e-12", tiny.steps[0])

        # Normal student-sized values keep standard non-scientific formatting
        normal = evaluate_expression("1000 * 1000")
        self.assertEqual(normal.formatted_result, "1000000")

    def test_configurable_limit_validation(self):
        bad_limits = [True, False, 0, -1, 10.5, "10", None]
        for bad in bad_limits:
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, "max_length"):
                    evaluate_expression("1 + 1", max_length=bad)
                with self.assertRaisesRegex(ValueError, "max_nodes"):
                    evaluate_expression("1 + 1", max_nodes=bad)
                with self.assertRaisesRegex(ValueError, "max_depth"):
                    evaluate_expression("1 + 1", max_depth=bad)

    def test_harmless_whitespace_and_newlines_accepted_safely(self):
        res = evaluate_expression("10 \t+\n 5 × 2")
        self.assertEqual(res.result, 20.0)
        self.assertEqual(res.formatted_result, "20")
        self.assertEqual(res.details["normalized_expression"], "10 + 5 * 2")

        # Invalid syntax and malicious payloads with newlines remain rejected
        for bad in ("1\n2", "x\n+\n1", "eval(\n'1+1'\n)"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    evaluate_expression(bad)


if __name__ == "__main__":
    unittest.main()
