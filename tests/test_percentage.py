"""Unit tests for Stage 4A.2 Decimal percentage engine."""

import json
import unittest
from decimal import Decimal

from calculator.models import CalculationResult
from calculator.percentage import (
    build_percentage_steps,
    calculate_percentage,
    percentage_decrease,
    percentage_difference,
    percentage_increase,
    percentage_of,
    what_percentage,
)


class TestPercentageEngine(unittest.TestCase):
    def test_required_ordinary_examples(self):
        self.assertEqual(percentage_of(5000, 20), Decimal("1000"))
        self.assertEqual(what_percentage(25, 100), Decimal("25"))
        self.assertEqual(percentage_increase(500, 10), Decimal("550"))
        self.assertEqual(percentage_decrease(800, 15), Decimal("680"))

        diff = percentage_difference(100, 120)
        self.assertTrue(str(diff).startswith("18.181818"))

        diff_res = calculate_percentage("percentage_difference", 100, second_number=120)
        self.assertEqual(diff_res.formatted_result, "18.18%")

    def test_currency_display_formatting(self):
        inr = calculate_percentage("percentage_of", 5000, 20, currency="₹")
        self.assertEqual(inr.expression, "20% of ₹5000")
        self.assertEqual(inr.formatted_result, "₹1000")
        self.assertEqual(inr.details["currency"], "₹")

        usd = calculate_percentage("percentage_increase", 500, 10, currency="$")
        self.assertEqual(usd.formatted_result, "$550")
        self.assertEqual(usd.details["currency"], "$")

        eur = calculate_percentage("percentage_decrease", 800, 15, currency="€")
        self.assertEqual(eur.formatted_result, "€680")
        self.assertEqual(eur.details["currency"], "€")

        gbp = calculate_percentage("percentage_of", 100, Decimal("12.5"), currency="£")
        self.assertEqual(gbp.formatted_result, "£12.50")

        # Percentage outputs keep '%' rather than a currency symbol
        pct_out = calculate_percentage(
            "what_percentage", 25, second_number=100, currency="£"
        )
        self.assertEqual(pct_out.expression, "£25 as a % of £100")
        self.assertEqual(pct_out.formatted_result, "25%")

        # Negative currency places minus before the symbol
        neg_cur = calculate_percentage("percentage_of", -500, 20, currency="₹")
        self.assertEqual(neg_cur.formatted_result, "-₹100")

    def test_decimal_precision_and_no_float_artifacts(self):
        exact = percentage_of(Decimal("0.3"), Decimal("10"))
        self.assertEqual(exact, Decimal("0.03"))

        exact_inc = percentage_increase(Decimal("19.99"), Decimal("10"))
        self.assertEqual(exact_inc, Decimal("21.989"))

        res = calculate_percentage("percentage_increase", Decimal("19.99"), Decimal("10"), currency="$")
        self.assertEqual(res.details["exact_result"], "21.989")
        self.assertEqual(res.details["rounded_result"], "21.99")
        self.assertEqual(res.formatted_result, "$21.99")
        self.assertEqual(res.details["rounding_mode"], "ROUND_HALF_UP")

        # Binary float input avoids binary tail via str() conversion
        self.assertEqual(percentage_of(0.1, 10), Decimal("0.01"))

    def test_round_half_up_behavior(self):
        # 100.005 rounds UP to 100.01 under ROUND_HALF_UP (unlike banker's rounding)
        half_up_cur = calculate_percentage(
            "percentage_of", Decimal("100.005"), Decimal("100"), currency="₹"
        )
        self.assertEqual(half_up_cur.formatted_result, "₹100.01")
        self.assertEqual(half_up_cur.details["exact_result"], "100.005")

        # 18.185% rounds UP to 18.19%
        half_up_pct = calculate_percentage(
            "what_percentage", Decimal("18.185"), second_number=Decimal("100")
        )
        self.assertEqual(half_up_pct.formatted_result, "18.19%")

    def test_zero_denominator_guards(self):
        with self.assertRaisesRegex(ValueError, "zero"):
            what_percentage(25, 0)
        with self.assertRaisesRegex(ValueError, "zero"):
            calculate_percentage("what_percentage", 25, second_number=0)

        with self.assertRaisesRegex(ValueError, "average"):
            percentage_difference(0, 0)
        with self.assertRaisesRegex(ValueError, "average"):
            percentage_difference(-50, 50)

    def test_negative_values_and_negative_percentages(self):
        self.assertEqual(percentage_of(-500, 20), Decimal("-100"))
        self.assertEqual(percentage_of(500, -10), Decimal("-50"))
        self.assertEqual(what_percentage(-25, 100), Decimal("-25"))
        self.assertEqual(percentage_increase(-100, 10), Decimal("-110"))
        self.assertEqual(percentage_decrease(-100, 10), Decimal("-90"))

        # Symmetric difference for two negative numbers stays positive
        neg_diff = percentage_difference(-100, -120)
        self.assertTrue(str(neg_diff).startswith("18.181818"))

        # Negative percentages are rejected for increase/decrease
        with self.assertRaisesRegex(ValueError, "cannot be negative"):
            percentage_increase(500, -10)
        with self.assertRaisesRegex(ValueError, "cannot be negative"):
            percentage_decrease(800, -15)

    def test_invalid_inputs_nan_and_infinity_rejected(self):
        bad_values = [
            True,
            False,
            "100",
            "₹500",
            None,
            [],
            Decimal("NaN"),
            Decimal("sNaN"),
            Decimal("Infinity"),
            Decimal("-Infinity"),
            float("nan"),
            float("inf"),
            float("-inf"),
        ]
        for bad in bad_values:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    percentage_of(bad, 10)
                with self.assertRaises(ValueError):
                    percentage_of(100, bad)
                with self.assertRaises(ValueError):
                    what_percentage(bad, 100)
                with self.assertRaises(ValueError):
                    what_percentage(25, bad)
                with self.assertRaises(ValueError):
                    percentage_difference(bad, 10)

        with self.assertRaisesRegex(ValueError, "Unsupported currency"):
            calculate_percentage("percentage_of", 100, 10, currency="¥")
        with self.assertRaisesRegex(ValueError, "Currency must be a string"):
            calculate_percentage("percentage_of", 100, 10, currency=123)
        with self.assertRaisesRegex(ValueError, "Unsupported percentage operation"):
            calculate_percentage("gst", 100, 18)
        with self.assertRaisesRegex(ValueError, "string"):
            calculate_percentage(99, 100, 10)
        with self.assertRaisesRegex(ValueError, "requires a percentage"):
            calculate_percentage("percentage_of", 100)
        with self.assertRaisesRegex(ValueError, "does not accept second_number"):
            calculate_percentage("percentage_of", 100, 10, second_number=50)
        with self.assertRaisesRegex(ValueError, "requires second_number"):
            calculate_percentage("what_percentage", 25)
        with self.assertRaisesRegex(ValueError, "does not accept percentage"):
            calculate_percentage("what_percentage", 25, percentage=10, second_number=100)

    def test_calculation_result_serialization_and_precision_metadata(self):
        exact_res = calculate_percentage("percentage_of", 5000, 20, currency="₹")
        self.assertIsInstance(exact_res, CalculationResult)
        self.assertEqual(exact_res.kind, "percentage")
        self.assertEqual(exact_res.result, 1000.0)
        self.assertEqual(exact_res.details["exact_result"], "1000")
        self.assertFalse(exact_res.details["result_is_approximate_float"])
        self.assertEqual(exact_res.source, "local")
        self.assertIsNone(exact_res.graph_spec)

        # Repeating decimal flags float approximation while keeping exact string
        diff_res = calculate_percentage("percentage_difference", 100, second_number=120)
        self.assertTrue(diff_res.details["result_is_approximate_float"])
        self.assertTrue(diff_res.details["exact_result"].startswith("18.181818"))
        self.assertEqual(diff_res.details["rounded_result"], "18.18")

        # JSON serialization round-trip preserves exact Decimal string
        payload = json.loads(json.dumps(diff_res.to_dict()))
        self.assertEqual(Decimal(payload["details"]["exact_result"]), percentage_difference(100, 120))

        # Huge Decimal that overflows float sets result=None without losing exact_result
        huge = calculate_percentage("percentage_of", Decimal("1e400"), Decimal("50"))
        self.assertIsNone(huge.result)
        self.assertTrue(huge.details["result_is_approximate_float"])
        self.assertEqual(Decimal(huge.details["exact_result"]), Decimal("5e399"))

    def test_step_by_step_explanations(self):
        s_of = build_percentage_steps("percentage_of", 5000, 20, currency="₹")
        self.assertEqual(len(s_of), 4)
        self.assertIn("0.2", s_of[1])
        self.assertIn("**₹1000**", s_of[-1])

        s_what = build_percentage_steps("what_percentage", 25, second_number=100)
        self.assertEqual(len(s_what), 4)
        self.assertIn("**25%**", s_what[-1])

        s_inc = build_percentage_steps("percentage_increase", 500, 10, currency="$")
        self.assertEqual(len(s_inc), 4)
        self.assertIn("$50", s_inc[1])
        self.assertIn("**$550**", s_inc[-1])

        s_dec = build_percentage_steps("percentage_decrease", 800, 15, currency="€")
        self.assertEqual(len(s_dec), 4)
        self.assertIn("€120", s_dec[1])
        self.assertIn("**€680**", s_dec[-1])

        s_diff = build_percentage_steps("percentage_difference", 100, second_number=120)
        self.assertEqual(len(s_diff), 5)
        self.assertIn("ROUND_HALF_UP", s_diff[3])
        self.assertIn("**18.18%**", s_diff[-1])


if __name__ == "__main__":
    unittest.main()
