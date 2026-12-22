
import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("API key not found")

client = genai.Client(api_key=api_key)

try:
    print("Connecting to Gemini...", flush=True)

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents="Reply with: CalcMate AI is ready!"
    )

    print("\nGemini response:")
    print(response.text)

except Exception as error:
    print("Error:", type(error).__name__)
    print(str(error))

finally:
    client.close()
