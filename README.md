# CalcMate AI

CalcMate AI is a beginner-friendly conversational calculator built with **Python** and **Streamlit**. Stage 2 adds rule-based **Natural Language Understanding** (no external AI API yet).

## Features

- Friendly welcome message with both guided chat and natural-language input
- Understands plain-English calculation requests such as:
  - `Calculate 25 plus 35`
  - `Multiply 12 by 8`
  - `Divide 100 by 4`
  - `Subtract 25 from 90`
- Also supports short expressions like `25 + 35`, `12 x 8`, `100 / 4`, and `90 - 25`
- Supports **Addition**, **Subtraction**, **Multiplication**, and **Division**
- Displays the answer and offers a **step-by-step explanation**
- Validates invalid inputs, rejects unsupported multi-number requests cleanly, and blocks division by zero
- Keeps chat history during the session
- Supports typing `reset` anytime or clicking **Clear Chat** in the sidebar

## Project Structure

```text
CalcMate-AI/
├── app.py                     # Streamlit chat UI and conversation flow
├── calculator/
│   ├── nlp_parser.py          # Rule-based natural-language math parser
│   └── operations.py          # Pure Python math and step-by-step explanation logic
├── requirements.txt           # Python dependencies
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
4. Start the app:
   ```powershell
   streamlit run app.py
   ```

Streamlit will open the app in your browser (usually at `http://localhost:8501`).

## Quick Manual Test Checklist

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

## Next Milestones (Future)

- Accept full math sentences (e.g., `"What is 25% of 80?"`)
- Add GenAI integration for natural explanations and word problems
