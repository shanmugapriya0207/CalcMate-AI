"""Core arithmetic logic for CalcMate AI.

This file is intentionally separate from the Streamlit UI so the math
functions are easy to read, test, and reuse in future milestones.
"""

from decimal import Decimal


def add(first_number, second_number):
    """Return the sum of two numbers."""
    return first_number + second_number


def subtract(first_number, second_number):
    """Return the result of subtracting the second number from the first."""
    return first_number - second_number


def multiply(first_number, second_number):
    """Return the product of two numbers."""
    return first_number * second_number


def divide(first_number, second_number):
    """Return the quotient of two numbers, guarding against division by zero."""
    if second_number == 0:
        raise ValueError("Cannot divide by zero. Please enter a non-zero number.")
    return first_number / second_number


# Maps each operation key to its display name, symbol, and Python function.
OPERATIONS = {
    "addition": {
        "label": "Addition",
        "symbol": "+",
        "func": add,
    },
    "subtraction": {
        "label": "Subtraction",
        "symbol": "-",
        "func": subtract,
    },
    "multiplication": {
        "label": "Multiplication",
        "symbol": "×",
        "func": multiply,
    },
    "division": {
        "label": "Division",
        "symbol": "÷",
        "func": divide,
    },
}


def format_number(value):
    """Format a number cleanly for display (e.g., 4.0 -> '4')."""
    if value == 0:
        return "0"

    if isinstance(value, float) and value.is_integer():
        return str(int(value))

    # Avoid tiny binary floating-point artifacts like 0.1 + 0.2 = 0.30000000000000004
    if abs(value) >= 1e-10:
        rounded = round(value, 10)
        if isinstance(rounded, float) and rounded.is_integer():
            return str(int(rounded))
        return format(Decimal(str(rounded)).normalize(), "f")

    return str(value)


def calculate(operation, first_number, second_number):
    """Run the selected arithmetic operation and return the result."""
    if operation not in OPERATIONS:
        raise ValueError(f"Unsupported operation: {operation}")

    math_function = OPERATIONS[operation]["func"]
    return math_function(first_number, second_number)


def build_steps(operation, first_number, second_number, result):
    """Create a beginner-friendly list of calculation steps."""
    if operation not in OPERATIONS:
        raise ValueError(f"Unsupported operation: {operation}")

    info = OPERATIONS[operation]
    label = info["label"]
    symbol = info["symbol"]

    num1 = format_number(first_number)
    num2 = format_number(second_number)
    answer = format_number(result)
    expression = f"{num1} {symbol} {num2}"

    steps = [
        f"**Step 1:** Identify the operation: **{label}** ({symbol}).",
        f"**Step 2:** Write out the expression: `{expression}`.",
    ]

    if operation == "addition":
        steps.append(
            f"**Step 3:** Add the two numbers together: `{num1} + {num2} = {answer}`."
        )
    elif operation == "subtraction":
        steps.append(
            f"**Step 3:** Subtract `{num2}` from `{num1}`: `{num1} - {num2} = {answer}`."
        )
    elif operation == "multiplication":
        steps.append(
            f"**Step 3:** Multiply `{num1}` by `{num2}`: `{num1} × {num2} = {answer}`."
        )
    elif operation == "division":
        steps.append(
            f"**Step 3:** Divide `{num1}` by `{num2}`: `{num1} ÷ {num2} = {answer}`."
        )
        # Add a helpful remainder note for positive whole numbers that do not divide evenly
        if (
            first_number.is_integer()
            and second_number.is_integer()
            and second_number > 0
            and first_number >= 0
            and int(first_number) % int(second_number) != 0
        ):
            quotient = int(first_number) // int(second_number)
            remainder = int(first_number) % int(second_number)
            steps.append(
                f"*(Tip: As whole numbers, that's **{quotient}** with a remainder of **{remainder}**.)*"
            )

    steps.append(f"**Step 4:** Final Answer: **{answer}**")
    return steps
