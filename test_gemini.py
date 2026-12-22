
import os
from dotenv import load_dotenv
from google import genai

print("Loading API key...", flush=True)
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("API key not found in .env")

print("Creating Gemini client...", flush=True)
client = genai.Client(api_key=api_key)

try:
    print("Sending request to Gemini...", flush=True)

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents="Reply with: Hello from CalcMate AI!"
    )

    print("\nSUCCESS! Gemini responded:", flush=True)
    print(response.text, flush=True)

except Exception as error:
    print("\nAPI ERROR:", type(error).__name__)
    print(str(error))

finally:
    client.close()
