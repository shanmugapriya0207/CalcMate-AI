"""Decimal-based percentage calculation engine for CalcMate AI (Stage 4A.2).

All arithmetic uses Python's `Decimal` module (default 28-digit precision)
with `ROUND_HALF_UP` for display rounding. Currency symbols are display
labels only — no currency conversion is performed.
"""

import math
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext

from calculator.models import CalculationResult


DECIMAL_PRECISION = 28
PERCENT_PLACES = Decimal("0.01")
CURRENCY_PLACES = Decimal("0.01")
NUMBER_PLACES = Decimal("0.0000000001")

SUPPORTED_CURRENCIES = {"₹", "$", "€", "£"}

SUPPORTED_OPERATIONS = {
    "percentage_of",
    "what_percentage",
    "percentage_increase",
    "percentage_decrease",
    "percentage_difference",
}

_HUNDRED = Decimal("100")
_TWO = Decimal("2")
_ZERO = Decimal("0")


def _normalize_zero(value):
    """Turn Decimal('-0') into Decimal('0')."""
    return _ZERO if value == _ZERO else value


def _validate_decimal(value, label="number"):
    """Validate and convert a numeric input into a finite Decimal.

    Accepts `Decimal` and `int` without touching `float`.
    Accepts finite `float` via `Decimal(str(value))` for convenience, while
    strictly rejecting booleans, strings, None, NaN, Infinity, and other types.
    """
    if isinstance(value, bool):
        raise ValueError(f"Invalid {label}: booleans are not allowed.")

    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError(f"Invalid {label}: NaN and Infinity are not supported.")
        return _normalize_zero(value)

    if isinstance(value, int):
        return _normalize_zero(Decimal(value))

    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"Invalid {label}: NaN and Infinity are not supported.")
        return _normalize_zero(Decimal(str(value)))

    raise ValueError(f"Invalid {label}: expected a numeric value.")


def _validate_currency(currency):
    """Validate an optional currency display symbol."""
    if currency is None:
        return None
    if not isinstance(currency, str):
        raise ValueError("Currency must be a string symbol such as ₹, $, €, or £.")

    cleaned = currency.strip()
    if not cleaned:
        return None

    if cleaned not in SUPPORTED_CURRENCIES:
        supported = ", ".join(sorted(SUPPORTED_CURRENCIES))
        raise ValueError(
            f"Unsupported currency symbol: '{cleaned}'. Supported symbols: {supported}."
        )
    return cleaned


def _normalize_operation(operation):
    """Validate and normalize a percentage operation key."""
    if not isinstance(operation, str):
        raise ValueError("Operation name must be a string.")

    cleaned = operation.strip().lower()
    if cleaned not in SUPPORTED_OPERATIONS:
        supported = ", ".join(sorted(SUPPORTED_OPERATIONS))
        raise ValueError(
            f"Unsupported percentage operation: '{operation}'. "
            f"Supported operations are: {supported}."
        )
    return cleaned


def _round_decimal(value, places):
    """Round a Decimal using ROUND_HALF_UP to the requested quantum.

    For huge values beyond the 28-digit quantize window (e.g., 1e400),
    exact integers have no fractional digits to round and are returned as-is.
    """
    try:
        rounded = value.quantize(places, rounding=ROUND_HALF_UP)
    except InvalidOperation as error:
        if value == value.to_integral_value():
            return _normalize_zero(value)
        raise ValueError(
            "Result is too large to round at the requested precision."
        ) from error
    return _normalize_zero(rounded)


def _strip_decimal(value):
    """Format a Decimal without scientific notation or unnecessary trailing zeros."""
    normalized = _normalize_zero(value)
    text = format(normalized, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def _format_number(value, places=NUMBER_PLACES):
    """Format a plain Decimal rounded with ROUND_HALF_UP."""
    return _strip_decimal(_round_decimal(value, places))


def _format_percent(value):
    """Format a percentage Decimal rounded to 2 decimal places (ROUND_HALF_UP)."""
    return f"{_strip_decimal(_round_decimal(value, PERCENT_PLACES))}%"


def _format_amount(value, currency=None):
    """Format a monetary/numeric amount with optional currency prefix.

    Whole amounts display without decimals (e.g., '₹1000').
    Fractional currency amounts display 2 decimal places (e.g., '₹100.50').
    """
    if currency is None:
        return _format_number(value)

    rounded = _round_decimal(value, CURRENCY_PLACES)
    sign = "-" if rounded < _ZERO else ""
    magnitude = abs(rounded)

    if magnitude == magnitude.to_integral_value():
        return f"{sign}{currency}{format(magnitude.to_integral_value(), 'f')}"
    return f"{sign}{currency}{format(magnitude, 'f')}"


def _to_safe_float(value):
    """Convert a Decimal to float for CalculationResult.result compatibility.

    Returns `(float_value_or_none, is_approximate)` so callers know whether
    any Decimal precision was lost during float conversion.
    """
    try:
        approx = float(value)
    except OverflowError:
        return None, True

    if not math.isfinite(approx):
        return None, True

    if approx == 0:
        approx = 0.0

    is_approx = Decimal(str(approx)) != value
    return approx, is_approx


def percentage_of(number, percentage):
    """Return `percentage`% of `number` as a Decimal."""
    valid_number = _validate_decimal(number, "number")
    valid_percentage = _validate_decimal(percentage, "percentage")

    with localcontext() as ctx:
        ctx.prec = DECIMAL_PRECISION
        result = (valid_number * valid_percentage) / _HUNDRED
    return _normalize_zero(result)


def what_percentage(part, whole):
    """Return what percentage `part` is of `whole` as a Decimal."""
    valid_part = _validate_decimal(part, "part")
    valid_whole = _validate_decimal(whole, "whole")

    if valid_whole == _ZERO:
        raise ValueError(
            "Cannot calculate percentage of zero (division by zero)."
        )

    with localcontext() as ctx:
        ctx.prec = DECIMAL_PRECISION
        result = (valid_part / valid_whole) * _HUNDRED
    return _normalize_zero(result)


def percentage_increase(number, percentage):
    """Return `number` increased by a non-negative `percentage`% as a Decimal."""
    valid_number = _validate_decimal(number, "number")
    valid_percentage = _validate_decimal(percentage, "percentage")

    if valid_percentage < _ZERO:
        raise ValueError(
            "Percentage for increase cannot be negative. "
            "Use percentage_decrease() instead."
        )

    with localcontext() as ctx:
        ctx.prec = DECIMAL_PRECISION
        increase_amount = (valid_number * valid_percentage) / _HUNDRED
        result = valid_number + increase_amount
    return _normalize_zero(result)


def percentage_decrease(number, percentage):
    """Return `number` decreased by a non-negative `percentage`% as a Decimal."""
    valid_number = _validate_decimal(number, "number")
    valid_percentage = _validate_decimal(percentage, "percentage")

    if valid_percentage < _ZERO:
        raise ValueError(
            "Percentage for decrease cannot be negative. "
            "Use percentage_increase() instead."
        )

    with localcontext() as ctx:
        ctx.prec = DECIMAL_PRECISION
        decrease_amount = (valid_number * valid_percentage) / _HUNDRED
        result = valid_number - decrease_amount
    return _normalize_zero(result)


def percentage_difference(first, second):
    """Return the symmetric percentage difference between `first` and `second`.

    Uses: `|first - second| / |(first + second) / 2| * 100`.
    """
    valid_first = _validate_decimal(first, "first number")
    valid_second = _validate_decimal(second, "second number")

    with localcontext() as ctx:
        ctx.prec = DECIMAL_PRECISION
        average = (valid_first + valid_second) / _TWO
        if average == _ZERO:
            raise ValueError(
                "Cannot calculate percentage difference when the average of the "
                "two numbers is zero."
            )
        difference = abs(valid_first - valid_second)
        result = (difference / abs(average)) * _HUNDRED
    return _normalize_zero(result)


def _resolve_operation(operation, number, percentage=None, second_number=None, currency=None):
    """Validate arguments and execute the requested percentage operation."""
    op = _normalize_operation(operation)
    valid_currency = _validate_currency(currency)
    num = _validate_decimal(number, "number")

    if op in ("percentage_of", "percentage_increase", "percentage_decrease"):
        if percentage is None:
            raise ValueError(f"The '{op}' operation requires a percentage.")
        if second_number is not None:
            raise ValueError(f"The '{op}' operation does not accept second_number.")
        pct = _validate_decimal(percentage, "percentage")

        if op == "percentage_of":
            exact = percentage_of(num, pct)
            expression = f"{_format_percent(pct)} of {_format_amount(num, valid_currency)}"
            formatted = _format_amount(exact, valid_currency)
            rounded = _round_decimal(exact, CURRENCY_PLACES if valid_currency else NUMBER_PLACES)
            extra = {"percentage": str(pct), "base_number": str(num)}
        elif op == "percentage_increase":
            exact = percentage_increase(num, pct)
            change_amount = percentage_of(num, pct)
            expression = f"Increase {_format_amount(num, valid_currency)} by {_format_percent(pct)}"
            formatted = _format_amount(exact, valid_currency)
            rounded = _round_decimal(exact, CURRENCY_PLACES if valid_currency else NUMBER_PLACES)
            extra = {
                "percentage": str(pct),
                "base_number": str(num),
                "change_amount": str(change_amount),
            }
        else:
            exact = percentage_decrease(num, pct)
            change_amount = percentage_of(num, pct)
            expression = f"Decrease {_format_amount(num, valid_currency)} by {_format_percent(pct)}"
            formatted = _format_amount(exact, valid_currency)
            rounded = _round_decimal(exact, CURRENCY_PLACES if valid_currency else NUMBER_PLACES)
            extra = {
                "percentage": str(pct),
                "base_number": str(num),
                "change_amount": str(change_amount),
            }
        return op, num, pct, None, valid_currency, exact, rounded, expression, formatted, extra

    # Two-number operations: what_percentage, percentage_difference
    if second_number is None:
        raise ValueError(f"The '{op}' operation requires second_number.")
    if percentage is not None:
        raise ValueError(f"The '{op}' operation does not accept percentage.")
    num2 = _validate_decimal(second_number, "second_number")

    if op == "what_percentage":
        exact = what_percentage(num, num2)
        expression = (
            f"{_format_amount(num, valid_currency)} as a % of "
            f"{_format_amount(num2, valid_currency)}"
        )
        formatted = _format_percent(exact)
        rounded = _round_decimal(exact, PERCENT_PLACES)
        extra = {"part": str(num), "whole": str(num2)}
    else:
        exact = percentage_difference(num, num2)
        expression = (
            f"Percentage difference between {_format_amount(num, valid_currency)} "
            f"and {_format_amount(num2, valid_currency)}"
        )
        formatted = _format_percent(exact)
        rounded = _round_decimal(exact, PERCENT_PLACES)
        extra = {"first": str(num), "second": str(num2)}

    return op, num, None, num2, valid_currency, exact, rounded, expression, formatted, extra


def build_percentage_steps(
    operation, number, percentage=None, second_number=None, currency=None
):
    """Build beginner-friendly step-by-step explanations for percentage operations."""
    (
        op,
        num,
        pct,
        num2,
        valid_currency,
        exact,
        rounded,
        expression,
        formatted,
        _,
    ) = _resolve_operation(operation, number, percentage, second_number, currency)

    amt_text = _format_amount(num, valid_currency)

    if op == "percentage_of":
        with localcontext() as ctx:
            ctx.prec = DECIMAL_PRECISION
            decimal_factor = pct / _HUNDRED
        factor_text = _strip_decimal(decimal_factor)
        return [
            "**Step 1:** Identify the operation: **Percentage Of**.",
            f"**Step 2:** Convert the percentage to a decimal: `{_format_percent(pct)} = {_strip_decimal(pct)} ÷ 100 = {factor_text}`.",
            f"**Step 3:** Multiply by `{amt_text}`: `{factor_text} × {amt_text} = {formatted}`.",
            f"**Step 4:** Final Answer: **{formatted}**",
        ]

    if op == "what_percentage":
        amt2_text = _format_amount(num2, valid_currency)
        with localcontext() as ctx:
            ctx.prec = DECIMAL_PRECISION
            ratio = num / num2
        ratio_text = _format_number(ratio)
        return [
            "**Step 1:** Identify the operation: **What Percentage**.",
            f"**Step 2:** Divide the part by the whole: `{amt_text} ÷ {amt2_text} = {ratio_text}`.",
            f"**Step 3:** Multiply by `100` to convert to a percentage: `{ratio_text} × 100 = {formatted}`.",
            f"**Step 4:** Final Answer: **{formatted}**",
        ]

    if op == "percentage_increase":
        change = percentage_of(num, pct)
        change_text = _format_amount(change, valid_currency)
        return [
            "**Step 1:** Identify the operation: **Percentage Increase**.",
            f"**Step 2:** Calculate the increase amount: `{_format_percent(pct)} of {amt_text} = {change_text}`.",
            f"**Step 3:** Add the increase to the original value: `{amt_text} + {change_text} = {formatted}`.",
            f"**Step 4:** Final Answer: **{formatted}**",
        ]

    if op == "percentage_decrease":
        change = percentage_of(num, pct)
        change_text = _format_amount(change, valid_currency)
        return [
            "**Step 1:** Identify the operation: **Percentage Decrease**.",
            f"**Step 2:** Calculate the decrease amount: `{_format_percent(pct)} of {amt_text} = {change_text}`.",
            f"**Step 3:** Subtract the decrease from the original value: `{amt_text} - {change_text} = {formatted}`.",
            f"**Step 4:** Final Answer: **{formatted}**",
        ]

    # op == "percentage_difference"
    amt2_text = _format_amount(num2, valid_currency)
    with localcontext() as ctx:
        ctx.prec = DECIMAL_PRECISION
        diff = abs(num - num2)
        avg = abs((num + num2) / _TWO)
    diff_text = _format_amount(diff, valid_currency)
    avg_text = _format_amount(avg, valid_currency)
    rounding_note = (
        f" *(rounded to 2 decimal places using ROUND_HALF_UP; exact starts with `{str(exact)[:12]}%`)*"
        if rounded != exact
        else ""
    )
    return [
        "**Step 1:** Identify the operation: **Percentage Difference**.",
        f"**Step 2:** Find the absolute difference: `|{amt_text} - {amt2_text}| = {diff_text}`.",
        f"**Step 3:** Find the average magnitude: `|({amt_text} + {amt2_text}) ÷ 2| = {avg_text}`.",
        f"**Step 4:** Divide difference by average and multiply by `100`: `({diff_text} ÷ {avg_text}) × 100 = {formatted}`{rounding_note}.",
        f"**Step 5:** Final Answer: **{formatted}**",
    ]


def calculate_percentage(
    operation, number, percentage=None, second_number=None, currency=None
):
    """Execute a percentage operation and return a CalculationResult.

    Precision strategy (without modifying the shared `CalculationResult` model):
    - `result` stores a compatible `float` approximation (or `None` if it overflows).
    - `details["exact_result"]` stores the lossless `Decimal` string.
    - `details["rounded_result"]` stores the `ROUND_HALF_UP` display string.
    - `details["result_is_approximate_float"]` flags whether float conversion lost precision.
    """
    (
        op,
        num,
        pct,
        num2,
        valid_currency,
        exact,
        rounded,
        expression,
        formatted,
        extra,
    ) = _resolve_operation(operation, number, percentage, second_number, currency)

    steps = build_percentage_steps(
        op, num, percentage=pct, second_number=num2, currency=valid_currency
    )
    float_result, is_approx = _to_safe_float(exact)

    details = {
        "operation": op,
        "currency": valid_currency,
        "exact_result": str(exact),
        "rounded_result": str(rounded),
        "rounding_mode": "ROUND_HALF_UP",
        "result_is_approximate_float": is_approx,
        "precision": "decimal",
        **extra,
    }

    return CalculationResult(
        kind="percentage",
        expression=expression,
        result=float_result,
        formatted_result=formatted,
        steps=steps,
        details=details,
        graph_spec=None,
        source="local",
    )
