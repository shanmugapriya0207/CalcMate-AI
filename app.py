"""CalcMate AI - First working Streamlit chatbot prototype.

This file handles the chat interface and conversation flow.
All math calculations live in calculator/operations.py.
"""

import math
import re
import streamlit as st

from calculator.gemini_service import parse_with_gemini
from calculator.graphing import (
    DEFAULT_X_MAX,
    DEFAULT_X_MIN,
    generate_graph_data,
)
from calculator.nlp_parser import (
    extract_numbers,
    looks_like_math_request,
    parse_math_request,
)
from calculator.operations import OPERATIONS, build_steps, calculate, format_number


# Short words, numbers, or symbols that map to each supported operation.
OPERATION_ALIASES = {
    "1": "addition",
    "+": "addition",
    "add": "addition",
    "addition": "addition",
    "plus": "addition",
    "sum": "addition",
    "2": "subtraction",
    "-": "subtraction",
    "sub": "subtraction",
    "subtract": "subtraction",
    "subtraction": "subtraction",
    "minus": "subtraction",
    "difference": "subtraction",
    "3": "multiplication",
    "*": "multiplication",
    "x": "multiplication",
    "×": "multiplication",
    "mul": "multiplication",
    "multiply": "multiplication",
    "multiplication": "multiplication",
    "times": "multiplication",
    "product": "multiplication",
    "4": "division",
    "/": "division",
    "÷": "division",
    "div": "division",
    "divide": "division",
    "division": "division",
}

DIRECT_ANSWER_CHOICES = {
    "1",
    "direct",
    "direct answer",
    "answer",
    "just the answer",
    "short",
    "quick",
}

STEP_BY_STEP_CHOICES = {
    "2",
    "step",
    "steps",
    "step by step",
    "step-by-step",
    "step-by-step explanation",
    "explain",
    "explanation",
    "detailed",
}

RESET_COMMANDS = {"reset", "restart", "start over", "cancel"}

GRAPH_COMMAND_PATTERN = re.compile(
    r"^(?:plot|graph|draw)\s+(.+)$", re.IGNORECASE | re.DOTALL
)
GRAPH_EQUATION_PATTERN = re.compile(
    r"^(?:y|f\s*\(\s*x\s*\))\s*=\s*(.+)$", re.IGNORECASE | re.DOTALL
)
GRAPH_RANGE_PATTERN = re.compile(
    r"^(?P<expr>.*?)\s+from\s+(?P<x_min>\S+)\s+to\s+(?P<x_max>\S+)\s*$",
    re.IGNORECASE | re.DOTALL,
)
HAS_FROM_KEYWORD_PATTERN = re.compile(r"\bfrom\b", re.IGNORECASE)

YES_STEP_CHOICES = {
    "y",
    "yes",
    "yeah",
    "yup",
    "sure",
    "please",
    "ok",
    "okay",
    "show",
    "show steps",
    "step",
    "steps",
    "step by step",
    "step-by-step",
    "step-by-step explanation",
    "explain",
    "explanation",
    "detailed",
}

NO_STEP_CHOICES = {
    "n",
    "no",
    "nope",
    "skip",
    "no thanks",
    "thanks",
    "thank you",
    "done",
}


def get_operation_menu():
    """Return the formatted list of supported operations."""
    return (
        "1. **Addition** (`+`)\n"
        "2. **Subtraction** (`-`)\n"
        "3. **Multiplication** (`×`)\n"
        "4. **Division** (`÷`)"
    )


def get_welcome_message():
    """Return the friendly opening message shown when a new chat starts."""
    return (
        "Hi there! Welcome to **CalcMate AI** — your friendly math chat assistant.\n\n"
        "You can type a question in plain English, such as:\n"
        "- `Calculate 25 plus 35`\n"
        "- `Subtract 25 from 90`\n"
        "- `Share 48 apples equally among 6 friends`\n"
        "- `What is twenty-five plus thirty-five?`\n"
        "- `plot x^2 - 4` or `plot sin(x) from -5 to 5`\n\n"
        "Or choose an operation for a guided step-by-step chat:\n\n"
        f"{get_operation_menu()}\n\n"
        "You can reply with the name (like `Addition`), the number (`1`), or the symbol (`+`)."
    )


def reset_calculation_state():
    """Clear the current problem inputs while keeping chat history intact."""
    st.session_state.stage = "choose_operation"
    st.session_state.operation = None
    st.session_state.first_number = None
    st.session_state.second_number = None


def initialize_session():
    """Set up default values in Streamlit's session state on first load."""
    if "messages" not in st.session_state:
        st.session_state.messages = [
            {"role": "assistant", "content": get_welcome_message()}
        ]
    if "stage" not in st.session_state:
        reset_calculation_state()


def clear_chat():
    """Wipe the conversation and restart from the welcome message."""
    st.session_state.messages = [
        {"role": "assistant", "content": get_welcome_message()}
    ]
    reset_calculation_state()


def render_graph(graph_spec):
    """Render a JSON-safe graph_spec inside Streamlit using Altair and pandas."""
    import altair as alt
    import pandas as pd

    points = graph_spec.get("points", [])
    variable = graph_spec.get("variable", "x")
    x_min = graph_spec.get("x_min", DEFAULT_X_MIN)
    x_max = graph_spec.get("x_max", DEFAULT_X_MAX)
    y_min = graph_spec.get("y_min")
    y_max = graph_spec.get("y_max")
    sample_count = graph_spec.get("sample_count", len(points))
    valid_count = graph_spec.get("valid_point_count", 0)
    has_gaps = bool(graph_spec.get("has_gaps"))

    data_frame = pd.DataFrame(points)

    curve = (
        alt.Chart(data_frame)
        .mark_line(strokeWidth=2.5)
        .encode(
            x=alt.X("x:Q", title=variable),
            y=alt.Y("y:Q", title="y"),
            tooltip=[
                alt.Tooltip("x:Q", title=variable, format=".4g"),
                alt.Tooltip("y:Q", title="y", format=".4g"),
            ],
        )
    )

    layers = []
    if y_min is not None and y_max is not None and y_min <= 0 <= y_max:
        layers.append(
            alt.Chart(pd.DataFrame({"y": [0.0]}))
            .mark_rule(color="#888888", strokeDash=[4, 4], opacity=0.6)
            .encode(y="y:Q")
        )
    if x_min <= 0 <= x_max:
        layers.append(
            alt.Chart(pd.DataFrame({"x": [0.0]}))
            .mark_rule(color="#888888", strokeDash=[4, 4], opacity=0.6)
            .encode(x="x:Q")
        )
    layers.append(curve)

    chart = alt.layer(*layers).properties(height=320)
    st.altair_chart(chart, width="stretch")

    st.caption(
        f"Sampled {sample_count} points ({valid_count} valid) over "
        f"{variable} ∈ [{x_min:g}, {x_max:g}]."
    )
    if has_gaps:
        st.caption(
            "Note: Possible discontinuities or asymptotes were detected. "
            "Undefined sample points break the line, but poles falling strictly "
            "between sampled points may still appear connected visually."
        )


def add_message(role, content, graph_spec=None):
    """Save a message to chat history and display it immediately."""
    message = {"role": role, "content": content}
    if graph_spec is not None:
        message["graph_spec"] = graph_spec
    st.session_state.messages.append(message)
    with st.chat_message(role):
        st.markdown(content)
        if graph_spec is not None:
            render_graph(graph_spec)


def display_chat_history():
    """Render all previous messages (and saved graphs) from the current session."""
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("graph_spec") is not None:
                render_graph(message["graph_spec"])


def parse_operation(user_text):
    """Convert user text into a valid operation key, or return None."""
    cleaned = user_text.strip().lower()
    return OPERATION_ALIASES.get(cleaned)


def parse_number(user_text):
    """Convert user text into a finite float, or return None if invalid."""
    cleaned = user_text.strip().replace(",", "")
    try:
        number = float(cleaned)
    except ValueError:
        return None

    # Reject special values like 'nan' or 'inf'
    if not math.isfinite(number):
        return None

    return number


def parse_answer_mode(user_text):
    """Return 'direct', 'steps', or None depending on the user's choice."""
    cleaned = user_text.strip().lower()
    if cleaned in DIRECT_ANSWER_CHOICES:
        return "direct"
    if cleaned in STEP_BY_STEP_CHOICES:
        return "steps"
    return None


def parse_graph_request(user_text):
    """Detect explicit graph requests and optional `from <min> to <max>` bounds.

    Returns:
        - None when the message is not a graph request.
        - {"error": str} when graph intent is clear but range syntax is invalid.
        - {"expression": str, "x_min": float, "x_max": float} when valid.
    """
    cleaned = user_text.strip()
    if not cleaned:
        return None

    cmd_match = GRAPH_COMMAND_PATTERN.match(cleaned)
    if cmd_match:
        body = cmd_match.group(1).strip()
    elif GRAPH_EQUATION_PATTERN.match(cleaned):
        body = cleaned
    else:
        return None

    range_match = GRAPH_RANGE_PATTERN.match(body)
    if range_match:
        expr = range_match.group("expr").strip()
        if not expr:
            return {
                "error": (
                    "Please provide an expression to graph before `from`, "
                    "for example: `plot sin(x) from -5 to 5`."
                )
            }
        x_min = parse_number(range_match.group("x_min"))
        x_max = parse_number(range_match.group("x_max"))
        if x_min is None or x_max is None:
            return {
                "error": (
                    "Invalid graph range bounds. Please provide finite numbers "
                    "like `plot sin(x) from -5 to 5`."
                )
            }
        if x_min >= x_max:
            return {
                "error": (
                    "Invalid graph range: the starting value (`x_min`) must be "
                    "strictly less than the ending value (`x_max`)."
                )
            }
        return {"expression": expr, "x_min": x_min, "x_max": x_max}

    if HAS_FROM_KEYWORD_PATTERN.search(body):
        return {
            "error": (
                "Invalid graph range format. Please use `from <min> to <max>`, "
                "for example: `plot sin(x) from -5 to 5`."
            )
        }

    return {"expression": body, "x_min": DEFAULT_X_MIN, "x_max": DEFAULT_X_MAX}


def handle_graph_request(graph_request):
    """Run the safe graphing engine independently and return a structured reply."""
    # Always interrupt any active guided flow while preserving chat history
    reset_calculation_state()

    if "error" in graph_request:
        return {"content": graph_request["error"], "graph_spec": None}

    expression = graph_request["expression"]
    x_min = graph_request["x_min"]
    x_max = graph_request["x_max"]

    try:
        result = generate_graph_data(expression, x_min=x_min, x_max=x_max)
    except ValueError as error:
        return {
            "content": (
                f"I couldn't graph `{expression}`:\n\n"
                f"{error}\n\n"
                "Try an example like `plot x^2 - 4` or `plot sin(x) from -5 to 5`."
            ),
            "graph_spec": None,
        }

    return {
        "content": (
            f"### Graph of `{result.expression}`\n\n"
            f"Showing **{result.expression}** over "
            f"`x ∈ [{x_min:g}, {x_max:g}]` *(calculated safely in Python)*."
        ),
        "graph_spec": result.graph_spec,
    }


def handle_operation_step(user_text):
    """Ask for and validate the math operation."""
    operation = parse_operation(user_text)
    if operation is None:
        return (
            "I didn't recognize that operation or calculation. You can type a full question like:\n"
            "- `Calculate 25 plus 35`\n"
            "- `Subtract 25 from 90`\n"
            "- `Multiply 12 by 8`\n"
            "- `Divide 100 by 4`\n\n"
            "Or choose one of these four operations:\n\n"
            f"{get_operation_menu()}\n\n"
            "Try typing `Addition`, `1`, or `+`."
        )

    st.session_state.operation = operation
    st.session_state.stage = "get_first_number"
    label = OPERATIONS[operation]["label"]

    return (
        f"Great choice! Let's do **{label}**.\n\n"
        "Please enter your **first number**."
    )


def handle_first_number_step(user_text):
    """Collect and validate the first number."""
    number = parse_number(user_text)
    if number is None:
        return (
            f"`{user_text}` doesn't look like a valid number. "
            "Please enter a number like `12`, `-5`, or `3.5`."
        )

    st.session_state.first_number = number
    st.session_state.stage = "get_second_number"
    formatted = format_number(number)

    return f"Got it — first number is **{formatted}**.\n\nNow, please enter your **second number**."


def handle_second_number_step(user_text):
    """Collect and validate the second number, blocking division by zero."""
    number = parse_number(user_text)
    if number is None:
        return (
            f"`{user_text}` doesn't look like a valid number. "
            "Please enter a number like `4`, `-2`, or `0.5`."
        )

    if st.session_state.operation == "division" and number == 0:
        return (
            "Oops! **Division by zero is not allowed.** You can't split a number into 0 equal parts.\n\n"
            "Please enter a different **second number** (anything except `0`)."
        )

    st.session_state.second_number = number
    st.session_state.stage = "choose_answer_mode"

    operation_info = OPERATIONS[st.session_state.operation]
    num1 = format_number(st.session_state.first_number)
    num2 = format_number(number)

    return (
        f"Awesome! Your problem is: **`{num1} {operation_info['symbol']} {num2}`**\n\n"
        "How would you like the answer?\n\n"
        "1. **Direct answer**\n"
        "2. **Step-by-step explanation**"
    )


def format_step_solution(operation, first_number, second_number, result):
    """Format the step-by-step explanation using operations.build_steps."""
    steps = build_steps(operation, first_number, second_number, result)
    steps_text = "\n\n".join(steps)
    return f"### Step-by-Step Solution\n\n{steps_text}"


def handle_natural_language_request(parsed):
    """Calculate a parsed natural-language request and offer step-by-step help."""
    operation = parsed["operation"]
    first_number = parsed["first_number"]
    second_number = parsed["second_number"]
    symbol = OPERATIONS[operation]["symbol"]
    source_note = (
        " *(understood via Gemini AI; calculated with Python)*"
        if parsed.get("source") == "gemini"
        else ""
    )

    num1 = format_number(first_number)
    num2 = format_number(second_number)

    try:
        result = calculate(operation, first_number, second_number)
    except ValueError as error:
        reset_calculation_state()
        return (
            f"I understood that as **`{num1} {symbol} {num2}`**{source_note}, "
            "but I couldn't solve it:\n\n"
            f"{error}\n\n"
            "Try asking another calculation (like `Divide 100 by 4`) or choose an operation:\n\n"
            f"{get_operation_menu()}"
        )

    answer = format_number(result)

    # Remember this calculation in case the user asks for step-by-step details next
    st.session_state.operation = operation
    st.session_state.first_number = first_number
    st.session_state.second_number = second_number
    st.session_state.stage = "offer_steps"

    return (
        f"I understood that as **`{num1} {symbol} {num2}`**{source_note}.\n\n"
        f"### Answer\n\n"
        f"`{num1} {symbol} {num2}` = **{answer}**\n\n"
        "Would you like a **step-by-step explanation**?\n"
        "- Reply **`yes`** (or **`steps`**) to see the steps.\n"
        "- Reply **`no`** if you're all set.\n"
        "- Or type a new calculation (like `Multiply 12 by 8`) or choose an operation (`1`–`4`)."
    )


def should_try_gemini(user_text, stage):
    """Return True only when the message looks like a free-form request.

    Prevents unnecessary API calls for guided menu replies, numbers, yes/no
    confirmations, and single-word typos.
    """
    cleaned = user_text.strip()
    lowered = cleaned.lower()
    word_count = len(cleaned.split())

    if not cleaned:
        return False

    if stage == "choose_operation" and parse_operation(cleaned) is not None:
        return False
    if stage in ("get_first_number", "get_second_number"):
        if parse_number(cleaned) is not None:
            return False
        # Require a phrase-like message before interrupting guided number entry
        return word_count >= 3
    if stage == "choose_answer_mode":
        if parse_answer_mode(cleaned) is not None:
            return False
        return word_count >= 3
    if stage == "offer_steps":
        if (
            lowered in YES_STEP_CHOICES
            or lowered in NO_STEP_CHOICES
            or parse_operation(cleaned) is not None
        ):
            return False

    return word_count >= 2 or looks_like_math_request(cleaned)


def is_multi_number_math_request(user_text):
    """Return True if the message mixes 3+ numbers with math words or symbols."""
    return len(extract_numbers(user_text)) > 2 and looks_like_math_request(user_text)


def get_multi_number_hint():
    """Return the shared message for unsupported multi-number requests."""
    return (
        "Right now I can solve one calculation with **two numbers** at a time "
        "(for example, `Calculate 25 plus 35` or `Divide 100 by 4`).\n\n"
        "Please split your problem into smaller steps and try again!"
    )


def format_unsupported_reply(message, stage):
    """Build a friendly response when Gemini marks a request as unsupported."""
    if stage == "choose_operation":
        return (
            f"{message}\n\n"
            "Right now I can solve one calculation with **two numbers** using "
            "Addition, Subtraction, Multiplication, or Division.\n\n"
            "Try a request like `Calculate 25 plus 35` or choose an operation:\n\n"
            f"{get_operation_menu()}"
        )
    return (
        f"{message}\n\n"
        "Right now I can solve one calculation with **two numbers** (`+`, `-`, `×`, `÷`). "
        "You can keep answering the current prompt or type `reset` to start over."
    )


def handle_offer_steps(user_text):
    """Show the step-by-step explanation for the previous request or move on."""
    cleaned = user_text.strip().lower()

    if cleaned in YES_STEP_CHOICES:
        operation = st.session_state.operation
        first_number = st.session_state.first_number
        second_number = st.session_state.second_number

        try:
            result = calculate(operation, first_number, second_number)
        except ValueError as error:
            reset_calculation_state()
            return (
                f"Something went wrong: {error}\n\n"
                "Let's try another calculation!\n\n"
                f"{get_operation_menu()}"
            )

        explanation = format_step_solution(
            operation, first_number, second_number, result
        )
        reset_calculation_state()
        return (
            f"{explanation}\n\n"
            "---\n\n"
            "Ready for another problem? Ask a question (like `Subtract 25 from 90`) "
            "or choose an operation:\n\n"
            f"{get_operation_menu()}"
        )

    if cleaned in NO_STEP_CHOICES:
        reset_calculation_state()
        return (
            "No problem! Let me know whenever you want to solve another calculation.\n\n"
            "You can type a question directly or choose an operation:\n\n"
            f"{get_operation_menu()}"
        )

    # Allow picking a new guided operation directly after an answer
    if parse_operation(user_text) is not None:
        reset_calculation_state()
        return handle_operation_step(user_text)

    return (
        "Would you like to see the **step-by-step explanation** for that answer?\n"
        "- Reply **`yes`** (or **`steps`**) to view it.\n"
        "- Reply **`no`** to start fresh.\n"
        "- Or type a new calculation like `Divide 100 by 4`."
    )


def handle_answer_mode_step(user_text):
    """Check the user's display preference, calculate the answer, and reset."""
    mode = parse_answer_mode(user_text)
    if mode is None:
        return (
            "Please choose how you'd like to see the solution:\n\n"
            "1. **Direct answer**\n"
            "2. **Step-by-step explanation**\n\n"
            "You can reply with `1` / `direct` or `2` / `step-by-step`."
        )

    operation = st.session_state.operation
    first_number = st.session_state.first_number
    second_number = st.session_state.second_number
    symbol = OPERATIONS[operation]["symbol"]

    try:
        result = calculate(operation, first_number, second_number)
    except ValueError as error:
        reset_calculation_state()
        return f"Something went wrong: {error}\n\nLet's try another calculation!\n\n{get_operation_menu()}"

    num1 = format_number(first_number)
    num2 = format_number(second_number)
    answer = format_number(result)

    if mode == "direct":
        response = f"### Answer\n\n`{num1} {symbol} {num2}` = **{answer}**"
    else:
        response = format_step_solution(operation, first_number, second_number, result)

    # Prepare for the next problem without erasing chat history
    reset_calculation_state()

    return (
        f"{response}\n\n"
        "---\n\n"
        "Want to solve another problem? Type a question directly or choose an operation:\n\n"
        f"{get_operation_menu()}"
    )


def _text_response(content):
    """Wrap a plain text reply in the structured response shape."""
    return {"content": content, "graph_spec": None}


def generate_response(user_text):
    """Route the user's message and return `{'content': str, 'graph_spec': dict | None}`."""
    if user_text.strip().lower() in RESET_COMMANDS:
        reset_calculation_state()
        return _text_response(
            "No problem — let's start a fresh calculation!\n\n"
            "Type a question directly or choose an operation:\n\n"
            f"{get_operation_menu()}"
        )

    # 1. Explicit graph requests (run locally, never call Gemini)
    graph_request = parse_graph_request(user_text)
    if graph_request is not None:
        return handle_graph_request(graph_request)

    # 2. Try fast local Stage 2 regex parsing first (no API call needed)
    parsed_request = parse_math_request(user_text)
    if parsed_request is not None:
        return _text_response(handle_natural_language_request(parsed_request))

    stage = st.session_state.stage

    # 3. Try Stage 3 Gemini AI for flexible natural-language questions
    if should_try_gemini(user_text, stage):
        gemini_result = parse_with_gemini(user_text)
        status = gemini_result.get("status")

        if status == "ok":
            return _text_response(handle_natural_language_request(gemini_result))

        if status == "unsupported":
            return _text_response(
                format_unsupported_reply(gemini_result["message"], stage)
            )

        if status == "not_math" and stage == "choose_operation":
            return _text_response(
                f"{gemini_result['message']}\n\n"
                "Try asking a math question like `Share 48 apples equally among 6 friends`, "
                "or choose an operation:\n\n"
                f"{get_operation_menu()}"
            )

        if status == "error":
            # Preserve the clear local multi-number hint if Gemini is unavailable
            if is_multi_number_math_request(user_text):
                return _text_response(get_multi_number_hint())
            if stage == "choose_operation":
                return _text_response(
                    f"{gemini_result['message']}\n\n"
                    "You can still type a direct question or choose an operation:\n\n"
                    f"{get_operation_menu()}"
                )

    # Give a clear hint when the user enters 3+ numbers in one message
    if is_multi_number_math_request(user_text):
        return _text_response(get_multi_number_hint())

    if stage == "choose_operation":
        return _text_response(handle_operation_step(user_text))
    if stage == "get_first_number":
        return _text_response(handle_first_number_step(user_text))
    if stage == "get_second_number":
        return _text_response(handle_second_number_step(user_text))
    if stage == "choose_answer_mode":
        return _text_response(handle_answer_mode_step(user_text))
    if stage == "offer_steps":
        return _text_response(handle_offer_steps(user_text))

    # Safe fallback in case state ever becomes unexpected
    reset_calculation_state()
    return _text_response(
        f"Let's start over! Which operation would you like?\n\n{get_operation_menu()}"
    )


def generate_reply(user_text):
    """Return the assistant's text reply (backward-compatible string API)."""
    return generate_response(user_text)["content"]


def render_sidebar():
    """Draw a clean sidebar with instructions and a reset button."""
    with st.sidebar:
        st.header("About CalcMate AI")
        st.write(
            "A beginner-friendly conversational calculator built with "
            "**Python** and **Streamlit**."
        )
        st.subheader("Supported Operations")
        st.markdown(get_operation_menu())
        st.subheader("Try Natural Language")
        st.markdown(
            "- `Calculate 25 plus 35`\n"
            "- `Subtract 25 from 90`\n"
            "- `Share 48 apples among 6 friends`\n"
            "- `What is twenty plus fifteen?`"
        )
        st.subheader("Try Graphs")
        st.markdown(
            "- `plot x^2 - 4`\n"
            "- `graph y = 2x + 3`\n"
            "- `draw sin(x)`\n"
            "- `plot sin(x) from -5 to 5`"
        )
        st.subheader("Helpful Tips")
        st.markdown(
            "- Simple math phrases run locally; flexible word questions use **Gemini AI** to understand intent.\n"
            "- All calculations are performed accurately in **Python**.\n"
            "- Type `reset` anytime to restart the current problem.\n"
            "- Division by `0` is safely blocked."
        )
        st.divider()
        if st.button("Clear Chat", use_container_width=True):
            clear_chat()
            st.rerun()


def main():
    """Configure the Streamlit page and run the chat loop."""
    st.set_page_config(
        page_title="CalcMate AI",
        page_icon="🧮",
        layout="centered",
    )

    initialize_session()
    render_sidebar()

    st.title("CalcMate AI")
    st.caption("Solve math problems step by step through conversation.")

    display_chat_history()

    user_input = st.chat_input("Type your reply here...")
    if user_input:
        add_message("user", user_input)
        response = generate_response(user_input)
        add_message(
            "assistant",
            response["content"],
            graph_spec=response["graph_spec"],
        )


if __name__ == "__main__":
    main()
