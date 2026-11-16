"""Week 0: first Messages API call.

Reads ANTHROPIC_API_KEY (and optional ANTHROPIC_WORKSPACE_ID) from .env at the
repo root, sends one message, and prints the reply, token usage and the
workspace the request ran in.
"""

import os
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# Smoke test: use the cheap model from .env (falls back to Haiku 5.5).
MODEL = os.getenv("CLAUDE_MODEL_FAST", "claude-haiku-5-5")

# ANTHROPIC_API_KEY is read from the environment automatically.
# A key that isn't scoped to one workspace must name the workspace on every request.
workspace_id = os.getenv("ANTHROPIC_WORKSPACE_ID", "").strip()
client = anthropic.Anthropic(
    default_headers={"anthropic-workspace-id": workspace_id} if workspace_id else None,
)

# with_raw_response gives us the HTTP headers as well as the parsed message.
raw = client.messages.with_raw_response.create(
    model=MODEL,
    max_tokens=200,
    messages=[
        {
            "role": "user",
            "content": "In two sentences: what should a credit analyst check first in a bank statement?",
        }
    ],
)
response = raw.parse()

print(response.content[0].text)
print("---")
print(f"model:         {response.model}")
print(f"stop_reason:   {response.stop_reason}")
print(f"input tokens:  {response.usage.input_tokens}")
print(f"output tokens: {response.usage.output_tokens}")
print(f"workspace:     {raw.headers.get('anthropic-workspace-id')}")
