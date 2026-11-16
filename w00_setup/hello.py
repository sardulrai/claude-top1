"""Week 0: first Messages API call.

Reads ANTHROPIC_API_KEY from .env at the repo root, sends one message,
and prints the reply plus token usage.
"""

from pathlib import Path

import os

import anthropic
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# Smoke test: use the cheap model from .env (falls back to Haiku 5.5).
MODEL = os.getenv("CLAUDE_MODEL_FAST", "claude-haiku-5-5")

client = anthropic.Anthropic()  # picks up ANTHROPIC_API_KEY from the environment

response = client.messages.create(
    model=MODEL,
    max_tokens=200,
    messages=[
        {
            "role": "user",
            "content": "In two sentences: what should a credit analyst check first in a bank statement?",
        }
    ],
)

print(response.content[0].text)
print("---")
print(f"model:         {response.model}")
print(f"stop_reason:   {response.stop_reason}")
print(f"input tokens:  {response.usage.input_tokens}")
print(f"output tokens: {response.usage.output_tokens}")
