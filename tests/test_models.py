"""Unit tests for CalcMate AI data models (Phase 4A.0)."""

import json
import unittest

from calculator.models import CalculationResult


class TestCalculationResult(unittest.TestCase):
    def test_defaults_and_independent_mutable_fields(self):
        first = CalculationResult(kind="basic", expression="2 + 3", result=5.0, formatted_result="5")
        second = CalculationResult(kind="basic", expression="4 + 1", result=5.0, formatted_result="5")

        first.steps.append("Step 1")
        first.details["note"] = "example"

        self.assertEqual(second.steps, [])
        self.assertEqual(second.details, {})
        self.assertIsNone(first.graph_spec)
        self.assertEqual(first.source, "local")

    def test_to_dict_is_json_serializable_and_isolated(self):
        record = CalculationResult(
            kind="graph",
            expression="x^2 - 4",
            result=None,
            formatted_result="",
            steps=["Sample x values", "Compute y values"],
            details={"variable": "x"},
            graph_spec={"x_min": -5, "x_max": 5, "points": [{"x": 0, "y": -4}]},
            source="gemini",
        )

        payload = record.to_dict()
        serialized = json.dumps(payload)
        parsed = json.loads(serialized)

        self.assertEqual(parsed["kind"], "graph")
        self.assertEqual(parsed["graph_spec"]["points"][0], {"x": 0, "y": -4})
        self.assertEqual(parsed["source"], "gemini")

        # Mutating returned dict should not mutate the original dataclass
        payload["steps"].append("mutated")
        self.assertEqual(len(record.steps), 2)


if __name__ == "__main__":
    unittest.main()
