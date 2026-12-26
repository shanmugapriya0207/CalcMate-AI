"""Regression tests for Stage 1 arithmetic operations."""

import unittest

from calculator import operations as ops


class TestOperations(unittest.TestCase):
    def test_basic_arithmetic_functions(self):
        self.assertEqual(ops.add(12, 8), 20)
        self.assertEqual(ops.subtract(90, 25), 65)
        self.assertEqual(ops.multiply(-2.5, 4), -10.0)
        self.assertEqual(ops.divide(15, 4), 3.75)

    def test_calculate_dispatch(self):
        self.assertEqual(ops.calculate("addition", 25, 35), 60)
        self.assertEqual(ops.calculate("subtraction", 10, 4), 6)
        self.assertEqual(ops.calculate("multiplication", 12, 8), 96)
        self.assertEqual(ops.calculate("division", 100, 4), 25.0)

    def test_division_by_zero_raises_value_error(self):
        with self.assertRaisesRegex(ValueError, "Cannot divide by zero"):
            ops.divide(10, 0)
        with self.assertRaisesRegex(ValueError, "Cannot divide by zero"):
            ops.calculate("division", 5, 0)

    def test_unsupported_operation_raises_value_error(self):
        with self.assertRaisesRegex(ValueError, "Unsupported operation"):
            ops.calculate("modulo", 10, 3)
        with self.assertRaisesRegex(ValueError, "Unsupported operation"):
            ops.build_steps("modulo", 10, 3, 1)

    def test_format_number_cleans_display(self):
        self.assertEqual(ops.format_number(0.0), "0")
        self.assertEqual(ops.format_number(-0.0), "0")
        self.assertEqual(ops.format_number(4.0), "4")
        self.assertEqual(ops.format_number(1000000.0), "1000000")
        self.assertEqual(ops.format_number(ops.calculate("addition", 0.1, 0.2)), "0.3")
        self.assertEqual(ops.format_number(3.75), "3.75")
        self.assertEqual(ops.format_number(1e-12), "1e-12")

    def test_build_steps_all_operations(self):
        add_steps = ops.build_steps("addition", 12.0, 8.0, 20.0)
        sub_steps = ops.build_steps("subtraction", 90.0, 25.0, 65.0)
        mul_steps = ops.build_steps("multiplication", 12.0, 8.0, 96.0)
        div_even_steps = ops.build_steps("division", 100.0, 4.0, 25.0)
        div_rem_steps = ops.build_steps("division", 10.0, 3.0, 10.0 / 3.0)

        self.assertEqual(len(add_steps), 4)
        self.assertEqual(len(sub_steps), 4)
        self.assertEqual(len(mul_steps), 4)
        self.assertEqual(len(div_even_steps), 4)
        self.assertEqual(len(div_rem_steps), 5)
        self.assertIn("remainder of **1**", div_rem_steps[3])
        self.assertIn("**20**", add_steps[-1])


if __name__ == "__main__":
    unittest.main()
