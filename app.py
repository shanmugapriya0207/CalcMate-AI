"""CalcMate AI - First working Streamlit chatbot prototype.

This file handles the chat interface and conversation flow.
All math calculations live in calculator/operations.py.
"""

import math
import streamlit as st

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
        "Which operation would you like to solve today?\n\n"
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


def add_message(role, content):
    """Save a message to chat history and display it immediately."""
    st.session_state.messages.append({"role": role, "content": content})
    with st.chat_message(role):
        st.markdown(content)


def display_chat_history():
    """Render all previous messages from the current session."""
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])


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


def handle_operation_step(user_text):
    """Ask for and validate the math operation."""
    operation = parse_operation(user_text)
    if operation is None:
        return (
            "I didn't recognize that operation. Please choose one of these four:\n\n"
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
        steps = build_steps(operation, first_number, second_number, result)
        steps_text = "\n\n".join(steps)
        response = f"### Step-by-Step Solution\n\n{steps_text}"

    # Prepare for the next problem without erasing chat history
    reset_calculation_state()

    return (
        f"{response}\n\n"
        "---\n\n"
        "Want to solve another problem? Choose an operation:\n\n"
        f"{get_operation_menu()}"
    )


def generate_reply(user_text):
    """Route the user's message to the correct step of the conversation."""
    if user_text.strip().lower() in RESET_COMMANDS:
        reset_calculation_state()
        return (
            "No problem — let's start a fresh calculation!\n\n"
            "Which operation would you like to do?\n\n"
            f"{get_operation_menu()}"
        )

    stage = st.session_state.stage

    if stage == "choose_operation":
        return handle_operation_step(user_text)
    if stage == "get_first_number":
        return handle_first_number_step(user_text)
    if stage == "get_second_number":
        return handle_second_number_step(user_text)
    if stage == "choose_answer_mode":
        return handle_answer_mode_step(user_text)

    # Safe fallback in case state ever becomes unexpected
    reset_calculation_state()
    return f"Let's start over! Which operation would you like?\n\n{get_operation_menu()}"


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
        st.subheader("Helpful Tips")
        st.markdown(
            "- Type `reset` anytime to restart the current problem.\n"
            "- Decimals (like `3.5`) and negative numbers (like `-8`) are supported.\n"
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
        reply = generate_reply(user_input)
        add_message("assistant", reply)


if __name__ == "__main__":
    main()
