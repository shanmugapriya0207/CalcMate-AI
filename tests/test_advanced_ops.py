"""Unit tests for Stage 4A.1 powers and roots (calculator/advanced_ops.py)."""

import json
import math
import unittest

from calculator.advanced_ops import (
    MAX_EXPONENT,
    build_advanced_steps,
    calculate_advanced,
    cube_root,
    power,
    square_root,
)
from calculator.models import CalculationResult


class TestAdvancedOps(unittest.TestCase):
    def test_squares_and_cubes(self):
        sq = calculate_advanced("square", 5)
        self.assertIsInstance(sq, CalculationResult)
        self.assertEqual(sq.kind, "power")
        self.assertEqual(sq.result, 25.0)
        self.assertEqual(sq.formatted_result, "25")
        self.assertEqual(sq.expression, "5²")

        neg_sq = calculate_advanced("square", -4)
        self.assertEqual(neg_sq.result, 16.0)
        self.assertEqual(neg_sq.expression, "(-4)²")

        cb = calculate_advanced("cube", 3)
        self.assertEqual(cb.result, 27.0)
        self.assertEqual(cb.formatted_result, "27")
        self.assertEqual(cb.expression, "3³")

        neg_cb = calculate_advanced("cube", -3)
        self.assertEqual(neg_cb.result, -27.0)
        self.assertEqual(neg_cb.expression, "(-3)³")

    def test_general_positive_and_negative_powers(self):
        self.assertEqual(power(2, 5), 32.0)
        self.assertEqual(power(9, 0.5), 3.0)
        self.assertEqual(power(-2, 3), -8.0)
        self.assertEqual(power(-2, 2), 4.0)
        self.assertEqual(power(2, -3), 0.125)
        self.assertEqual(power(4, -2), 0.0625)
        self.assertEqual(power(-2, -3), -0.125)
        self.assertEqual(power(7, 0), 1.0)
        self.assertEqual(power(0, 5), 0.0)
        self.assertEqual(power(0, 0), 1.0)
        # Ensure negative zero normalizes cleanly
        self.assertEqual(math.copysign(1.0, power(-0.0, 3)), 1.0)

    def test_square_roots_and_cube_roots(self):
        self.assertEqual(square_root(0), 0.0)
        self.assertEqual(square_root(144), 12.0)
        self.assertAlmostEqual(square_root(2), math.sqrt(2))

        self.assertEqual(cube_root(0), 0.0)
        self.assertEqual(cube_root(27), 3.0)
        self.assertEqual(cube_root(8), 2.0)
        # Negative cube roots must return real negative values
        self.assertEqual(cube_root(-27), -3.0)
        self.assertEqual(cube_root(-8), -2.0)
        self.assertAlmostEqual(cube_root(-0.125), -0.5)

    def test_zero_and_negative_error_cases(self):
        with self.assertRaisesRegex(ValueError, "zero to a negative power"):
            power(0, -1)
        with self.assertRaisesRegex(ValueError, "zero to a negative power"):
            calculate_advanced("power", 0, -2)

        with self.assertRaisesRegex(ValueError, "square root"):
            square_root(-4)
        with self.assertRaisesRegex(ValueError, "square root"):
            calculate_advanced("square_root", -9)

        # Non-integer powers / even roots of negative numbers must be rejected
        with self.assertRaisesRegex(ValueError, "negative number"):
            power(-4, 0.5)
        with self.assertRaisesRegex(ValueError, "negative number"):
            power(-16, 0.25)

    def test_invalid_inputs_rejected(self):
        invalid_values = [
            True,
            False,
            "5",
            None,
            float("nan"),
            float("inf"),
            float("-inf"),
            10**500,  # Too large to convert to float
        ]
        for bad in invalid_values:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    power(bad, 2)
                with self.assertRaises(ValueError):
                    power(2, bad)
                with self.assertRaises(ValueError):
                    square_root(bad)
                with self.assertRaises(ValueError):
                    cube_root(bad)

        with self.assertRaisesRegex(ValueError, "Unsupported advanced operation"):
            calculate_advanced("logarithm", 10)
        with self.assertRaisesRegex(ValueError, "string"):
            calculate_advanced(123, 10)
        with self.assertRaisesRegex(ValueError, "requires an exponent"):
            calculate_advanced("power", 2)
        with self.assertRaisesRegex(ValueError, "does not accept an exponent"):
            calculate_advanced("square", 4, exponent=2)
        with self.assertRaisesRegex(ValueError, "does not accept an exponent"):
            calculate_advanced("square_root", 4, exponent=2)

    def test_exponent_limits_and_overflow_guards(self):
        with self.assertRaisesRegex(ValueError, "Exponent is out of range"):
            power(2, MAX_EXPONENT + 1)
        with self.assertRaisesRegex(ValueError, "Exponent is out of range"):
            power(2, -(MAX_EXPONENT + 1))

        # Exponent is within MAX_EXPONENT, yet result overflows float64
        with self.assertRaisesRegex(ValueError, "overflow"):
            power(10, 400)

        # Boundary exponent that still fits in float64 works cleanly
        self.assertTrue(math.isfinite(power(2, MAX_EXPONENT)))

    def test_step_by_step_explanations(self):
        sq_steps = build_advanced_steps("square", 5)
        self.assertEqual(len(sq_steps), 4)
        self.assertIn("**25**", sq_steps[-1])

        cube_steps = build_advanced_steps("cube", 3)
        self.assertEqual(len(cube_steps), 4)
        self.assertIn("**27**", cube_steps[-1])

        pos_pow_steps = build_advanced_steps("power", 2, 5)
        self.assertEqual(len(pos_pow_steps), 4)
        self.assertIn("**32**", pos_pow_steps[-1])

        zero_pow_steps = build_advanced_steps("power", 7, 0)
        self.assertIn("**1**", zero_pow_steps[-1])

        zero_zero_steps = build_advanced_steps("power", 0, 0)
        self.assertIn("0^0 = 1", " ".join(zero_zero_steps))

        neg_pow_steps = build_advanced_steps("power", 2, -3)
        self.assertEqual(len(neg_pow_steps), 5)
        self.assertIn("1 / 2^3", neg_pow_steps[2])
        self.assertIn("0.125", neg_pow_steps[-1])

        # Very tiny negative power where denominator overflows should still return steps
        tiny_pow_steps = build_advanced_steps("power", 10, -400)
        self.assertIn("**0**", tiny_pow_steps[-1])

        sqrt_steps = build_advanced_steps("square_root", 144)
        self.assertEqual(len(sqrt_steps), 4)
        self.assertIn("**12**", sqrt_steps[-1])

        cbrt_steps = build_advanced_steps("cube_root", -27)
        self.assertEqual(len(cbrt_steps), 4)
        self.assertIn("(-3)", cbrt_steps[2])
        self.assertIn("**-3**", cbrt_steps[-1])

    def test_calculation_result_fields_and_serialization(self):
        result = calculate_advanced("power", 2, -3)
        self.assertEqual(result.kind, "power")
        self.assertEqual(result.expression, "2^-3")
        self.assertEqual(result.result, 0.125)
        self.assertEqual(result.formatted_result, "0.125")
        self.assertEqual(result.source, "local")
        self.assertIsNone(result.graph_spec)
        self.assertEqual(
            result.details, {"operation": "power", "base": 2.0, "exponent": -3.0}
        )
        self.assertTrue(result.steps)

        root_res = calculate_advanced("cube_root", -27)
        self.assertEqual(root_res.kind, "root")
        self.assertEqual(root_res.formatted_result, "-3")
        self.assertEqual(
            root_res.details,
            {"operation": "cube_root", "number": -27.0, "root_degree": 3},
        )

        # Ensure JSON serialization works cleanly for future SQLite / API use
        payload = json.loads(json.dumps(result.to_dict()))
        self.assertEqual(payload["kind"], "power")
        self.assertEqual(payload["result"], 0.125)
        self.assertEqual(payload["details"]["exponent"], -3.0)


if __name__ == "__main__":
    unittest.main()
