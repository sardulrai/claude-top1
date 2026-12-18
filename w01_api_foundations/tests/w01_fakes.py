"""Test doubles for the Anthropic SDK. No network, no API key.

FakeSDK mimics just the surface ClaudeClient uses:
    sdk.messages.stream(**params)            -> context manager with .text_stream / .get_final_message()
    sdk.beta.messages.stream(**params)       -> same, records that the beta (fallback) path was used
    sdk.messages.count_tokens(**params)      -> object with .input_tokens

Each call pops the next item from a script: either a FakeReply (success) or an exception
(raised when the stream is opened, i.e. before any text - the retryable case).
"""

from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any

import anthropic
from claudecli.config import RetrySettings, Settings


def make_settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = dict(  # noqa: C408 - keyword form reads like Settings(...)
        model="claude-haiku-5-5", max_tokens=1000, usd_inr=93.0, usd_inr_source="test",
        precount_tokens=False, token_budget_warn=30000, refusal_fallbacks=True,
        fallback_models=("claude-sonnet-5-5",), compare_models=("claude-haiku-5-5", "claude-sonnet-5-5"),
        continue_prompt="continue please", retry=RetrySettings(max_attempts=4, base_delay_s=1.0, max_delay_s=8.0),
    )
    base.update(overrides)
    return Settings(**base)


def status_error(cls: type, code: int, headers: dict[str, str] | None = None) -> anthropic.APIStatusError:
    """Build a real SDK error object (e.g. RateLimitError 429) without an HTTP call."""
    response = SimpleNamespace(status_code=code, headers=headers or {}, request=None)
    return cls(f"fake {code}", response=response, body=None)


def connection_error() -> anthropic.APIConnectionError:
    return anthropic.APIConnectionError(request=None)


class Block(SimpleNamespace):
    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)


class FakeReply:
    def __init__(self, chunks=("Hello", " world"), stop_reason="end_turn", model="claude-haiku-5-5",
                 input_tokens=10, output_tokens=5, cache_w=0, cache_r=0, stop_details=None,
                 extra_blocks=(), fail_after: int | None = None, fail_with: Exception | None = None,
                 interrupt_after: int | None = None):
        self.chunks = list(chunks)
        self.stop_reason = stop_reason
        self.model = model
        self.usage = SimpleNamespace(input_tokens=input_tokens, output_tokens=output_tokens,
                                     cache_creation_input_tokens=cache_w, cache_read_input_tokens=cache_r)
        self.stop_details = stop_details
        self.extra_blocks = list(extra_blocks)
        self.fail_after = fail_after          # raise fail_with after N chunks (mid-stream failure)
        self.fail_with = fail_with
        self.interrupt_after = interrupt_after  # raise KeyboardInterrupt after N chunks (Ctrl+C)

    def final(self):
        text = "".join(self.chunks)
        content = [*self.extra_blocks] + ([Block(type="text", text=text)] if text else [])
        return SimpleNamespace(content=content, stop_reason=self.stop_reason, model=self.model,
                               usage=self.usage, stop_details=self.stop_details, _request_id="req_fake")


class FakeStream:
    def __init__(self, reply: FakeReply):
        self.reply = reply
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.closed = True                    # mirrors the SDK closing the HTTP connection
        return False

    @property
    def text_stream(self):
        for i, chunk in enumerate(self.reply.chunks):
            if self.reply.interrupt_after is not None and i == self.reply.interrupt_after:
                raise KeyboardInterrupt
            if self.reply.fail_after is not None and i == self.reply.fail_after:
                raise self.reply.fail_with
            yield chunk

    def get_final_message(self):
        return self.reply.final()


class _Messages:
    def __init__(self, sdk: FakeSDK, beta: bool):
        self.sdk, self.beta = sdk, beta

    def stream(self, **params):
        # deep-copy: the real SDK serialises params at call time, later list edits must not leak in
        self.sdk.calls.append(copy.deepcopy({"beta": self.beta, **params}))
        item = self.sdk.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        stream = FakeStream(item)
        self.sdk.streams.append(stream)
        return stream

    def count_tokens(self, **params):
        self.sdk.count_calls.append(params)
        return SimpleNamespace(input_tokens=self.sdk.token_count)


class FakeSDK:
    def __init__(self, script=None, token_count: int = 100):
        self.script = list(script or [])
        self.calls: list[dict] = []
        self.count_calls: list[dict] = []
        self.streams: list[FakeStream] = []
        self.token_count = token_count
        self.messages = _Messages(self, beta=False)
        self.beta = SimpleNamespace(messages=_Messages(self, beta=True))


class MemoryLogger:
    """Collects log records in a list instead of writing files."""

    def __init__(self):
        self.records: list[dict] = []

    def log(self, event: str, **fields):
        self.records.append({"event": event, **fields})

    def events(self) -> list[str]:
        return [r["event"] for r in self.records]
