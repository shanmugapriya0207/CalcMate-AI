"""Rule-based natural language parser for CalcMate AI (Stage 2).

Uses Python's built-in `re` module (no external AI API) to extract an
operation and two numbers from simple English math requests such as:
    - "Calculate 25 plus 35"
    - "Multiply 12 by 8"
    - "Divide 100 by 4"
    - "Subtract 25 from 90"
"""

import math
import re


# Matches integers, negative numbers, decimals, and comma-formatted numbers (e.g., 1,000.5).
NUMBER_PATTERN = r"-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"


# Ordered list of (operation_name, compiled_regex) pairs.
# Every pattern defines named groups `a` (first operand) and `b` (second operand)
# so reversed phrases like "Subtract 25 from 90" automatically put 90 first.
PARSING_RULES = [
    # 1. Reversed subtraction: "Subtract 25 from 90" -> 90 - 25
    (
        "subtraction",
        re.compile(
            rf"(?:subtract|take\s+away|take|deduct|remove)\s+(?P<b>{NUMBER_PATTERN})\s+"
            rf"(?:away\s+)?from\s+(?P<a>{NUMBER_PATTERN})",
            re.IGNORECASE,
        ),
    ),
    (
        "subtraction",
        re.compile(
            rf"(?P<b>{NUMBER_PATTERN})\s+subtracted\s+from\s+(?P<a>{NUMBER_PATTERN})",
            re.IGNORECASE,
        ),
    ),
    (
        "subtraction",
        re.compile(
            rf"(?P<b>{NUMBER_PATTERN})\s+less\s+than\s+(?P<a>{NUMBER_PATTERN})",
            re.IGNORECASE,
        ),
    ),
    # 2. Prefix word commands: "Add 25 and 35", "Multiply 12 by 8", "Divide 100 by 4"
    (
        "addition",
        re.compile(
            rf"(?:add|sum\s+of|total\s+of)\s+(?P<a>{NUMBER_PATTERN})\s+"
            rf"(?:and|to|with|plus)\s+(?P<b>{NUMBER_PATTERN})",
            re.IGNORECASE,
        ),
    ),
    (
        "subtraction",
        re.compile(
            rf"(?:difference\s+(?:between|of)|subtract)\s+(?P<a>{NUMBER_PATTERN})\s+"
            rf"(?:and|minus)\s+(?P<b>{NUMBER_PATTERN})",
            re.IGNORECASE,
        ),
    ),
    (
        "multiplication",
        re.compile(
            rf"(?:multiply|product\s+of)\s+(?P<a>{NUMBER_PATTERN})\s+"
            rf"(?:by|and|with|times)\s+(?P<b>{NUMBER_PATTERN})",
            re.IGNORECASE,
        ),
    ),
    (
        "division",
        re.compile(
            rf"(?:divide|split|quotient\s+of)\s+(?P<a>{NUMBER_PATTERN})\s+"
            rf"(?:by|into|and|over)\s+(?P<b>{NUMBER_PATTERN})",
            re.IGNORECASE,
        ),
    ),
    # 3. Infix English phrases: "25 plus 35", "12 times 8", "100 divided by 4"
    (
        "addition",
        re.compile(
            rf"(?P<a>{NUMBER_PATTERN})\s+(?:plus|added\s+to)\s+(?P<b>{NUMBER_PATTERN})",
            re.IGNORECASE,
        ),
    ),
    (
        "subtraction",
        re.compile(
            rf"(?P<a>{NUMBER_PATTERN})\s+(?:minus|take\s+away)\s+(?P<b>{NUMBER_PATTERN})",
            re.IGNORECASE,
        ),
    ),
    (
        "multiplication",
        re.compile(
            rf"(?P<a>{NUMBER_PATTERN})\s+(?:times|multiplied\s+by)\s+(?P<b>{NUMBER_PATTERN})",
            re.IGNORECASE,
        ),
    ),
    (
        "division",
        re.compile(
            rf"(?P<a>{NUMBER_PATTERN})\s+(?:divided\s+by|over)\s+(?P<b>{NUMBER_PATTERN})",
            re.IGNORECASE,
        ),
    ),
    # 4. Direct symbolic expressions: "25 + 35", "90 - 25", "12 x 8", "100 / 4"
    (
        "addition",
        re.compile(rf"(?P<a>{NUMBER_PATTERN})\s*\+\s*(?P<b>{NUMBER_PATTERN})"),
    ),
    (
        "multiplication",
        re.compile(
            rf"(?P<a>{NUMBER_PATTERN})\s*(?:[*×]|(?<![a-zA-Z])[xX](?![a-zA-Z]))\s*(?P<b>{NUMBER_PATTERN})"
        ),
    ),
    (
        "division",
        re.compile(rf"(?P<a>{NUMBER_PATTERN})\s*[/÷]\s*(?P<b>{NUMBER_PATTERN})"),
    ),
    (
        "subtraction",
        re.compile(rf"(?P<a>{NUMBER_PATTERN})\s*[-−]\s*(?P<b>{NUMBER_PATTERN})"),
    ),
]


# Words or symbols that suggest the user is trying to ask a math question.
MATH_HINT_PATTERN = re.compile(
    r"\b(?:add|plus|sum|total|subtract|minus|difference|less|take|deduct|"
    r"multiply|times|product|divide|divided|quotient|split|over|calculate|compute)\b"
    r"|[+\-−*×/÷]",
    re.IGNORECASE,
)


def to_float(raw_number):
    """Convert a matched number string into a finite float, or return None."""
    cleaned = raw_number.replace(",", "").strip()
    try:
        value = float(cleaned)
    except ValueError:
        return None

    if not math.isfinite(value):
        return None

    return value


def extract_numbers(text):
    """Return all number strings found in the text."""
    return re.findall(NUMBER_PATTERN, text)


def looks_like_math_request(text):
    """Return True if the message contains common math words or symbols."""
    return bool(MATH_HINT_PATTERN.search(text))


def parse_math_request(user_text):
    """Parse a natural-language math request into operation and two numbers.

    Returns a dictionary:
        {"operation": str, "first_number": float, "second_number": float}
    or None if the text is not a supported two-number calculation.
    """
    cleaned = user_text.strip()
    if not cleaned:
        return None

    # Avoid silently ignoring extra numbers in multi-step inputs like "2 + 3 * 4"
    if len(extract_numbers(cleaned)) != 2:
        return None

    for operation, pattern in PARSING_RULES:
        match = pattern.search(cleaned)
        if not match:
            continue

        first_number = to_float(match.group("a"))
        second_number = to_float(match.group("b"))
        if first_number is None or second_number is None:
            return None

        return {
            "operation": operation,
            "first_number": first_number,
            "second_number": second_number,
        }

    return None
