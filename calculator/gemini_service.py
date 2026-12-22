"""Gemini AI intent-parsing service for CalcMate AI (Stage 3).

This module uses the official `google-genai` SDK strictly to understand
flexible natural-language math questions and extract:
    - operation ("addition", "subtraction", "multiplication", or "division")
    - first_number
    - second_number

Gemini is NEVER trusted to compute the final numerical answer.
All actual math is executed by `calculator/operations.py`.
"""

import json
import math
import os
import re

from dotenv import load_dotenv
from google import genai
from google.genai import types

from calculator.operations import OPERATIONS


GEMINI_MODEL = "gemini-3.5-flash-lite"
REQUEST_TIMEOUT_MS = 15000  # 15 seconds (google-genai expects milliseconds)

VALID_OPERATIONS = set(OPERATIONS.keys())
VALID_STATUSES = {"ok", "not_math", "unsupported"}


def get_api_key():
    """Load GEMINI_API_KEY from the local .env file without exposing it."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    return api_key or None


def build_system_instruction():
    """Return the system prompt that restricts Gemini to intent extraction only."""
    return (
        "You are an intent parser for CalcMate AI, a student calculator app.\n"
        "Your ONLY job is to read the user's message and identify whether it asks "
        "for ONE basic arithmetic calculation involving exactly TWO numbers using "
        "one of these operations: addition, subtraction, multiplication, division.\n\n"
        "STRICT RULES:\n"
        "1. NEVER calculate, estimate, or include the final numerical answer.\n"
        "2. Respond ONLY with a single JSON object using these exact keys:\n"
        '   {"status": "ok"|"not_math"|"unsupported", '
        '"operation": "addition"|"subtraction"|"multiplication"|"division"|null, '
        '"first_number": number|null, '
        '"second_number": number|null, '
        '"reason": string}\n'
        "3. Put operands in the correct mathematical order:\n"
        '   - "Subtract 25 from 90" -> operation="subtraction", first_number=90, second_number=25\n'
        '   - "Take 18 out of 75" -> operation="subtraction", first_number=75, second_number=18\n'
        '   - "Share 48 apples equally among 6 friends" -> operation="division", first_number=48, second_number=6\n'
        '   - "What is twenty-five plus thirty-five?" -> operation="addition", first_number=25, second_number=35\n'
        "4. Even if second_number is 0 for division (e.g. 'divide 10 by 0'), "
        'still return status="ok" with operation="division", first_number=10, second_number=0 '
        "so Python can handle division by zero safely.\n"
        "5. For multi-step calculations (3 or more numbers) or unsupported math "
        "(percentages, square roots, powers, algebra, unit conversion), return "
        'status="unsupported" with a short, friendly reason.\n'
        "6. For greetings or non-math messages, return "
        'status="not_math" with a short, friendly reason.\n'
        "7. Output JSON only — no markdown fences, no extra text."
    )


def is_valid_number(value):
    """Return True if value is a finite int/float (explicitly rejecting bool)."""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def extract_json_object(raw_text):
    """Parse a JSON object from Gemini's response text."""
    cleaned = raw_text.strip()
    if not cleaned:
        raise ValueError("Empty response from Gemini.")

    # Remove optional markdown code fences if a model ever wraps JSON in them
    fenced_match = re.match(
        r"^```(?:json)?\s*(.*?)\s*```$", cleaned, re.DOTALL | re.IGNORECASE
    )
    if fenced_match:
        cleaned = fenced_match.group(1).strip()

    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError("Gemini response must be a JSON object.")

    return data


def validate_gemini_payload(raw_text):
    """Strictly validate Gemini's JSON response before returning anything.

    Only operation and operand values are accepted — never a computed answer.
    """
    data = extract_json_object(raw_text)

    status = data.get("status")
    if not isinstance(status, str) or status.strip().lower() not in VALID_STATUSES:
        raise ValueError("Unexpected status value in Gemini response.")
    status = status.strip().lower()

    if status != "ok":
        raw_reason = data.get("reason")
        message = (
            raw_reason.strip()
            if isinstance(raw_reason, str) and raw_reason.strip()
            else "I couldn't map that message to a single two-number calculation."
        )
        return {"status": status, "message": message}

    operation = data.get("operation")
    if not isinstance(operation, str):
        raise ValueError("Missing operation in Gemini response.")
    operation = operation.strip().lower()
    if operation not in VALID_OPERATIONS:
        raise ValueError(f"Unsupported operation in Gemini response: {operation}")

    first_number = data.get("first_number")
    second_number = data.get("second_number")
    if not is_valid_number(first_number) or not is_valid_number(second_number):
        raise ValueError("Invalid operands in Gemini response.")

    return {
        "status": "ok",
        "operation": operation,
        "first_number": float(first_number),
        "second_number": float(second_number),
        "source": "gemini",
    }


def classify_api_error(error):
    """Convert SDK or network errors into safe, user-friendly error results.

    Never echoes raw exception strings or API keys back to the UI.
    """
    error_name = type(error).__name__.lower()
    error_code = getattr(error, "code", None)
    error_text = str(error).lower()

    if (
        isinstance(error, TimeoutError)
        or "timeout" in error_name
        or "timeout" in error_text
        or "timed out" in error_text
        or "deadline" in error_text
    ):
        return {
            "status": "error",
            "error_type": "timeout",
            "message": "The Gemini AI service took too long to respond. Please try again or use a simple phrase like `Calculate 25 plus 35`.",
        }

    if (
        error_code == 429
        or "resource_exhausted" in error_text
        or "quota" in error_text
        or "rate limit" in error_text
    ):
        return {
            "status": "error",
            "error_type": "quota_exceeded",
            "message": "The Gemini AI quota or rate limit was reached. Please wait a moment or use a direct phrase like `25 + 35`.",
        }

    if (
        error_code == 404
        or "not_found" in error_text
        or ("model" in error_text and "not found" in error_text)
    ):
        return {
            "status": "error",
            "error_type": "model_unavailable",
            "message": "The configured Gemini AI model is currently unavailable. You can still use the guided calculator or direct phrases like `Multiply 12 by 8`.",
        }

    if (
        error_code in (401, 403)
        or "api key" in error_text
        or "permission_denied" in error_text
        or "unauthenticated" in error_text
    ):
        return {
            "status": "error",
            "error_type": "auth_error",
            "message": "Gemini AI could not authenticate with the configured API key. Please check your `.env` setup — meanwhile, local calculator mode still works.",
        }

    if (
        isinstance(error, ConnectionError)
        or "connection" in error_text
        or "network" in error_text
        or "getaddrinfo" in error_text
    ):
        return {
            "status": "error",
            "error_type": "network_error",
            "message": "Could not reach the Gemini AI service due to a network issue. You can continue using the local calculator features.",
        }

    return {
        "status": "error",
        "error_type": "api_error",
        "message": "Gemini AI is temporarily unavailable. You can still type a simple expression like `Divide 100 by 4` or pick an operation (`1`–`4`).",
    }


def parse_with_gemini(user_text, client=None):
    """Ask Gemini to extract a structured math intent from user_text.

    Parameters:
        user_text: Raw chat message from the student.
        client: Optional pre-built client (handy for automated testing).

    Returns a dictionary whose `"status"` is one of:
        - `"ok"`: includes `operation`, `first_number`, `second_number`, `source`
        - `"not_math"`: includes friendly `message`
        - `"unsupported"`: includes friendly `message`
        - `"error"`: includes safe `error_type` and friendly `message`
    """
    cleaned_text = user_text.strip()
    if not cleaned_text:
        return {
            "status": "not_math",
            "message": "Please enter a math question or choose an operation.",
        }

    owns_client = False
    active_client = client

    if active_client is None:
        api_key = get_api_key()
        if not api_key:
            return {
                "status": "error",
                "error_type": "missing_api_key",
                "message": "Gemini AI is not configured yet (`GEMINI_API_KEY` is missing in `.env`). You can still use the local calculator features.",
            }

        active_client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS),
        )
        owns_client = True

    try:
        response = active_client.models.generate_content(
            model=GEMINI_MODEL,
            contents=cleaned_text,
            config=types.GenerateContentConfig(
                system_instruction=build_system_instruction(),
                temperature=0.0,
                response_mime_type="application/json",
            ),
        )

        raw_text = getattr(response, "text", None)
        if not isinstance(raw_text, str) or not raw_text.strip():
            return {
                "status": "error",
                "error_type": "invalid_response",
                "message": "Gemini AI returned an empty response. Please try phrasing your question differently or use the guided menu.",
            }

        return validate_gemini_payload(raw_text)

    except (ValueError, json.JSONDecodeError):
        return {
            "status": "error",
            "error_type": "invalid_response",
            "message": "Gemini AI returned an unexpected response format. Please try again or use a direct phrase like `Calculate 25 plus 35`.",
        }
    except Exception as error:
        return classify_api_error(error)
    finally:
        if owns_client and hasattr(active_client, "close"):
            active_client.close()
