import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key or api_key == "AQ.Ab8RN6KkG52-oA8V_iV_S9Q8tqCcRjfu_qmzCh78LyErTfkLv":
    raise ValueError("Please add your real Gemini API key to .env")

client = genai.Client(api_key=api_key)

response = client.models.generate_content(
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    contents="Explain RAG in three simple sentences."
)

print(response.text)