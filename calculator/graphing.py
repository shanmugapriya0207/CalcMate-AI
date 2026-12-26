"""Safe single-variable mathematical graphing engine for CalcMate AI (Stage 4A.5).

Uses only Python's standard library (`ast`, `io`, `math`, `re`, `tokenize`).
Never uses `eval()`, `exec()`, unrestricted compilation, or arbitrary calls.
Returns a `CalculationResult` with `kind="graph"`, `result=None`, and a
strictly JSON-serializable `graph_spec` (using `None` for undefined points).
"""

import ast
import io
import math
import re
import tokenize

from calculator.advanced_ops import MAX_EXPONENT, cube_root, power, square_root
from calculator.models import CalculationResult
from calculator.operations import add, divide, format_number, multiply, subtract


# Explicit range, sampling, and AST safety limits
DEFAULT_X_MIN = -10.0
DEFAULT_X_MAX = 10.0
DEFAULT_NUM_POINTS = 201
MIN_NUM_POINTS = 2
MAX_NUM_POINTS = 501
MAX_X_MAGNITUDE = 1e6

MAX_EXPRESSION_LENGTH = 200
MAX_AST_NODES = 64
MAX_NESTING_DEPTH = 16
MAX_LITERAL_VALUE = 1e100
MAX_RESULT_MAGNITUDE = 1e300

_TAN_POLE_EPSILON = 1e-9
_EXP_MAX_ARG = 709.0  # math.exp overflows float64 above ~709.78

_ALLOWED_VARIABLE = "x"
_ALLOWED_CONSTANTS = {
    "pi": math.pi,
    "e": math.e,
}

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

_UNICODE_REPLACEMENTS = str.maketrans(
    {
        "×": "*",
        "÷": "/",
        "−": "-",
    }
)

_PREFIX_PATTERN = re.compile(
    r"^(?:y|f\s*\(\s*x\s*\))\s*=\s*(.*)$", re.IGNORECASE
)


class _DomainError(Exception):
    """Raised when an expression is undefined at a single sampled x value."""


def _safe_tan(value):
    if abs(math.cos(value)) < _TAN_POLE_EPSILON:
        raise _DomainError("Tangent asymptote.")
    return math.tan(value)


def _safe_sqrt(value):
    try:
        return square_root(value)
    except ValueError as error:
        raise _DomainError(str(error)) from error


def _safe_cbrt(value):
    try:
        return cube_root(value)
    except ValueError as error:
        raise _DomainError(str(error)) from error


def _safe_exp(value):
    if value > _EXP_MAX_ARG:
        raise _DomainError("Exponential overflow.")
    try:
        return math.exp(value)
    except OverflowError as error:
        raise _DomainError("Exponential overflow.") from error


def _safe_log(value):
    if value <= 0:
        raise _DomainError("Logarithm undefined for non-positive values.")
    return math.log(value)


def _safe_log10(value):
    if value <= 0:
        raise _DomainError("Log10 undefined for non-positive values.")
    return math.log10(value)


_ALLOWED_FUNCTIONS = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": _safe_tan,
    "sqrt": _safe_sqrt,
    "cbrt": _safe_cbrt,
    "abs": abs,
    "exp": _safe_exp,
    "log": _safe_log,
    "log10": _safe_log10,
}

_VALUE_NAMES = {_ALLOWED_VARIABLE, *_ALLOWED_CONSTANTS.keys()}
_FUNCTION_NAMES = set(_ALLOWED_FUNCTIONS.keys())


def _normalize_zero(value):
    """Convert -0.0 to 0.0."""
    return 0.0 if value == 0 else value


def _validate_positive_int(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer.")
    return value


def _validate_finite_float(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a real number.")
    try:
        numeric = float(value)
    except OverflowError as error:
        raise ValueError(f"{name} is too large.") from error
    if not math.isfinite(numeric):
        raise ValueError(f"{name} must be a finite number.")
    return _normalize_zero(numeric)


def _validate_range(x_min, x_max, num_points):
    valid_min = _validate_finite_float(x_min, "x_min")
    valid_max = _validate_finite_float(x_max, "x_max")

    if abs(valid_min) > MAX_X_MAGNITUDE or abs(valid_max) > MAX_X_MAGNITUDE:
        raise ValueError(
            f"Graph bounds must be between -{MAX_X_MAGNITUDE:g} and {MAX_X_MAGNITUDE:g}."
        )
    if valid_min >= valid_max:
        raise ValueError("x_min must be strictly less than x_max.")

    if isinstance(num_points, bool) or not isinstance(num_points, int):
        raise ValueError("num_points must be an integer.")
    if num_points < MIN_NUM_POINTS or num_points > MAX_NUM_POINTS:
        raise ValueError(
            f"num_points must be between {MIN_NUM_POINTS} and {MAX_NUM_POINTS}."
        )

    return valid_min, valid_max, num_points


def _strip_optional_prefix(expression):
    """Strip an optional leading `y =` or `f(x) =` prefix."""
    match = _PREFIX_PATTERN.match(expression)
    if match:
        rhs = match.group(1).strip()
        if not rhs:
            raise ValueError("Please provide an expression after '='.")
        return rhs
    return expression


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


def _insert_implicit_multiplication(expression):
    """Insert `*` for safe math shorthand using Python's tokenizer.

    Preserves function names (e.g., `sqrt(x)`, `log10(x)`) intact while
    supporting forms like `2x`, `3(x+1)`, `(x+1)(x-1)`, `(x+1)2`, `2sin(x)`,
    `2pi`, and `x(x+1)`.
    """
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(expression).readline))
    except (tokenize.TokenError, IndentationError) as error:
        raise ValueError(
            "Invalid mathematical expression syntax. Check brackets and operators."
        ) from error

    for tok in tokens:
        if tok.type == tokenize.COMMENT:
            raise ValueError("Comments ('#') are not allowed in graph expressions.")

    meaningful = [
        tok
        for tok in tokens
        if tok.type
        not in (
            tokenize.ENCODING,
            tokenize.ENDMARKER,
            tokenize.NEWLINE,
            tokenize.NL,
            tokenize.INDENT,
            tokenize.DEDENT,
        )
    ]

    output = []
    prev = None

    for curr in meaningful:
        if prev is not None:
            prev_is_value = (
                prev.type == tokenize.NUMBER
                or prev.string == ")"
                or (prev.type == tokenize.NAME and prev.string in _VALUE_NAMES)
            )
            curr_is_start = (
                curr.string == "("
                or (
                    curr.type == tokenize.NAME
                    and (curr.string in _VALUE_NAMES or curr.string in _FUNCTION_NAMES)
                )
                or (curr.type == tokenize.NUMBER and prev.string == ")")
            )
            if prev_is_value and curr_is_start:
                output.append("*")

        output.append(curr.string)
        prev = curr

    return " ".join(output)


def _normalize_expression(expression):
    """Normalize symbols, whitespace, optional prefix, and implicit multiplication."""
    collapsed = re.sub(r"\s+", " ", expression.translate(_UNICODE_REPLACEMENTS))
    rhs = _strip_optional_prefix(collapsed).replace("^", "**")
    return _insert_implicit_multiplication(rhs)


def _extract_constant_number(node):
    """Return float value for a numeric literal or unary +/- literal, else None."""
    sign = 1.0
    current = node
    while isinstance(current, ast.UnaryOp) and isinstance(current.op, _ALLOWED_UNARY_OPS):
        if isinstance(current.op, ast.USub):
            sign = -sign
        current = current.operand

    if (
        isinstance(current, ast.Constant)
        and not isinstance(current.value, bool)
        and isinstance(current.value, (int, float))
    ):
        try:
            value = sign * float(current.value)
        except OverflowError:
            return None
        if math.isfinite(value):
            return value
    return None


def _validate_ast(tree, max_nodes=MAX_AST_NODES, max_depth=MAX_NESTING_DEPTH):
    """Validate AST against strict graphing allowlist; return (nodes, max_depth)."""
    node_count = sum(1 for _ in ast.walk(tree))
    if node_count > max_nodes:
        raise ValueError(
            f"Expression is too complex ({node_count} nodes; maximum is {max_nodes})."
        )

    if not isinstance(tree, ast.Expression):
        raise ValueError("Unsupported expression structure.")

    max_depth_seen = 0
    has_tan = False
    has_division = False

    def walk_node(node, depth):
        nonlocal max_depth_seen, has_tan, has_division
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
                numeric = float(value)
            except OverflowError as error:
                raise ValueError(
                    "Numeric literal is too large to evaluate safely."
                ) from error
            if not math.isfinite(numeric):
                raise ValueError("NaN and Infinity literals are not allowed.")
            if abs(numeric) > MAX_LITERAL_VALUE:
                raise ValueError("Numeric literal exceeds the maximum allowed size.")
            return

        if isinstance(node, ast.Name):
            if node.id not in _VALUE_NAMES:
                allowed = ", ".join(sorted(_VALUE_NAMES))
                raise ValueError(
                    f"Unsupported identifier: '{node.id}'. Allowed names are: {allowed}."
                )
            return

        if isinstance(node, ast.UnaryOp):
            if not isinstance(node.op, _ALLOWED_UNARY_OPS):
                raise ValueError("Unsupported unary operator.")
            walk_node(node.operand, depth + 1)
            return

        if isinstance(node, ast.BinOp):
            if not isinstance(node.op, _ALLOWED_BINARY_OPS):
                raise ValueError("Unsupported binary operator.")
            if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)):
                has_division = True
            # Reject constant out-of-range exponents (including unary +/-) before sampling
            if isinstance(node.op, ast.Pow):
                const_exp = _extract_constant_number(node.right)
                if const_exp is not None and abs(const_exp) > MAX_EXPONENT:
                    raise ValueError(
                        f"Exponent is out of range. Please use an exponent between "
                        f"-{MAX_EXPONENT} and {MAX_EXPONENT}."
                    )
            walk_node(node.left, depth + 1)
            walk_node(node.right, depth + 1)
            return

        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in _FUNCTION_NAMES:
                allowed = ", ".join(sorted(_FUNCTION_NAMES))
                raise ValueError(
                    f"Unsupported function call. Allowed functions are: {allowed}."
                )
            if node.keywords:
                raise ValueError("Keyword arguments are not allowed in function calls.")
            if len(node.args) != 1:
                raise ValueError(
                    f"Function '{node.func.id}()' requires exactly 1 argument."
                )
            if node.func.id == "tan":
                has_tan = True
            walk_node(node.args[0], depth + 1)
            return

        raise ValueError(
            f"Unsupported expression element: '{type(node).__name__}'."
        )

    walk_node(tree.body, 1)
    return node_count, max_depth_seen, has_tan, has_division


def _check_finite_y(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _DomainError("Non-numeric result.")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise _DomainError("Non-finite result.")
    if abs(numeric) > MAX_RESULT_MAGNITUDE:
        raise _DomainError("Result exceeds maximum allowed magnitude.")
    return _normalize_zero(numeric)


def _eval_node(node, x_value, trackers):
    """Evaluate a validated AST node at `x_value`.

    Raises `_DomainError` for point-level undefined values and `ValueError`
    for expression-level safety violations such as excessive exponents.
    """
    if isinstance(node, ast.Constant):
        return _normalize_zero(float(node.value))

    if isinstance(node, ast.Name):
        if node.id == _ALLOWED_VARIABLE:
            return x_value
        return _ALLOWED_CONSTANTS[node.id]

    if isinstance(node, ast.UnaryOp):
        value = _eval_node(node.operand, x_value, trackers)
        if isinstance(node.op, ast.USub):
            return _check_finite_y(-value)
        return _check_finite_y(+value)

    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left, x_value, trackers)
        right = _eval_node(node.right, x_value, trackers)
        op = node.op

        if isinstance(op, ast.Add):
            return _check_finite_y(add(left, right))
        if isinstance(op, ast.Sub):
            return _check_finite_y(subtract(left, right))
        if isinstance(op, ast.Mult):
            return _check_finite_y(multiply(left, right))
        if isinstance(op, ast.Div):
            trackers["denominators"].append((id(node), right))
            if right == 0:
                raise _DomainError("Division by zero.")
            return _check_finite_y(divide(left, right))
        if isinstance(op, ast.FloorDiv):
            trackers["denominators"].append((id(node), right))
            if right == 0:
                raise _DomainError("Division by zero.")
            return _check_finite_y(left // right)
        if isinstance(op, ast.Mod):
            trackers["denominators"].append((id(node), right))
            if right == 0:
                raise _DomainError("Modulo by zero.")
            return _check_finite_y(left % right)
        if isinstance(op, ast.Pow):
            if abs(right) > MAX_EXPONENT:
                raise ValueError(
                    f"Exponent is out of range. Please use an exponent between "
                    f"-{MAX_EXPONENT} and {MAX_EXPONENT}."
                )
            try:
                return _check_finite_y(power(left, right))
            except ValueError as error:
                raise _DomainError(str(error)) from error

    if isinstance(node, ast.Call):
        arg = _eval_node(node.args[0], x_value, trackers)
        func_name = node.func.id
        if func_name == "tan":
            branch = math.floor((arg / math.pi) + 0.5)
            trackers["tan_branches"].append((id(node), branch))
        func = _ALLOWED_FUNCTIONS[func_name]
        return _check_finite_y(func(arg))

    raise ValueError("Unsupported AST node encountered during graphing.")


def _has_crossing_discontinuity(prev_trackers, curr_trackers):
    """Detect poles crossed between two adjacent valid sample points."""
    prev_denoms = dict(prev_trackers["denominators"])
    for node_id, denom in curr_trackers["denominators"]:
        if node_id in prev_denoms:
            prev_denom = prev_denoms[node_id]
            if (prev_denom < 0 < denom) or (prev_denom > 0 > denom):
                return True

    prev_branches = dict(prev_trackers["tan_branches"])
    for node_id, branch in curr_trackers["tan_branches"]:
        if node_id in prev_branches and prev_branches[node_id] != branch:
            return True

    return False


def generate_graph_data(
    expression,
    x_min=DEFAULT_X_MIN,
    x_max=DEFAULT_X_MAX,
    num_points=DEFAULT_NUM_POINTS,
    max_length=MAX_EXPRESSION_LENGTH,
    max_nodes=MAX_AST_NODES,
    max_depth=MAX_NESTING_DEPTH,
):
    """Safely sample a single-variable expression in `x` and return CalculationResult.

    Undefined, pole, domain, or overflow points are stored as `y: None` so
    `json.dumps(result.to_dict(), allow_nan=False)` always succeeds.
    """
    _validate_positive_int(max_length, "max_length")
    _validate_positive_int(max_nodes, "max_nodes")
    _validate_positive_int(max_depth, "max_depth")

    if not isinstance(expression, str):
        raise ValueError("Expression must be a string.")

    original = expression.strip()
    if not original:
        raise ValueError("Please enter a mathematical expression to graph.")

    if len(original) > max_length:
        raise ValueError(
            f"Expression is too long ({len(original)} characters; maximum is {max_length})."
        )

    valid_min, valid_max, valid_points = _validate_range(x_min, x_max, num_points)
    _check_parentheses_depth(original, max_depth=max_depth)
    normalized = _normalize_expression(original)

    try:
        tree = ast.parse(normalized, mode="eval")
    except (SyntaxError, ValueError, RecursionError) as error:
        raise ValueError(
            "Invalid mathematical expression syntax. Check brackets, functions, and operators."
        ) from error

    node_count, max_depth_seen, _, _ = _validate_ast(
        tree, max_nodes=max_nodes, max_depth=max_depth
    )

    points = []
    valid_point_count = 0
    y_min = None
    y_max = None
    has_gaps = False
    prev_trackers = None
    span = valid_max - valid_min

    for index in range(valid_points):
        if index == 0:
            x_val = valid_min
        elif index == valid_points - 1:
            x_val = valid_max
        else:
            x_val = _normalize_zero(valid_min + (span * index) / (valid_points - 1))

        trackers = {"denominators": [], "tan_branches": []}
        try:
            y_val = _eval_node(tree.body, x_val, trackers)
        except _DomainError:
            points.append({"x": x_val, "y": None})
            has_gaps = True
            prev_trackers = None
            continue

        if prev_trackers is not None and _has_crossing_discontinuity(
            prev_trackers, trackers
        ):
            has_gaps = True

        points.append({"x": x_val, "y": y_val})
        valid_point_count += 1
        if y_min is None or y_val < y_min:
            y_min = y_val
        if y_max is None or y_val > y_max:
            y_max = y_val
        prev_trackers = trackers

    if valid_point_count == 0:
        raise ValueError(
            f"All sampled points for '{original}' are undefined over "
            f"[{format_number(valid_min)}, {format_number(valid_max)}]."
        )

    undefined_count = valid_points - valid_point_count
    range_text = f"[{format_number(valid_min)}, {format_number(valid_max)}]"
    y_range_text = f"[{y_min:.6g}, {y_max:.6g}]" if (abs(y_min) >= 1e15 or abs(y_max) >= 1e15) else f"[{format_number(y_min)}, {format_number(y_max)}]"

    steps = [
        f"**Step 1:** Parse expression `{original}` as `{normalized}` in variable `x`.",
        f"**Step 2:** Sample `{valid_points}` points across `x ∈ {range_text}`.",
        f"**Step 3:** Evaluated `{valid_point_count}` valid point(s)"
        + (f" and `{undefined_count}` undefined point(s)." if undefined_count else "."),
        f"**Step 4:** Observed y-axis bounds: `{y_range_text}`"
        + (" (discontinuities/gaps detected)." if has_gaps else "."),
    ]

    graph_spec = {
        "variable": _ALLOWED_VARIABLE,
        "expression": original,
        "normalized_expression": normalized,
        "x_min": valid_min,
        "x_max": valid_max,
        "sample_count": valid_points,
        "valid_point_count": valid_point_count,
        "undefined_point_count": undefined_count,
        "has_gaps": has_gaps,
        "y_min": y_min,
        "y_max": y_max,
        "points": points,
    }

    details = {
        "operation": "graph",
        "result_meaning": "graph_data",
        "variable": _ALLOWED_VARIABLE,
        "normalized_expression": normalized,
        "sample_count": valid_points,
        "valid_point_count": valid_point_count,
        "undefined_point_count": undefined_count,
        "has_gaps": has_gaps,
        "node_count": node_count,
        "max_depth": max_depth_seen,
        "precision": "float",
    }

    return CalculationResult(
        kind="graph",
        expression=original,
        result=None,
        formatted_result=f"Graph data ready for `{original}` over {range_text} ({valid_point_count}/{valid_points} valid points).",
        steps=steps,
        details=details,
        graph_spec=graph_spec,
        source="local",
    )
