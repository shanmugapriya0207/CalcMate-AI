"""Safe BODMAS & multi-step expression evaluator for CalcMate AI (Stage 4A.4).

Uses Python's standard-library `ast` module with a strict allowlist of
mathematical nodes and operators. Never uses `eval()`, `exec()`, or
unrestricted expression execution.
"""

import ast
import math
import re

from calculator.advanced_ops import MAX_EXPONENT, power
from calculator.models import CalculationResult
from calculator.operations import add, divide, format_number, multiply, subtract


# Explicit, configurable safety limits
MAX_EXPRESSION_LENGTH = 200
MAX_AST_NODES = 64
MAX_NESTING_DEPTH = 16
MAX_LITERAL_VALUE = 1e100
MAX_RESULT_MAGNITUDE = 1e300
SCIENTIFIC_LARGE_THRESHOLD = 1e15
SCIENTIFIC_SMALL_THRESHOLD = 1e-10

_ALLOWED_BINARY_OPS = (
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.FloorDiv,
    ast.Mod,
    ast.Pow,
)

_ALLOWED_UNARY_OPS = (
    ast.UAdd,
    ast.USub,
)

_OPERATOR_META = {
    ast.Add: ("Add", "+", add),
    ast.Sub: ("Subtract", "-", subtract),
    ast.Mult: ("Multiply", "×", multiply),
    ast.Div: ("Divide", "÷", divide),
    ast.FloorDiv: ("Floor divide", "//", lambda a, b: a // b),
    ast.Mod: ("Modulo", "%", lambda a, b: a % b),
    ast.Pow: ("Power", "^", power),
}

_UNICODE_REPLACEMENTS = str.maketrans(
    {
        "×": "*",
        "÷": "/",
        "−": "-",
    }
)


def _normalize_zero(value):
    """Convert -0.0 to 0.0."""
    return 0.0 if value == 0 else value


def _validate_positive_int(value, name):
    """Validate that a configurable safety limit is a positive int (not bool)."""
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer.")
    return value


def _normalize_expression(expression):
    """Translate user-friendly symbols (^, ×, ÷, −) and harmless whitespace."""
    normalized = expression.translate(_UNICODE_REPLACEMENTS).replace("^", "**")
    return re.sub(r"\s+", " ", normalized)


def _check_parentheses_depth(text, max_depth=MAX_NESTING_DEPTH):
    """Validate balanced parentheses and enforce nesting depth limit."""
    depth = 0
    for char in text:
        if char == "(":
            depth += 1
            if depth > max_depth:
                raise ValueError(
                    f"Expression nesting is too deep (maximum depth is {max_depth})."
                )
        elif char == ")":
            depth -= 1
            if depth < 0:
                raise ValueError("Invalid syntax: unmatched closing parenthesis ')'.")

    if depth != 0:
        raise ValueError("Invalid syntax: unmatched opening parenthesis '('.")


def _validate_numeric_result(value):
    """Ensure every intermediate and final result is finite and within limits."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Calculation produced an invalid non-numeric result.")

    numeric_value = float(value)
    if not math.isfinite(numeric_value):
        raise ValueError("Result is not finite (NaN or Infinity is not allowed).")

    if abs(numeric_value) > MAX_RESULT_MAGNITUDE:
        raise ValueError("Result exceeds the maximum allowed magnitude.")

    return _normalize_zero(numeric_value)


def _validate_ast(tree, max_nodes=MAX_AST_NODES, max_depth=MAX_NESTING_DEPTH):
    """Validate AST node count, nesting depth, and strict node/operator allowlist.

    Returns `(node_count, max_depth_seen)`.
    """
    node_count = sum(1 for _ in ast.walk(tree))
    if node_count > max_nodes:
        raise ValueError(
            f"Expression is too complex ({node_count} nodes; maximum is {max_nodes})."
        )

    if not isinstance(tree, ast.Expression):
        raise ValueError("Unsupported expression structure.")

    max_depth_seen = 0

    def walk_node(node, depth):
        nonlocal max_depth_seen
        if depth > max_depth_seen:
            max_depth_seen = depth
        if depth > max_depth:
            raise ValueError(
                f"Expression nesting is too deep (maximum depth is {max_depth})."
            )

        if isinstance(node, ast.Constant):
            value = node.value
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(
                    "Only integer and decimal numeric literals are allowed."
                )
            try:
                numeric_value = float(value)
            except OverflowError as error:
                raise ValueError(
                    "Numeric literal is too large to evaluate safely."
                ) from error
            if not math.isfinite(numeric_value):
                raise ValueError("NaN and Infinity literals are not allowed.")
            if abs(numeric_value) > MAX_LITERAL_VALUE:
                raise ValueError("Numeric literal exceeds the maximum allowed size.")
            return

        if isinstance(node, ast.UnaryOp):
            if not isinstance(node.op, _ALLOWED_UNARY_OPS):
                raise ValueError("Unsupported unary operator.")
            walk_node(node.operand, depth + 1)
            return

        if isinstance(node, ast.BinOp):
            if not isinstance(node.op, _ALLOWED_BINARY_OPS):
                raise ValueError("Unsupported binary operator.")
            walk_node(node.left, depth + 1)
            walk_node(node.right, depth + 1)
            return

        # Explicitly block names, calls, attributes, imports, containers, strings, etc.
        raise ValueError(
            f"Unsupported expression element: '{type(node).__name__}'. "
            "Only numbers, parentheses, and basic arithmetic operators are allowed."
        )

    walk_node(tree.body, 1)
    return node_count, max_depth_seen


def _format_value(value):
    """Format finite floats cleanly, using scientific notation for extreme values."""
    if value == 0:
        return "0"
    magnitude = abs(value)
    if magnitude >= SCIENTIFIC_LARGE_THRESHOLD or magnitude < SCIENTIFIC_SMALL_THRESHOLD:
        return f"{value:.6g}"
    return format_number(value)


def _format_operand(value):
    """Format a number cleanly, wrapping negative numbers for readability."""
    text = _format_value(value)
    return f"({text})" if value < 0 else text


def _eval_node(node, step_records):
    """Recursively evaluate a validated AST node and record every real step."""
    if isinstance(node, ast.Constant):
        return _normalize_zero(float(node.value))

    if isinstance(node, ast.UnaryOp):
        operand_is_literal = isinstance(node.operand, ast.Constant)
        value = _eval_node(node.operand, step_records)

        if isinstance(node.op, ast.USub):
            result = _validate_numeric_result(-value)
            if not operand_is_literal:
                operand_text = _format_operand(value)
                result_text = _format_value(result)
                step_records.append(
                    {
                        "operation": "negate",
                        "expression": f"-{operand_text}",
                        "result": result,
                        "text": f"Negate {operand_text} = {result_text}.",
                    }
                )
            return result

        # Unary plus (+x)
        result = _validate_numeric_result(+value)
        return result

    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left, step_records)
        right = _eval_node(node.right, step_records)
        op_type = type(node.op)
        verb, symbol, func = _OPERATOR_META[op_type]

        if op_type in (ast.Div, ast.FloorDiv) and right == 0:
            raise ValueError("Cannot divide by zero.")
        if op_type is ast.Mod and right == 0:
            raise ValueError("Cannot calculate modulo by zero.")

        if op_type is ast.Pow:
            if abs(right) > MAX_EXPONENT:
                raise ValueError(
                    f"Exponent is out of range. Please use an exponent between "
                    f"-{MAX_EXPONENT} and {MAX_EXPONENT}."
                )
            raw_result = func(left, right)
        else:
            raw_result = func(left, right)

        result = _validate_numeric_result(raw_result)
        left_text = _format_operand(left) if op_type is ast.Pow else _format_value(left)
        right_text = _format_operand(right)
        res_text = _format_value(result)

        if op_type is ast.Pow:
            expr_text = f"{left_text}^{right_text}"
        else:
            expr_text = f"{left_text} {symbol} {right_text}"

        step_records.append(
            {
                "operation": verb.lower().replace(" ", "_"),
                "expression": expr_text,
                "result": result,
                "text": f"{verb} {expr_text} = {res_text}.",
            }
        )
        return result

    raise ValueError("Unsupported AST node encountered during evaluation.")


def evaluate_expression(
    expression,
    max_length=MAX_EXPRESSION_LENGTH,
    max_nodes=MAX_AST_NODES,
    max_depth=MAX_NESTING_DEPTH,
):
    """Safely evaluate a mathematical expression and return a CalculationResult.

    All steps in `result.steps` are recorded directly as each AST node is
    evaluated (brackets and higher-precedence operations first).
    """
    _validate_positive_int(max_length, "max_length")
    _validate_positive_int(max_nodes, "max_nodes")
    _validate_positive_int(max_depth, "max_depth")

    if not isinstance(expression, str):
        raise ValueError("Expression must be a string.")

    original = expression.strip()
    if not original:
        raise ValueError("Please enter a mathematical expression.")

    if len(original) > max_length:
        raise ValueError(
            f"Expression is too long ({len(original)} characters; maximum is {max_length})."
        )

    _check_parentheses_depth(original, max_depth=max_depth)
    normalized = _normalize_expression(original)

    try:
        tree = ast.parse(normalized, mode="eval")
    except (SyntaxError, ValueError, RecursionError) as error:
        raise ValueError(
            "Invalid mathematical expression syntax. Check brackets and operators."
        ) from error

    node_count, max_depth_seen = _validate_ast(
        tree, max_nodes=max_nodes, max_depth=max_depth
    )

    step_records = []
    final_value = _eval_node(tree.body, step_records)
    formatted_final = _format_value(final_value)

    if step_records:
        steps = [
            f"**Step {index}:** {record['text']}"
            for index, record in enumerate(step_records, start=1)
        ]
    else:
        steps = [f"**Step 1:** Value is **{formatted_final}**."]

    details = {
        "operation": "expression",
        "result_meaning": "expression_value",
        "normalized_expression": normalized,
        "float_result": str(final_value),
        "step_count": len(step_records),
        "step_records": step_records,
        "node_count": node_count,
        "max_depth": max_depth_seen,
        "precision": "float",
    }

    return CalculationResult(
        kind="expression",
        expression=original,
        result=final_value,
        formatted_result=formatted_final,
        steps=steps,
        details=details,
        graph_spec=None,
        source="local",
    )
