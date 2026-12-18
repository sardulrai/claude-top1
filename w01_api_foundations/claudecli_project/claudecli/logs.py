"""Append-only JSONL request/response log: logs/YYYY-MM-DD.jsonl (one JSON object per line).

Security: the API key never enters our code (the SDK reads it from the environment), but
we still scrub every record before writing, in case a key turns up inside a prompt, an
error message or a header dump. Two layers:
  1. drop any dict key that is a credential name (api_key, authorization, x-api-key ...)
  2. replace any string that looks like an Anthropic key (sk-ant-...) with [REDACTED]
tests/test_support.py proves both.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .config import LOG_DIR

SECRET_KEYS = {"api_key", "apikey", "x-api-key", "authorization", "anthropic_api_key", "auth_token"}
KEY_PATTERN = re.compile(r"sk-ant-[A-Za-z0-9_\-]+")
REDACTED = "[REDACTED]"


def redact(value: Any) -> Any:
    """Return a copy of `value` with secrets removed (recursive over dicts/lists)."""
    if isinstance(value, dict):
        return {
            k: (REDACTED if str(k).lower() in SECRET_KEYS else redact(v))
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    if isinstance(value, str):
        return KEY_PATTERN.sub(REDACTED, value)
    return value


class RequestLogger:
    """Writes one line per event. Event types used by client.py:
    request, response, retry, error, cancelled, count_tokens."""

    def __init__(self, log_dir: Path = LOG_DIR, enabled: bool = True):
        self.log_dir = log_dir
        self.enabled = enabled

    def path_for_today(self) -> Path:
        return self.log_dir / f"{datetime.now().strftime('%Y-%m-%d')}.jsonl"

    def log(self, event: str, **fields: Any) -> None:
        if not self.enabled:
            return
        record = {"ts": datetime.now(UTC).isoformat(timespec="milliseconds"), "event": event, **fields}
        self.log_dir.mkdir(parents=True, exist_ok=True)
        line = json.dumps(redact(record), ensure_ascii=False, default=str)
        with self.path_for_today().open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
