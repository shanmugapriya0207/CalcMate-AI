"""Unit tests for Stage 4A.5 safe mathematical graphing engine."""

import json
import math
import unittest

from calculator.graphing import (
    DEFAULT_NUM_POINTS,
    MAX_EXPRESSION_LENGTH,
    MAX_LITERAL_VALUE,
    MAX_NESTING_DEPTH,
    MAX_NUM_POINTS,
    MAX_X_MAGNITUDE,
    generate_graph_data,
)
from calculator.models import CalculationResult


class TestGraphingEngine(unittest.TestCase):
    def _point_at_x(self, result, target_x):
        for pt in result.graph_spec["points"]:
            if math.isclose(pt["x"], target_x, abs_tol=1e-9):
                return pt["y"]
        self.fail(f"No sampled point found near x={target_x}")

    def test_linear_quadratic_cubic_and_prefixes(self):
        lin = generate_graph_data("y = 2x + 3", -5, 5, 11)
        self.assertIsInstance(lin, CalculationResult)
        self.assertEqual(lin.kind, "graph")
        self.assertIsNone(lin.result)
        self.assertEqual(lin.expression, "y = 2x + 3")
        self.assertEqual(self._point_at_x(lin, 0), 3.0)
        self.assertEqual(self._point_at_x(lin, 5), 13.0)
        self.assertFalse(lin.graph_spec["has_gaps"])

        quad = generate_graph_data("f(x) = x^2 - 4", -4, 4, 9)
        self.assertEqual(self._point_at_x(quad, 0), -4.0)
        self.assertEqual(self._point_at_x(quad, 2), 0.0)
        self.assertEqual(self._point_at_x(quad, -2), 0.0)
        self.assertEqual(quad.graph_spec["y_min"], -4.0)
        self.assertEqual(quad.graph_spec["y_max"], 12.0)

        cubic = generate_graph_data("x^3 - x", -2, 2, 5)
        self.assertEqual(self._point_at_x(cubic, -2), -6.0)
        self.assertEqual(self._point_at_x(cubic, 0), 0.0)
        self.assertEqual(self._point_at_x(cubic, 2), 6.0)

    def test_all_operators_and_unicode_and_whitespace(self):
        res = generate_graph_data("((x + 1) × 2) ÷ 2 − 1", -2, 2, 5)
        self.assertEqual(self._point_at_x(res, 2), 2.0)

        floor_res = generate_graph_data("x // 2", -2, 3, 6)
        self.assertEqual(self._point_at_x(floor_res, 3), 1.0)

        mod_res = generate_graph_data("x % 3", 0, 5, 6)
        self.assertEqual(self._point_at_x(mod_res, 4), 1.0)

        pow_res = generate_graph_data("x ** 2", -3, 3, 7)
        self.assertEqual(self._point_at_x(pow_res, -3), 9.0)

        unary_res = generate_graph_data("-x^2 + (+1)", -2, 2, 5)
        self.assertEqual(self._point_at_x(unary_res, 2), -3.0)

        ws_res = generate_graph_data("2x\n+\t1", -2, 2, 5)
        self.assertEqual(self._point_at_x(ws_res, 2), 5.0)

    def test_implicit_multiplication_preserves_function_names(self):
        cases = [
            ("2x", 3, 6.0),
            ("3(x+1)", 2, 9.0),
            ("(x+1)(x-1)", 3, 8.0),
            ("(x+1)2", 3, 8.0),
            ("x(x+1)", 3, 12.0),
            ("2sqrt(x)", 9, 6.0),
            ("2log10(x)", 10, 2.0),
            ("2sin(x)", 0, 0.0),
            ("2pi", 1, 2 * math.pi),
        ]
        for expr, x_val, expected_y in cases:
            with self.subTest(expr=expr):
                res = generate_graph_data(expr, 0, 10, 11)
                self.assertAlmostEqual(self._point_at_x(res, x_val), expected_y)

        # Ensure 'log10(x)' and 'sqrt(x)' stay intact in normalized expression
        self.assertIn("log10", generate_graph_data("log10(x)", 1, 10, 10).graph_spec["normalized_expression"])
        self.assertIn("sqrt", generate_graph_data("sqrt(x)", 0, 9, 10).graph_spec["normalized_expression"])

        # Space-separated numbers must remain invalid (not become 2 * 3)
        with self.assertRaises(ValueError):
            generate_graph_data("2 3")

    def test_allowlisted_functions_and_constants(self):
        res_sin = generate_graph_data("sin(x)", 0, math.pi, 3)
        self.assertAlmostEqual(self._point_at_x(res_sin, 0), 0.0, places=9)
        self.assertAlmostEqual(self._point_at_x(res_sin, math.pi / 2), 1.0, places=9)

        res_cos = generate_graph_data("cos(x)", 0, math.pi, 3)
        self.assertAlmostEqual(self._point_at_x(res_cos, 0), 1.0, places=9)
        self.assertAlmostEqual(self._point_at_x(res_cos, math.pi), -1.0, places=9)

        res_tan = generate_graph_data("tan(x)", -5, 5, 201)
        self.assertTrue(res_tan.graph_spec["has_gaps"])

        res_sqrt = generate_graph_data("sqrt(x)", 0, 16, 5)
        self.assertEqual(self._point_at_x(res_sqrt, 16), 4.0)

        # Negative cube roots must work cleanly
        res_cbrt = generate_graph_data("cbrt(x)", -27, 27, 7)
        self.assertEqual(self._point_at_x(res_cbrt, -27), -3.0)
        self.assertEqual(self._point_at_x(res_cbrt, 27), 3.0)
        self.assertFalse(res_cbrt.graph_spec["has_gaps"])

        res_abs = generate_graph_data("abs(x)", -5, 5, 11)
        self.assertEqual(self._point_at_x(res_abs, -5), 5.0)

        res_exp = generate_graph_data("exp(x)", 0, 2, 3)
        self.assertAlmostEqual(self._point_at_x(res_exp, 1), math.e)

        res_log = generate_graph_data("log(x)", 1, math.e, 2)
        self.assertAlmostEqual(self._point_at_x(res_log, math.e), 1.0)

        res_log10 = generate_graph_data("log10(x)", 1, 100, 2)
        self.assertAlmostEqual(self._point_at_x(res_log10, 100), 2.0)

        res_const = generate_graph_data("pi + e", -1, 1, 3)
        self.assertAlmostEqual(self._point_at_x(res_const, 0), math.pi + math.e)

    def test_domains_discontinuities_and_all_undefined(self):
        # 1/x across 0 -> exact None at x=0 and has_gaps=True
        inv = generate_graph_data("1/x", -10, 10, DEFAULT_NUM_POINTS)
        self.assertEqual(inv.graph_spec["sample_count"], 201)
        self.assertEqual(inv.graph_spec["valid_point_count"], 200)
        self.assertEqual(inv.graph_spec["undefined_point_count"], 1)
        self.assertTrue(inv.graph_spec["has_gaps"])
        self.assertIsNone(self._point_at_x(inv, 0.0))

        # Pole between sample points (denominator crosses zero)
        shifted = generate_graph_data("1/(x - 0.12345)", -1, 1, 21)
        self.assertTrue(shifted.graph_spec["has_gaps"])

        # sqrt(x) on [-5, 5] -> negatives are None
        sq = generate_graph_data("sqrt(x)", -5, 5, 11)
        self.assertIsNone(self._point_at_x(sq, -1.0))
        self.assertEqual(self._point_at_x(sq, 4.0), 2.0)
        self.assertTrue(sq.graph_spec["has_gaps"])

        # log(x) on [-2, 5] -> <=0 are None
        lg = generate_graph_data("log(x)", -2, 5, 8)
        self.assertIsNone(self._point_at_x(lg, 0.0))
        self.assertIsNone(self._point_at_x(lg, -1.0))
        self.assertTrue(lg.graph_spec["has_gaps"])

        # All sampled points undefined -> clear ValueError
        with self.assertRaisesRegex(ValueError, "All sampled points"):
            generate_graph_data("sqrt(x)", -10, -1, 11)

        with self.assertRaisesRegex(ValueError, "All sampled points"):
            generate_graph_data("log(x)", -10, 0, 11)

        # tan(pi/2) hits pole guard cleanly
        tan_pole = generate_graph_data("tan(x)", 0, math.pi, 3)
        self.assertIsNone(self._point_at_x(tan_pole, math.pi / 2))
        self.assertTrue(tan_pole.graph_spec["has_gaps"])

        # exp overflow becomes None gap instead of crashing
        exp_big = generate_graph_data("exp(x)", 0, 1000, 11)
        self.assertTrue(exp_big.graph_spec["has_gaps"])
        self.assertIsNone(self._point_at_x(exp_big, 1000.0))

    def test_range_and_sampling_validation(self):
        # Default range includes exact x=0 with 201 points
        default_res = generate_graph_data("x")
        self.assertEqual(default_res.graph_spec["sample_count"], DEFAULT_NUM_POINTS)
        self.assertEqual(default_res.graph_spec["x_min"], -10.0)
        self.assertEqual(default_res.graph_spec["x_max"], 10.0)
        self.assertEqual(self._point_at_x(default_res, 0.0), 0.0)

        for bad_min, bad_max in [
            (5, 5),
            (10, -10),
            (True, 10),
            (-10, False),
            (float("nan"), 10),
            (-10, float("inf")),
            ("0", 10),
            (-(MAX_X_MAGNITUDE + 1), 0),
            (0, MAX_X_MAGNITUDE + 1),
        ]:
            with self.subTest(bad_min=bad_min, bad_max=bad_max):
                with self.assertRaises(ValueError):
                    generate_graph_data("x", x_min=bad_min, x_max=bad_max)

        for bad_n in (0, 1, -5, MAX_NUM_POINTS + 1, True, 10.5, "10"):
            with self.subTest(bad_n=bad_n):
                with self.assertRaises(ValueError):
                    generate_graph_data("x", num_points=bad_n)

    def test_security_limits_and_malicious_expressions(self):
        bad_expressions = [
            "",
            "   ",
            "y = ",
            "z + 1",
            "y + 1",
            "xsin(x)",
            "eval('x')",
            "exec('x=1')",
            "__import__('os').system('echo hi')",
            "open('file.txt')",
            "sin(x, 2)",
            "sin(x=1)",
            "sin()",
            "abs(x, 1)",
            "[x, 1]",
            "{'x': 1}",
            "'x'",
            "True + x",
            "x.real",
            "x < 2",
            "lambda x: x",
            "1; x",
            "x^1001",
            "x^(1001)",
            f"{int(MAX_LITERAL_VALUE)}0 + x",
            "(" * (MAX_NESTING_DEPTH + 1) + "x" + ")" * (MAX_NESTING_DEPTH + 1),
            "x+" * (MAX_EXPRESSION_LENGTH // 2) + "1",
            "x + " * 40 + "1",
        ]
        for expr in bad_expressions:
            with self.subTest(expr=expr):
                with self.assertRaises(ValueError):
                    generate_graph_data(expr)

        # Non-string expression & invalid configurable limits
        with self.assertRaises(ValueError):
            generate_graph_data(123)
        with self.assertRaises(ValueError):
            generate_graph_data("x", max_length=0)
        with self.assertRaises(ValueError):
            generate_graph_data("x", max_nodes=True)
        with self.assertRaises(ValueError):
            generate_graph_data("x", max_depth=-1)

    def test_strict_json_serialization_with_gaps(self):
        res = generate_graph_data("1/x", -5, 5, 11)
        # Must succeed with allow_nan=False (no NaN / Infinity anywhere)
        serialized = json.dumps(res.to_dict(), allow_nan=False)
        parsed = json.loads(serialized)

        self.assertEqual(parsed["kind"], "graph")
        self.assertIsNone(parsed["result"])
        self.assertEqual(parsed["graph_spec"]["sample_count"], 11)
        self.assertEqual(parsed["graph_spec"]["valid_point_count"], 10)
        self.assertEqual(parsed["graph_spec"]["undefined_point_count"], 1)
        self.assertTrue(parsed["graph_spec"]["has_gaps"])
        self.assertEqual(len(parsed["graph_spec"]["points"]), 11)
        self.assertTrue(any(pt["y"] is None for pt in parsed["graph_spec"]["points"]))
        self.assertTrue(res.steps)

    def test_signed_constant_exponents_rejected_before_sampling(self):
        # Must report exponent error rather than all-points-undefined error
        for expr in [
            "sqrt(x) + x^(-1001)",
            "sqrt(x) + x^(+1001)",
            "sqrt(x) + x^(--1001)",
            "log(x) + x^(-1001)",
        ]:
            with self.subTest(expr=expr):
                with self.assertRaisesRegex(ValueError, "Exponent is out of range"):
                    generate_graph_data(expr, -10, -1, 5)

        # Valid negative and fractional exponents remain supported
        neg_res = generate_graph_data("x^(-2)", 1, 4, 4)
        self.assertEqual(self._point_at_x(neg_res, 2.0), 0.25)

        frac_res = generate_graph_data("x^(-0.5)", 1, 4, 4)
        self.assertEqual(self._point_at_x(frac_res, 4.0), 0.5)

    def test_comment_tokens_rejected(self):
        for expr in ["x # comment", "x#1", "sin(x) # trailing note", "# comment"]:
            with self.subTest(expr=expr):
                with self.assertRaisesRegex(ValueError, "Comments"):
                    generate_graph_data(expr, -2, 2, 5)

        # Implicit multiplication and scientific notation still work normally
        sci_res = generate_graph_data("2e-3 + 2x", 0, 2, 3)
        self.assertAlmostEqual(self._point_at_x(sci_res, 1.0), 2.002)


if __name__ == "__main__":
    unittest.main()
