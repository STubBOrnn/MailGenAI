"""Step 1 of the project: prove your Groq API key works.

Run from the backend/ folder:   python scripts/check_groq.py
"""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq, GroqError

load_dotenv(Path(__file__).resolve().parents[2] / ".env")  # MailGenAI/.env

api_key = os.getenv("GROQ_API_KEY")
model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

if not api_key:
    sys.exit("GROQ_API_KEY is not set. Copy .env.example to .env and paste your key.")

client = Groq(api_key=api_key)

try:
    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a helpful assistant. Answer in one sentence."},
            {"role": "user", "content": "What is a cold email?"},
        ],
        temperature=0.5,
        max_completion_tokens=100,
    )
except GroqError as error:
    sys.exit(f"Groq call failed: {error}")

print("Model:", completion.model)
print("Answer:", completion.choices[0].message.content)
print("Finish reason:", completion.choices[0].finish_reason)
print("Tokens -> prompt:", completion.usage.prompt_tokens,
      "| completion:", completion.usage.completion_tokens,
      "| total:", completion.usage.total_tokens)
