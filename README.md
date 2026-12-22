# CalcMate AI

CalcMate AI is a beginner-friendly conversational calculator built with **Python** and **Streamlit**. This first milestone focuses on a clean chat prototype without any external AI API yet.

## Features

- Friendly welcome message and guided chat flow
- Supports **Addition**, **Subtraction**, **Multiplication**, and **Division**
- Lets users choose between a **direct answer** and a **step-by-step explanation**
- Validates invalid inputs (unknown operations, non-numeric entries) and blocks division by zero
- Keeps chat history during the session
- Supports typing `reset` anytime or clicking **Clear Chat** in the sidebar

## Project Structure

```text
CalcMate-AI/
├── app.py                     # Streamlit chat UI and conversation flow
├── calculator/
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
