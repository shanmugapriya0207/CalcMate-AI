"""Mocked unit tests for Stage 3 Gemini intent service (no live API calls)."""

import json
import unittest
from unittest.mock import patch

from calculator import gemini_service as gs


class FakeResponse:
    def __init__(self, text):
        self.text = text


class FakeModels:
    def __init__(self, response=None, error=None):
        self._response = response
        self._error = error
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        if self._error is not None:
            raise self._error
        return self._response


class FakeClient:
    def __init__(self, response=None, error=None):
        self.models = FakeModels(response=response, error=error)
        self.closed = False

    def close(self):
        self.closed = True


class FakeAPIError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class TestGeminiService(unittest.TestCase):
    def test_model_and_timeout_constants(self):
        self.assertEqual(gs.GEMINI_MODEL, "gemini-3.5-flash-lite")
        self.assertEqual(gs.REQUEST_TIMEOUT_MS, 15000)

    def test_valid_json_ignores_any_ai_computed_answer(self):
        client = FakeClient(
            response=FakeResponse(
                json.dumps(
                    {
                        "status": "ok",
                        "operation": "division",
                        "first_number": 48,
                        "second_number": 6,
                        "answer": 9999,
                        "reason": "",
                    }
                )
            )
        )
        res = gs.parse_with_gemini(
            "Share 48 apples equally among 6 friends", client=client
        )
        self.assertEqual(
            res,
            {
                "status": "ok",
                "operation": "division",
                "first_number": 48.0,
                "second_number": 6.0,
                "source": "gemini",
            },
        )
        self.assertNotIn("answer", res)
        self.assertEqual(client.models.calls[0]["model"], "gemini-3.5-flash-lite")
        self.assertEqual(
            client.models.calls[0]["config"].response_mime_type, "application/json"
        )

    def test_markdown_code_fenced_json_is_supported(self):
        fenced = (
            "```json\n"
            '{"status":"ok","operation":"subtraction","first_number":75,'
            '"second_number":18,"reason":""}\n'
            "```"
        )
        res = gs.parse_with_gemini(
            "Take 18 out of 75", client=FakeClient(FakeResponse(fenced))
        )
        self.assertEqual(res["operation"], "subtraction")
        self.assertEqual(res["first_number"], 75.0)
        self.assertEqual(res["second_number"], 18.0)

    def test_division_by_zero_passes_through_for_python_validation(self):
        payload = (
            '{"status":"ok","operation":"division",'
            '"first_number":10,"second_number":0,"reason":""}'
        )
        res = gs.parse_with_gemini(
            "Split 10 candies among 0 friends",
            client=FakeClient(FakeResponse(payload)),
        )
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["operation"], "division")
        self.assertEqual(res["second_number"], 0.0)

    def test_not_math_and_unsupported_responses(self):
        greeting_payload = (
            '{"status":"not_math","operation":null,"first_number":null,'
            '"second_number":null,"reason":"That looks like a greeting."}'
        )
        res = gs.parse_with_gemini(
            "hello there", client=FakeClient(FakeResponse(greeting_payload))
        )
        self.assertEqual(
            res, {"status": "not_math", "message": "That looks like a greeting."}
        )

        # Missing/blank reason should fall back to a friendly default message
        unsupported_payload = (
            '{"status":"unsupported","operation":null,"first_number":null,'
            '"second_number":null,"reason":""}'
        )
        res = gs.parse_with_gemini(
            "sqrt of 16", client=FakeClient(FakeResponse(unsupported_payload))
        )
        self.assertEqual(res["status"], "unsupported")
        self.assertTrue(res["message"])

    def test_invalid_payloads_are_strictly_rejected(self):
        bad_payloads = [
            "",
            "not json at all",
            "[]",
            '{"status":"maybe"}',
            '{"status":"ok","operation":"power","first_number":2,"second_number":3}',
            '{"status":"ok","operation":"addition","first_number":true,"second_number":3}',
            '{"status":"ok","operation":"addition","first_number":2,"second_number":false}',
            '{"status":"ok","operation":"addition","first_number":"2","second_number":3}',
            '{"status":"ok","operation":"addition","first_number":null,"second_number":3}',
            '{"status":"ok","operation":"addition","first_number":NaN,"second_number":3}',
            '{"status":"ok","operation":"addition","first_number":Infinity,"second_number":3}',
        ]
        for payload in bad_payloads:
            with self.subTest(payload=payload):
                res = gs.parse_with_gemini(
                    "test", client=FakeClient(FakeResponse(payload))
                )
                self.assertEqual(res["status"], "error")
                self.assertEqual(res["error_type"], "invalid_response")

    def test_error_classification_never_leaks_secrets(self):
        fake_secret = "FAKE_SECRET_KEY_DO_NOT_LEAK"
        cases = [
            (TimeoutError("Request timed out"), "timeout"),
            (FakeAPIError(429, f"RESOURCE_EXHAUSTED quota {fake_secret}"), "quota_exceeded"),
            (FakeAPIError(404, f"NOT_FOUND model missing {fake_secret}"), "model_unavailable"),
            (FakeAPIError(401, f"Invalid API key {fake_secret}"), "auth_error"),
            (FakeAPIError(403, f"PERMISSION_DENIED {fake_secret}"), "auth_error"),
            (ConnectionError(f"Network down {fake_secret}"), "network_error"),
            (RuntimeError(f"Unexpected error {fake_secret}"), "api_error"),
        ]
        for error, expected_type in cases:
            with self.subTest(expected_type=expected_type):
                res = gs.parse_with_gemini("test", client=FakeClient(error=error))
                self.assertEqual(res["status"], "error")
                self.assertEqual(res["error_type"], expected_type)
                self.assertNotIn(fake_secret, json.dumps(res))

    def test_missing_api_key_handled_gracefully(self):
        with patch.object(gs, "get_api_key", return_value=None):
            res = gs.parse_with_gemini("What is ten plus five?")
        self.assertEqual(res["status"], "error")
        self.assertEqual(res["error_type"], "missing_api_key")

    def test_owned_client_uses_timeout_and_closes(self):
        managed_client = FakeClient(
            FakeResponse(
                '{"status":"ok","operation":"addition","first_number":10,'
                '"second_number":5,"reason":""}'
            )
        )
        with patch.object(gs, "get_api_key", return_value="FAKE_KEY"), patch.object(
            gs.genai, "Client", return_value=managed_client
        ) as client_ctor:
            res = gs.parse_with_gemini("What is ten plus five?")

        self.assertEqual(res["status"], "ok")
        self.assertTrue(managed_client.closed)
        _, kwargs = client_ctor.call_args
        self.assertEqual(kwargs["http_options"].timeout, 15000)

    def test_empty_input_short_circuits(self):
        res = gs.parse_with_gemini("   ", client=FakeClient())
        self.assertEqual(res["status"], "not_math")

    def test_is_valid_number_rejects_bool_and_non_finite(self):
        self.assertTrue(gs.is_valid_number(0))
        self.assertTrue(gs.is_valid_number(-3.5))
        self.assertFalse(gs.is_valid_number(True))
        self.assertFalse(gs.is_valid_number(False))
        self.assertFalse(gs.is_valid_number(float("nan")))
        self.assertFalse(gs.is_valid_number(float("inf")))
        self.assertFalse(gs.is_valid_number("12"))


if __name__ == "__main__":
    unittest.main()
