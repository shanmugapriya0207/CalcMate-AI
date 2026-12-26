"""Powers and roots calculation module for CalcMate AI (Stage 4A.1).

This module is pure Python (standard library only) and UI-independent.
It never uses `eval()` and validates every input before computing a result.
"""

import math

from calculator.models import CalculationResult
from calculator.operations import format_number


MAX_EXPONENT = 1000

SUPPORTED_OPERATIONS = {
    "square",
    "cube",
    "power",
    "square_root",
    "cube_root",
}


def _validate_number(value, label="number"):
    """Validate that value is a finite int or float (rejecting booleans)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Invalid {label}: expected a real number.")

    try:
        numeric_value = float(value)
    except OverflowError as error:
        raise ValueError(
            f"Invalid {label}: number is too large to process safely."
        ) from error

    if not math.isfinite(numeric_value):
        raise ValueError(f"Invalid {label}: NaN and Infinity are not supported.")

    return 0.0 if numeric_value == 0 else numeric_value


def _normalize_operation(operation):
    """Validate and normalize an advanced operation key."""
    if not isinstance(operation, str):
        raise ValueError("Operation name must be a string.")

    cleaned = operation.strip().lower()
    if cleaned not in SUPPORTED_OPERATIONS:
        supported = ", ".join(sorted(SUPPORTED_OPERATIONS))
        raise ValueError(
            f"Unsupported advanced operation: '{operation}'. "
            f"Supported operations are: {supported}."
        )
    return cleaned


def _format_base(value):
    """Wrap negative bases in parentheses when displaying powers (e.g., (-2)^3)."""
    text = format_number(value)
    return f"({text})" if value < 0 else text


def power(base, exponent):
    """Return base raised to exponent with strict safety checks.

    Guards against invalid types, booleans, NaN/Infinity, zero raised to a
    negative power, non-integer powers of negative bases, huge exponents,
    and floating-point overflow.
    """
    valid_base = _validate_number(base, "base")
    valid_exponent = _validate_number(exponent, "exponent")

    if abs(valid_exponent) > MAX_EXPONENT:
        raise ValueError(
            f"Exponent is out of range. Please use an exponent between "
            f"-{MAX_EXPONENT} and {MAX_EXPONENT}."
        )

    if valid_base == 0 and valid_exponent < 0:
        raise ValueError(
            "Cannot raise zero to a negative power (division by zero)."
        )

    if valid_base < 0 and not valid_exponent.is_integer():
        raise ValueError(
            "Cannot compute a non-integer power or even root of a negative number "
            "using real numbers. For negative cube roots, use cube_root()."
        )

    try:
        result = math.pow(valid_base, valid_exponent)
    except OverflowError as error:
        raise ValueError(
            "Result is too large to calculate safely (overflow)."
        ) from error
    except ValueError as error:
        raise ValueError(
            "Cannot compute this power using real numbers."
        ) from error

    if not math.isfinite(result):
        raise ValueError("Result is not a finite number.")

    return 0.0 if result == 0 else result


def square_root(number):
    """Return the real non-negative square root of number."""
    valid_number = _validate_number(number, "number")

    if valid_number < 0:
        raise ValueError(
            "Cannot calculate the square root (or any even root) of a negative "
            "number using real numbers."
        )

    result = math.sqrt(valid_number)
    return 0.0 if result == 0 else result


def cube_root(number):
    """Return the real cube root of number, supporting negative inputs."""
    valid_number = _validate_number(number, "number")

    # math.cbrt handles negative numbers directly and preserves precision
    result = math.cbrt(valid_number)
    return 0.0 if result == 0 else result


def _resolve_operation(operation, number, exponent=None):
    """Validate arguments and compute expression, result, kind, and details."""
    op = _normalize_operation(operation)
    valid_number = _validate_number(number, "number")

    if op == "power":
        if exponent is None:
            raise ValueError("The 'power' operation requires an exponent.")
        valid_exponent = _validate_number(exponent, "exponent")
        result = power(valid_number, valid_exponent)
        expression = f"{_format_base(valid_number)}^{format_number(valid_exponent)}"
        details = {
            "operation": "power",
            "base": valid_number,
            "exponent": valid_exponent,
        }
        return op, valid_number, valid_exponent, "power", expression, result, details

    if exponent is not None:
        raise ValueError(f"The '{op}' operation does not accept an exponent.")

    if op == "square":
        result = power(valid_number, 2)
        expression = f"{_format_base(valid_number)}²"
        details = {"operation": "square", "base": valid_number, "exponent": 2.0}
        return op, valid_number, 2.0, "power", expression, result, details

    if op == "cube":
        result = power(valid_number, 3)
        expression = f"{_format_base(valid_number)}³"
        details = {"operation": "cube", "base": valid_number, "exponent": 3.0}
        return op, valid_number, 3.0, "power", expression, result, details

    if op == "square_root":
        result = square_root(valid_number)
        expression = f"√{format_number(valid_number)}"
        details = {"operation": "square_root", "number": valid_number, "root_degree": 2}
        return op, valid_number, None, "root", expression, result, details

    # op == "cube_root"
    result = cube_root(valid_number)
    expression = f"∛{_format_base(valid_number)}"
    details = {"operation": "cube_root", "number": valid_number, "root_degree": 3}
    return op, valid_number, None, "root", expression, result, details


def build_advanced_steps(operation, number, exponent=None):
    """Build beginner-friendly step-by-step explanations for powers and roots."""
    op, num, exp, _, expression, result, _ = _resolve_operation(
        operation, number, exponent
    )

    base_text = format_number(num)
    wrapped_base = _format_base(num)
    answer = format_number(result)

    if op == "square":
        return [
            "**Step 1:** Identify the operation: **Square** (raise to the power of 2).",
            f"**Step 2:** Write out the expression: `{expression}`.",
            f"**Step 3:** Multiply the number by itself: `{wrapped_base} × {wrapped_base} = {answer}`.",
            f"**Step 4:** Final Answer: **{answer}**",
        ]

    if op == "cube":
        return [
            "**Step 1:** Identify the operation: **Cube** (raise to the power of 3).",
            f"**Step 2:** Write out the expression: `{expression}`.",
            f"**Step 3:** Multiply the number by itself three times: "
            f"`{wrapped_base} × {wrapped_base} × {wrapped_base} = {answer}`.",
            f"**Step 4:** Final Answer: **{answer}**",
        ]

    if op == "power":
        exp_text = format_number(exp)
        steps = [
            "**Step 1:** Identify the operation: **Power** (exponentiation).",
            f"**Step 2:** Write out the expression: `{expression}`.",
        ]

        if exp == 0:
            if num == 0:
                steps.append(
                    "**Step 3:** By standard calculator convention, `0^0 = 1`."
                )
            else:
                steps.append(
                    f"**Step 3:** Any non-zero number raised to the power of `0` equals `1`: `{expression} = 1`."
                )
        elif exp < 0:
            pos_exp = abs(exp)
            pos_exp_text = format_number(pos_exp)
            steps.append(
                f"**Step 3:** Apply the negative exponent rule (`a^-n = 1 / a^n`): "
                f"`{expression} = 1 / {wrapped_base}^{pos_exp_text}`."
            )
            try:
                denominator = power(num, pos_exp)
                denom_text = format_number(denominator)
                steps.append(
                    f"**Step 4:** Compute the positive power `{wrapped_base}^{pos_exp_text} = {denom_text}`, "
                    f"then divide: `1 / {denom_text} = {answer}`."
                )
            except ValueError:
                steps.append(
                    f"**Step 4:** Evaluate the reciprocal directly: `{expression} = {answer}`."
                )
        else:
            steps.append(
                f"**Step 3:** Raise `{base_text}` to the power of `{exp_text}`: `{expression} = {answer}`."
            )

        final_step_number = len(steps) + 1
        steps.append(f"**Step {final_step_number}:** Final Answer: **{answer}**")
        return steps

    if op == "square_root":
        return [
            "**Step 1:** Identify the operation: **Square Root** (`√`).",
            f"**Step 2:** Write out the expression: `{expression}`.",
            f"**Step 3:** Find the non-negative number that multiplies by itself to give "
            f"`{base_text}`: `{answer} × {answer} ≈ {base_text}`."
            if not math.isclose(result * result, num, rel_tol=1e-12, abs_tol=1e-12)
            else f"**Step 3:** Find the non-negative number that multiplies by itself to give "
            f"`{base_text}`: `{answer} × {answer} = {base_text}`.",
            f"**Step 4:** Final Answer: **{answer}**",
        ]

    # op == "cube_root"
    wrapped_answer = _format_base(result)
    return [
        "**Step 1:** Identify the operation: **Cube Root** (`∛`).",
        f"**Step 2:** Write out the expression: `{expression}`.",
        f"**Step 3:** Find the number that multiplies by itself three times to give "
        f"`{base_text}`: `{wrapped_answer} × {wrapped_answer} × {wrapped_answer} = {base_text}`.",
        f"**Step 4:** Final Answer: **{answer}**",
    ]


def calculate_advanced(operation, number, exponent=None):
    """Execute a supported power or root operation and return CalculationResult."""
    op, num, exp, kind, expression, result, details = _resolve_operation(
        operation, number, exponent
    )
    steps = build_advanced_steps(op, num, None if op != "power" else exp)

    return CalculationResult(
        kind=kind,
        expression=expression,
        result=result,
        formatted_result=format_number(result),
        steps=steps,
        details=details,
        graph_spec=None,
        source="local",
    )
