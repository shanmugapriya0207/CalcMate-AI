"""Unit tests for Stage 4A.3 Discounts & GST engine."""

import json
import unittest
from decimal import Decimal

from calculator.finance import (
    build_discount_steps,
    build_gst_steps,
    calculate_discount,
    calculate_gst,
    calculate_gst_breakdown,
    calculate_gst_exclusive,
    calculate_gst_inclusive,
    discount_amount,
    price_after_discount,
    successive_discounts,
)
from calculator.models import CalculationResult


class TestFinanceDiscounts(unittest.TestCase):
    def test_single_discount(self):
        self.assertEqual(discount_amount(1000, 20), Decimal("200"))
        self.assertEqual(price_after_discount(1000, 20), Decimal("800"))

        res = calculate_discount(1500, discount_percent=20, currency="₹")
        self.assertIsInstance(res, CalculationResult)
        self.assertEqual(res.kind, "discount")
        self.assertEqual(res.formatted_result, "₹1200")
        self.assertEqual(res.details["original_amount"], "1500")
        self.assertEqual(res.details["discount_amount"], "300")
        self.assertEqual(res.details["final_amount"], "1200")
        self.assertEqual(Decimal(res.details["effective_discount_percent"]), Decimal("20"))
        self.assertEqual(res.details["result_meaning"], "final_price")
        self.assertEqual(res.details["rounded_result"], "1200.00")
        self.assertEqual(res.details["rounded_discount_amount"], "300.00")

    def test_successive_discounts_not_additive(self):
        # 20% then 10% on 1000 = 1000 -> 800 -> 720 (effective 28%, NOT 30%)
        final = successive_discounts(1000, [20, 10])
        self.assertEqual(final, Decimal("720"))

        res = calculate_discount(1000, discounts=[20, 10], currency="$")
        self.assertEqual(res.formatted_result, "$720")
        self.assertEqual(res.details["discount_amount"], "280")
        self.assertEqual(Decimal(res.details["effective_discount_percent"]), Decimal("28"))
        self.assertEqual(res.details["result_meaning"], "final_price")
        self.assertEqual(res.details["rounded_result"], "720.00")
        self.assertEqual(len(res.details["stages"]), 2)
        self.assertEqual(res.details["stages"][0]["price_after"], "800")
        self.assertEqual(res.details["stages"][1]["price_after"], "720")

    def test_zero_and_max_valid_discounts_and_zero_price(self):
        self.assertEqual(price_after_discount(500, 0), Decimal("500"))
        self.assertEqual(discount_amount(500, 0), Decimal("0"))
        self.assertEqual(price_after_discount(500, 100), Decimal("0"))
        self.assertEqual(discount_amount(500, 100), Decimal("500"))
        self.assertEqual(successive_discounts(0, [20, 10]), Decimal("0"))

        zero_res = calculate_discount(0, discounts=[20, 10], currency="€")
        self.assertEqual(zero_res.formatted_result, "€0")
        self.assertEqual(zero_res.details["effective_discount_percent"], "0")
        self.assertEqual(zero_res.details["rounded_discount_amount"], "0.00")
        self.assertEqual(zero_res.details["rounded_result"], "0.00")
        self.assertEqual(zero_res.details["result_meaning"], "final_price")

    def test_discount_rounding_and_currency_formatting(self):
        # 10% off 100.05 = 10.005 discount -> final 90.045 -> ROUND_HALF_UP to 90.05
        res = calculate_discount(Decimal("100.05"), discount_percent=10, currency="£")
        self.assertEqual(res.details["exact_result"], "90.045")
        self.assertEqual(res.details["rounded_result"], "90.05")
        self.assertEqual(res.formatted_result, "£90.05")
        self.assertEqual(res.details["rounding_mode"], "ROUND_HALF_UP")

        # Ordinary number without currency
        plain = calculate_discount(Decimal("250.50"), discount_percent=10)
        self.assertEqual(plain.formatted_result, "225.45")
        self.assertIsNone(plain.details["currency"])

    def test_invalid_discount_and_price_inputs(self):
        for bad_price in (-1, Decimal("-0.01"), True, "100", None, Decimal("NaN"), float("inf")):
            with self.subTest(bad_price=bad_price):
                with self.assertRaises(ValueError):
                    discount_amount(bad_price, 10)
                with self.assertRaises(ValueError):
                    price_after_discount(bad_price, 10)
                with self.assertRaises(ValueError):
                    successive_discounts(bad_price, [10])

        for bad_rate in (-5, 101, Decimal("100.01"), False, "20", None, Decimal("Infinity"), float("nan")):
            with self.subTest(bad_rate=bad_rate):
                with self.assertRaises(ValueError):
                    discount_amount(100, bad_rate)
                with self.assertRaises(ValueError):
                    successive_discounts(100, [bad_rate])

        with self.assertRaises(ValueError):
            successive_discounts(100, [])
        with self.assertRaises(ValueError):
            successive_discounts(100, "20")
        with self.assertRaises(ValueError):
            calculate_discount(100)
        with self.assertRaises(ValueError):
            calculate_discount(100, discount_percent=10, discounts=[10])
        with self.assertRaises(ValueError):
            calculate_discount(100, discount_percent=10, currency="¥")

    def test_discount_steps_and_serialization(self):
        single_steps = build_discount_steps(1500, discount_percent=20, currency="₹")
        self.assertEqual(len(single_steps), 4)
        self.assertIn("**₹1200**", single_steps[-1])

        succ_steps = build_discount_steps(1000, discounts=[20, 10], currency="$")
        self.assertIn("not added together", succ_steps[0])
        self.assertIn("28%", " ".join(succ_steps))
        self.assertIn("**$720**", succ_steps[-1])

        res = calculate_discount(1000, discounts=[20, 10], currency="$")
        payload = json.loads(json.dumps(res.to_dict()))
        self.assertEqual(payload["details"]["final_amount"], "720")
        self.assertEqual(len(payload["details"]["stages"]), 2)


class TestFinanceGST(unittest.TestCase):
    def test_gst_exclusive_and_inclusive_round_trip(self):
        excl = calculate_gst_exclusive(1000, 18)
        self.assertEqual(excl["original_amount"], Decimal("1000"))
        self.assertEqual(excl["taxable_amount"], Decimal("1000"))
        self.assertEqual(excl["gst_amount"], Decimal("180"))
        self.assertEqual(excl["final_amount"], Decimal("1180"))

        incl = calculate_gst_inclusive(1180, 18)
        self.assertEqual(incl["original_amount"], Decimal("1180"))
        self.assertEqual(incl["taxable_amount"], Decimal("1000"))
        self.assertEqual(incl["gst_amount"], Decimal("180"))
        self.assertEqual(incl["final_amount"], Decimal("1180"))

    def test_all_example_gst_rates(self):
        for rate, expected_tax, expected_total in [
            (5, Decimal("50"), Decimal("1050")),
            (12, Decimal("120"), Decimal("1120")),
            (18, Decimal("180"), Decimal("1180")),
            (28, Decimal("280"), Decimal("1280")),
        ]:
            with self.subTest(rate=rate):
                excl = calculate_gst_exclusive(1000, rate)
                self.assertEqual(excl["gst_amount"], expected_tax)
                self.assertEqual(excl["final_amount"], expected_total)

                incl = calculate_gst_inclusive(expected_total, rate)
                self.assertEqual(incl["taxable_amount"], Decimal("1000"))
                self.assertEqual(incl["gst_amount"], expected_tax)

    def test_cgst_sgst_and_igst_breakdowns(self):
        intra = calculate_gst_breakdown(1000, 18, "intra_state", mode="exclusive")
        self.assertEqual(intra["tax_type"], "intra_state")
        self.assertEqual(intra["cgst_rate"], Decimal("9"))
        self.assertEqual(intra["sgst_rate"], Decimal("9"))
        self.assertEqual(intra["cgst_amount"], Decimal("90"))
        self.assertEqual(intra["sgst_amount"], Decimal("90"))
        self.assertEqual(intra["igst_amount"], Decimal("0"))

        inter = calculate_gst_breakdown(1000, 18, "inter-state", mode="exclusive")
        self.assertEqual(inter["tax_type"], "inter_state")
        self.assertEqual(inter["igst_rate"], Decimal("18"))
        self.assertEqual(inter["igst_amount"], Decimal("180"))
        self.assertEqual(inter["cgst_amount"], Decimal("0"))
        self.assertEqual(inter["sgst_amount"], Decimal("0"))

    def test_penny_split_reconciliation_under_round_half_up(self):
        # 1.01 at 100% -> gst = 1.01 -> rounded CGST 0.51 + SGST 0.50 = 1.01
        res = calculate_gst(Decimal("1.01"), 100, "intra_state", "exclusive", currency="₹")
        self.assertEqual(res.details["rounded_gst_amount"], "1.01")
        self.assertEqual(res.details["rounded_cgst_amount"], "0.51")
        self.assertEqual(res.details["rounded_sgst_amount"], "0.50")
        self.assertEqual(
            Decimal(res.details["rounded_cgst_amount"])
            + Decimal(res.details["rounded_sgst_amount"]),
            Decimal(res.details["rounded_gst_amount"]),
        )

    def test_inclusive_gst_100_at_28_reconciliation_and_exact_preservation(self):
        res = calculate_gst(100, 28, "intra_state", "inclusive", currency="₹")
        # Exact Decimal values must remain untouched (unrounded)
        self.assertEqual(Decimal(res.details["taxable_amount"]), Decimal("78.125"))
        self.assertEqual(Decimal(res.details["gst_amount"]), Decimal("21.875"))
        self.assertEqual(Decimal(res.details["final_amount"]), Decimal("100"))
        self.assertEqual(Decimal(res.details["exact_result"]), Decimal("21.875"))
        self.assertEqual(res.details["result_meaning"], "gst_amount")

        # Rounded values must reconcile strictly to 100.00
        self.assertEqual(res.details["rounded_final_amount"], "100.00")
        self.assertEqual(res.details["rounded_taxable_amount"], "78.13")
        self.assertEqual(res.details["rounded_gst_amount"], "21.87")
        self.assertEqual(res.details["rounded_result"], "21.87")
        self.assertEqual(res.formatted_result, "₹21.87")
        self.assertEqual(
            Decimal(res.details["rounded_taxable_amount"])
            + Decimal(res.details["rounded_gst_amount"]),
            Decimal("100.00"),
        )
        # Intra-state split reconciles with rounded GST (21.87 -> 10.94 + 10.93)
        self.assertEqual(res.details["rounded_cgst_amount"], "10.94")
        self.assertEqual(res.details["rounded_sgst_amount"], "10.93")
        self.assertEqual(res.details["rounded_igst_amount"], "0.00")

    def test_broader_gst_reconciliation_and_zero_formatting(self):
        amounts = [
            "0.00", "0.01", "0.03", "0.05", "1.01", "1.03", "10.05",
            "49.99", "99.99", "100.00", "100.01", "123.45", "999.99",
            "1000.00", "1180.00", "1180.01", "2500.55",
        ]
        rates = ["0", "0.01", "5", "12", "18", "28", "100"]

        for amount in amounts:
            for rate in rates:
                for mode in ("exclusive", "inclusive"):
                    for tax_type in ("intra_state", "inter_state"):
                        with self.subTest(
                            amount=amount, rate=rate, mode=mode, tax_type=tax_type
                        ):
                            res = calculate_gst(
                                Decimal(amount),
                                Decimal(rate),
                                tax_type,
                                mode,
                                currency="₹",
                            )
                            d = res.details

                            # Rounded taxable + rounded GST == rounded final
                            r_taxable = Decimal(d["rounded_taxable_amount"])
                            r_gst = Decimal(d["rounded_gst_amount"])
                            r_final = Decimal(d["rounded_final_amount"])
                            self.assertEqual(r_taxable + r_gst, r_final)

                            # Rounded tax split == rounded GST and non-negative
                            r_cgst = Decimal(d["rounded_cgst_amount"])
                            r_sgst = Decimal(d["rounded_sgst_amount"])
                            r_igst = Decimal(d["rounded_igst_amount"])
                            self.assertGreaterEqual(r_cgst, Decimal("0"))
                            self.assertGreaterEqual(r_sgst, Decimal("0"))
                            self.assertGreaterEqual(r_igst, Decimal("0"))
                            if tax_type == "intra_state":
                                self.assertEqual(r_cgst + r_sgst, r_gst)
                                self.assertEqual(d["rounded_igst_amount"], "0.00")
                            else:
                                self.assertEqual(r_igst, r_gst)
                                self.assertEqual(d["rounded_cgst_amount"], "0.00")
                                self.assertEqual(d["rounded_sgst_amount"], "0.00")

                            # Exact Decimal invariant remains intact
                            self.assertEqual(
                                Decimal(d["taxable_amount"]) + Decimal(d["gst_amount"]),
                                Decimal(d["final_amount"]),
                            )

                            # All rounded currency fields always carry 2 decimal places
                            for key in (
                                "rounded_taxable_amount",
                                "rounded_gst_amount",
                                "rounded_final_amount",
                                "rounded_cgst_amount",
                                "rounded_sgst_amount",
                                "rounded_igst_amount",
                                "rounded_result",
                            ):
                                self.assertRegex(d[key], r"^-?\d+\.\d{2}$")

                            # result_meaning matches headline value
                            expected_meaning = (
                                "final_amount" if mode == "exclusive" else "gst_amount"
                            )
                            self.assertEqual(d["result_meaning"], expected_meaning)

    def test_zero_value_currency_field_formatting_keeps_two_decimals(self):
        zero_amt = calculate_gst(0, 18, "intra_state", "exclusive", currency="₹")
        self.assertEqual(zero_amt.formatted_result, "₹0")  # clean user-facing whole zero
        for key in (
            "rounded_taxable_amount",
            "rounded_gst_amount",
            "rounded_final_amount",
            "rounded_cgst_amount",
            "rounded_sgst_amount",
            "rounded_igst_amount",
            "rounded_result",
        ):
            self.assertEqual(zero_amt.details[key], "0.00")

        tiny = calculate_gst(Decimal("0.01"), 5, "intra_state", "exclusive", currency="₹")
        self.assertEqual(tiny.details["rounded_gst_amount"], "0.00")
        self.assertEqual(tiny.details["rounded_cgst_amount"], "0.00")
        self.assertEqual(tiny.details["rounded_sgst_amount"], "0.00")
        self.assertEqual(tiny.details["rounded_igst_amount"], "0.00")
        self.assertEqual(tiny.details["gst_amount"], "0.0005")

    def test_gst_zero_amount_and_zero_rate(self):
        zero_amt = calculate_gst(0, 18, "intra_state", "exclusive", currency="₹")
        self.assertEqual(zero_amt.formatted_result, "₹0")
        self.assertEqual(zero_amt.details["gst_amount"], "0")

        zero_rate = calculate_gst(500, 0, "inter_state", "inclusive", currency="$")
        self.assertEqual(zero_rate.formatted_result, "$0")
        self.assertEqual(zero_rate.details["taxable_amount"], "500")
        self.assertEqual(zero_rate.details["final_amount"], "500")

    def test_gst_inclusive_precision_metadata_and_serialization(self):
        res = calculate_gst(1000, 18, "intra_state", "inclusive", currency="₹")
        self.assertIsInstance(res, CalculationResult)
        self.assertEqual(res.kind, "gst")
        self.assertEqual(res.details["result_meaning"], "gst_amount")
        self.assertEqual(res.details["original_amount"], "1000")
        self.assertEqual(res.details["rounded_taxable_amount"], "847.46")
        self.assertEqual(res.details["rounded_gst_amount"], "152.54")
        self.assertEqual(res.details["rounded_final_amount"], "1000.00")
        self.assertEqual(res.formatted_result, "₹152.54")
        self.assertTrue(res.details["result_is_approximate_float"])

        payload = json.loads(json.dumps(res.to_dict()))
        self.assertEqual(payload["details"]["taxable_amount"], res.details["taxable_amount"])
        self.assertEqual(
            Decimal(payload["details"]["taxable_amount"])
            + Decimal(payload["details"]["gst_amount"]),
            Decimal("1000"),
        )

    def test_gst_invalid_inputs_and_required_arguments(self):
        for bad_amt in (-10, True, "1000", None, Decimal("NaN"), float("inf")):
            with self.subTest(bad_amt=bad_amt):
                with self.assertRaises(ValueError):
                    calculate_gst_exclusive(bad_amt, 18)
                with self.assertRaises(ValueError):
                    calculate_gst_inclusive(bad_amt, 18)

        for bad_rate in (-1, 101, False, "18", None, Decimal("Infinity"), float("nan")):
            with self.subTest(bad_rate=bad_rate):
                with self.assertRaises(ValueError):
                    calculate_gst_exclusive(1000, bad_rate)
                with self.assertRaises(ValueError):
                    calculate_gst_inclusive(1000, bad_rate)

        for bad_type in (None, "", "local", "gst", 123):
            with self.subTest(bad_type=bad_type):
                with self.assertRaises(ValueError):
                    calculate_gst_breakdown(1000, 18, bad_type)

        for bad_mode in (None, "", "add", "extract", 1):
            with self.subTest(bad_mode=bad_mode):
                with self.assertRaises(ValueError):
                    calculate_gst(1000, 18, "intra_state", bad_mode)

        with self.assertRaises(ValueError):
            calculate_gst(1000, 18, "intra_state", "exclusive", currency="¥")

        # tax_type and gst_rate must be supplied (no silent defaults)
        with self.assertRaises(TypeError):
            calculate_gst_breakdown(1000, 18)
        with self.assertRaises(TypeError):
            calculate_gst(1000, 18, "intra_state")

    def test_gst_steps_output(self):
        excl_steps = build_gst_steps(1000, 18, "intra_state", "exclusive", currency="₹")
        self.assertIn("CGST (9%) = ₹90", excl_steps[3])
        self.assertIn("SGST (9%) = ₹90", excl_steps[3])
        self.assertIn("**₹1180**", excl_steps[4])

        incl_steps = build_gst_steps(1180, 18, "inter_state", "inclusive", currency="₹")
        self.assertIn("IGST (18%) = ₹180", incl_steps[3])
        self.assertIn("**₹1000**", incl_steps[4])
        self.assertIn("**₹180**", incl_steps[4])


if __name__ == "__main__":
    unittest.main()
