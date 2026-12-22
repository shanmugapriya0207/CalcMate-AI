# CalcMate AI

CalcMate AI is a beginner-friendly conversational calculator built with **Python**, **Streamlit**, and the official **Google GenAI SDK**.

Stage 3 adds **hybrid Gemini AI intent understanding** (`gemini-3.5-flash-lite`) on top of Stage 1 (guided chat) and Stage 2 (local rule-based parser). Gemini is used **only** to interpret flexible natural-language questions — **Python always performs the actual calculation**.

## Features

- **Stage 1 — Guided Calculator:** Choose Addition, Subtraction, Multiplication, or Division (`1`–`4`, name, or symbol), enter numbers step by step, and pick direct or step-by-step output.
- **Stage 2 — Local Natural-Language Parser:** Instantly solves straightforward phrases and expressions offline (`Calculate 25 plus 35`, `Subtract 25 from 90`, `12 x 8`, `100 / 4`).
- **Stage 3 — Gemini AI Intent Understanding:** Understands flexible phrasing, word numbers, and simple word problems (e.g., `Share 48 apples equally among 6 friends`, `What is twenty-five plus thirty-five?`).
- **Accurate Math & Safety:** Python (`calculator/operations.py`) executes every calculation, formats results cleanly, blocks division by zero, and validates every Gemini JSON response strictly.
- **Graceful Fallback:** Timeouts, quota errors, unavailable models, invalid responses, or a missing API key never crash the app — Stage 1 and Stage 2 keep working.
- **Session Chat History:** Preserves conversation history, supports typing `reset` anytime, and provides a **Clear Chat** sidebar button.

## Stage 3 Architecture

```text
User message
   │
   ├─► 1. Reset command? ("reset", "cancel", ...)    ──► Reset current problem (local)
   ├─► 2. Stage 2 regex parser (nlp_parser.py)       ──► operations.calculate() (local, instant)
   ├─► 3. Simple guided reply? ("1", "12", "yes")    ──► Stage 1 handler (local)
   └─► 4. Flexible sentence? (gemini_service.py)     ──► Gemini extracts intent ONLY (JSON)
                                                           │
                                                           ▼
                                                     Strict Python validation
                                                     (operation + 2 finite numbers)
                                                           │
                                                           ▼
                                                     calculator/operations.py
                                                     computes the exact answer
```

## Project Structure

```text
CalcMate-AI/
├── app.py                     # Streamlit chat UI and conversation flow
├── calculator/
│   ├── gemini_service.py      # Stage 3 Gemini intent parser (google-genai SDK)
│   ├── nlp_parser.py          # Stage 2 rule-based natural-language parser
│   └── operations.py          # Stage 1 pure Python math and step-by-step logic
├── test_api_connection.py     # Quick Gemini API connectivity check
├── test_gemini.py             # Gemini SDK test (uses gemini-3.5-flash-lite)
├── requirements.txt           # Python dependencies
├── .env                       # Local secret key (ignored by Git — never commit!)
├── .gitignore                 # Protects .env and virtual environments
└── README.md                  # Project guide and setup instructions
```

## Setup & Run

1. Open a terminal inside the `CalcMate-AI` folder.
2. *(Optional, recommended)* Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
4. Configure your Gemini API key in a `.env` file in the project root (do **not** commit `.env` to Git):
   ```text
   GEMINI_API_KEY=your_api_key_here
   ```
   *(The app still runs Stage 1 and Stage 2 locally even if `.env` is missing.)*
5. *(Optional)* Test Gemini connectivity:
   ```powershell
   python test_api_connection.py
   ```
6. Start the app:
   ```powershell
   streamlit run app.py
   ```

Streamlit will open the app in your browser (usually at `http://localhost:8501`).

## Quick Manual Test Checklist

### Flexible AI Understanding (Stage 3)
- `Share 48 apples equally among 6 friends` -> understood via Gemini AI as `48 ÷ 6 = 8`, then reply `yes` -> expect 4-step explanation.
- `What is twenty-five plus thirty-five?` -> understood via Gemini AI as `25 + 35 = 60`.
- `Take 18 out of 75` -> understood via Gemini AI as `75 - 18 = 57`.
- `If I split 10 candies among 0 friends` -> understood as `10 ÷ 0`, safely blocked by Python's division-by-zero check.
- `What is the square root of 144?` -> friendly unsupported message (only `+`, `-`, `×`, `÷` with two numbers).
- `Hello, how are you?` -> friendly non-math message + operation menu.

### Natural Language (Stage 2)
- `Calculate 25 plus 35` -> expect `25 + 35 = 60`, then reply `yes` -> expect 4-step explanation.
- `Multiply 12 by 8` -> expect `12 × 8 = 96`, then reply `no` -> expect return to ready state.
- `Divide 100 by 4` -> expect `100 ÷ 4 = 25`.
- `Subtract 25 from 90` -> expect `90 - 25 = 65` (operand order reversed correctly).
- `Divide 100 by 0` -> expect a friendly division-by-zero error message.
- `2 + 3 * 4` -> expect a polite note explaining only two-number calculations are supported.
- `90-25`, `12 x 8`, `-5.5 + 10.5` -> expect accurate results with clean formatting.

### Guided Flow (Stage 1)
- **Addition (step-by-step):** Choose `Addition`, enter `12`, enter `8`, choose `step-by-step` -> expect `20` with 4 steps.
- **Division (direct):** Choose `4`, enter `15`, enter `4`, choose `1` -> expect `3.75`.
- **Division by zero:** Choose `division`, enter `10`, enter `0` -> expect a friendly error asking for a non-zero number.
- **Invalid operation:** Enter `square root` -> expect a prompt listing the 4 supported operations.
- **Invalid number:** Choose `add`, enter `abc` -> expect a validation message asking for a valid number.
- **Decimals & negatives:** Choose `multiply`, enter `-2.5`, enter `4`, choose `direct` -> expect `-10`.
- **Restart:** Type `reset` mid-conversation -> expect the flow to return to choosing an operation.
- **Clear Chat:** Click **Clear Chat** in the sidebar -> expect chat history to reset to the welcome message.

## Security Notes

- `GEMINI_API_KEY` is loaded from `.env` via `python-dotenv` and is never displayed in the UI, printed to logs, or hardcoded in source files.
- `.gitignore` excludes `.env`, `.venv/`, and `.streamlit/secrets.toml`.
- All numerical answers are computed by Python (`calculator/operations.py`), never by Gemini.

## Next Milestones (Future)

- Support multi-step expressions and additional operations (percentages, powers, square roots)
- Add automated Streamlit UI tests and conversation history export
