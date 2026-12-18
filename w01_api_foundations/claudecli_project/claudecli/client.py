"""The ONE place ClaudeCLI talks to the Anthropic API.

Everything about a request lives here: which model, how we stream, when we retry,
what we log, and how we read usage. The CLI (cli.py) never imports `anthropic` for calls.

Main entry points
-----------------
    ClaudeClient.stream_turn(system, messages, on_text)  -> TurnResult   (chat turn, streamed)
    ClaudeClient.complete(system, messages, model)       -> TurnResult   (non-interactive, used by /compare)
    ClaudeClient.count_tokens(system, messages)          -> int          (free pre-flight count)

Retry policy (see `is_retryable` and `backoff_delay`)
-----------------------------------------------------
* Retry:      429 rate limit, 529 overloaded, any 5xx, 408 timeout, 409 conflict, network errors.
* Never:      400 / 401 / 403 / 404 / 413 / 422 - the same request will fail again, so retrying
              only wastes time and quota.
* Delay:      "full jitter" - sleep a random time in [0, min(max_delay, base * 2**attempt)].
              Jitter spreads out clients that failed together so they do not retry in lock-step.
              If the server sends a `retry-after` header we never sleep less than it asks.
* Streaming:  we only retry if the failure happened BEFORE the first token was shown. Once text
              is on screen a retry would print a second, different answer, so we surface the
              error instead and the CLI drops the half-finished turn.
* The SDK's own retries are switched off (max_retries=0) so this policy is the only one in play,
  every attempt is logged, and tests can drive it deterministically.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import anthropic

from .config import Settings
from .logs import RequestLogger
from .pricing import Usage

# HTTP statuses we retry. Everything >= 500 is retried too (see is_retryable).
RETRYABLE_STATUS = {408, 409, 429, 529}
FALLBACK_BETA = "server-side-fallback-2026-07-01"


# --------------------------------------------------------------------------- results


@dataclass
class TurnResult:
    """Everything the CLI needs after one request."""

    text: str = ""                                   # visible text only (what the user saw)
    content: list[dict[str, Any]] = field(default_factory=list)  # full blocks, for history
    stop_reason: str | None = None
    stop_details: dict[str, Any] | None = None       # only set when stop_reason == "refusal"
    usage: Usage = field(default_factory=Usage)
    requested_model: str = ""
    served_model: str = ""                           # differs from requested if a fallback ran
    request_id: str | None = None
    latency_s: float = 0.0                           # request start -> final message
    ttft_s: float | None = None                      # request start -> first text token
    attempts: int = 1
    cancelled: bool = False                          # user pressed Ctrl+C


class StreamBrokenError(RuntimeError):
    """The stream failed AFTER text was shown; not retried (see module docstring)."""

    def __init__(self, partial_text: str, cause: Exception):
        super().__init__(f"stream failed after partial output: {cause}")
        self.partial_text = partial_text
        self.cause = cause


# --------------------------------------------------------------------------- retry policy


def status_of(exc: BaseException) -> int | None:
    return getattr(exc, "status_code", None)


def is_retryable(exc: BaseException) -> bool:
    """True only for failures that might succeed if we try again later."""
    if isinstance(exc, anthropic.APIConnectionError):   # includes APITimeoutError
        return True
    if isinstance(exc, anthropic.APIStatusError):
        code = exc.status_code
        return code in RETRYABLE_STATUS or code >= 500
    return False


def retry_after_seconds(exc: BaseException) -> float | None:
    """Read the server's `retry-after` header (seconds) if the error carries one."""
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if not headers:
        return None
    try:
        return float(headers.get("retry-after"))
    except (TypeError, ValueError):
        return None


def backoff_delay(attempt: int, base: float, cap: float, rng: random.Random,
                  retry_after: float | None = None) -> float:
    """Full-jitter exponential backoff. attempt=0 is the first RETRY.
    attempt 0 -> [0, base], 1 -> [0, 2*base], 2 -> [0, 4*base] ... never above cap,
    and never below the server's retry-after (itself capped at `cap`)."""
    ceiling = min(cap, base * (2 ** attempt))
    delay = rng.uniform(0, ceiling)
    if retry_after is not None:
        delay = max(delay, min(retry_after, cap))
    return delay


# --------------------------------------------------------------------------- helpers


def history_blocks(content: list[Any]) -> list[dict[str, Any]]:
    """Turn the SDK's response blocks into plain dicts we can store, save to JSON and send back.

    We keep ALL block types (thinking, fallback, text) because current models expect their
    thinking blocks to be passed back unchanged. One exception: a thinking block cut off by
    max_tokens has no signature and the API would reject it, so we drop that one."""
    blocks = []
    for block in content:
        data = block.to_dict() if hasattr(block, "to_dict") else dict(block)
        if data.get("type") == "thinking" and not data.get("signature"):
            continue
        blocks.append(data)
    return blocks


def visible_text(content: list[Any]) -> str:
    return "".join(getattr(b, "text", "") for b in content if getattr(b, "type", None) == "text")


def build_sdk_client(settings: Settings) -> anthropic.Anthropic:
    """The real SDK client. max_retries=0 because WE own retries (see module docstring).
    A key that spans several workspaces must name one on every request (same as W00)."""
    headers = {"anthropic-workspace-id": settings.workspace_id} if settings.workspace_id else None
    return anthropic.Anthropic(max_retries=0, default_headers=headers)


# --------------------------------------------------------------------------- client


class ClaudeClient:
    def __init__(
        self,
        settings: Settings,
        logger: RequestLogger | None = None,
        sdk: Any = None,                                  # inject a fake in tests
        sleep: Callable[[float], None] = time.sleep,      # inject a no-op in tests
        rng: random.Random | None = None,
        clock: Callable[[], float] = time.perf_counter,
    ):
        self.settings = settings
        self.model = settings.model
        self.logger = logger or RequestLogger()
        self._sdk = sdk if sdk is not None else build_sdk_client(settings)
        self._sleep = sleep
        self._rng = rng or random.Random()
        self._clock = clock

    # ---- request building ------------------------------------------------------------

    def _uses_fallback(self, model: str) -> bool:
        return self.settings.refusal_fallbacks and model in self.settings.fallback_models

    def _params(self, system: str, messages: list[dict], model: str, max_tokens: int) -> dict[str, Any]:
        params: dict[str, Any] = {"model": model, "max_tokens": max_tokens, "messages": messages}
        if system:
            params["system"] = system
        if self.settings.auto_cache:
            # Automatic prompt caching: the API caches the prompt up to the last cacheable block.
            # Next turn, everything already sent is read from cache at ~10% of the input price.
            # Prompts below the model's minimum cacheable length are simply not cached (no error).
            params["cache_control"] = {"type": "ephemeral"}
        return params

    def _open_stream(self, params: dict[str, Any]):
        """Open a streaming request. For models in `fallback_models` we use the beta endpoint
        with server-side refusal fallback: if the model's safety classifier declines, the API
        re-runs the turn on Anthropic's recommended fallback model inside the same call."""
        if self._uses_fallback(params["model"]):
            return self._sdk.beta.messages.stream(**params, betas=[FALLBACK_BETA], fallbacks="default")
        return self._sdk.messages.stream(**params)

    # ---- the retry loop --------------------------------------------------------------

    def _with_retries(self, label: str, call: Callable[[int], TurnResult]) -> TurnResult:
        """Run `call(attempt_number)` until it succeeds, fails permanently, or attempts run out."""
        max_attempts = max(1, self.settings.retry.max_attempts)
        for attempt in range(1, max_attempts + 1):
            try:
                result = call(attempt)
                result.attempts = attempt
                return result
            except StreamBrokenError:
                raise                                    # text already shown - never retry
            except anthropic.APIError as exc:
                retry = is_retryable(exc) and attempt < max_attempts
                self.logger.log(
                    "retry" if retry else "error",
                    what=label, attempt=attempt, error_type=type(exc).__name__,
                    status=status_of(exc), message=str(exc)[:500],
                )
                if not retry:
                    raise
                delay = backoff_delay(attempt - 1, self.settings.retry.base_delay_s,
                                      self.settings.retry.max_delay_s, self._rng, retry_after_seconds(exc))
                self._sleep(delay)
        raise AssertionError("unreachable")              # loop always returns or raises

    # ---- public API ------------------------------------------------------------------

    def stream_turn(
        self,
        system: str,
        messages: list[dict],
        on_text: Callable[[str], None],
        model: str | None = None,
        max_tokens: int | None = None,
    ) -> TurnResult:
        """Send one chat turn and stream the reply into `on_text` token by token.

        Ctrl+C: KeyboardInterrupt is caught here, the stream's `with` block closes the HTTP
        connection (so generation stops server-side), and we return cancelled=True. The CLI
        then discards the turn so history stays valid."""
        model = model or self.model
        params = self._params(system, messages, model, max_tokens or self.settings.max_tokens)
        self.logger.log("request", mode="stream", **params)

        def attempt_once(attempt: int) -> TurnResult:
            start = self._clock()
            result = TurnResult(requested_model=model)
            parts: list[str] = []
            try:
                with self._open_stream(params) as stream:
                    for chunk in stream.text_stream:
                        if result.ttft_s is None:
                            result.ttft_s = self._clock() - start
                        parts.append(chunk)
                        on_text(chunk)
                    final = stream.get_final_message()
            except KeyboardInterrupt:
                result.cancelled = True
                result.text = "".join(parts)
                result.latency_s = self._clock() - start
                self.logger.log("cancelled", model=model, attempt=attempt, partial_chars=len(result.text))
                return result
            except anthropic.APIError as exc:
                if parts:                               # failure after text was shown
                    self.logger.log("error", what="stream", attempt=attempt,
                                    error_type=type(exc).__name__, status=status_of(exc),
                                    message=str(exc)[:500], partial_chars=len("".join(parts)))
                    raise StreamBrokenError("".join(parts), exc) from exc
                raise                                   # nothing shown yet -> retry loop decides
            return self._finish(result, final, start)

        return self._with_retries("stream", attempt_once)

    def complete(self, system: str, messages: list[dict], model: str | None = None,
                 max_tokens: int | None = None) -> TurnResult:
        """Same as stream_turn but collects the text instead of printing it (used by /compare
        and the benchmark). Still streams on the wire, so long outputs never time out."""
        return self.stream_turn(system, messages, on_text=lambda _t: None, model=model, max_tokens=max_tokens)

    def count_tokens(self, system: str, messages: list[dict], model: str | None = None) -> int:
        """Pre-flight input-token count (free endpoint, no generation). Used for the budget warning."""
        params: dict[str, Any] = {"model": model or self.model, "messages": messages}
        if system:
            params["system"] = system

        def attempt_once(_attempt: int) -> TurnResult:
            resp = self._sdk.messages.count_tokens(**params)
            return TurnResult(usage=Usage(input_tokens=int(resp.input_tokens)))

        tokens = self._with_retries("count_tokens", attempt_once).usage.input_tokens
        self.logger.log("count_tokens", model=params["model"], input_tokens=tokens)
        return tokens

    # ---- response handling ------------------------------------------------------------

    def _finish(self, result: TurnResult, final: Any, start: float) -> TurnResult:
        result.latency_s = self._clock() - start
        result.stop_reason = getattr(final, "stop_reason", None)
        details = getattr(final, "stop_details", None)
        if details is not None:
            result.stop_details = details.to_dict() if hasattr(details, "to_dict") else dict(details)
        result.usage = Usage.from_sdk(getattr(final, "usage", None))
        result.served_model = getattr(final, "model", None) or result.requested_model
        result.request_id = getattr(final, "_request_id", None)
        content = list(getattr(final, "content", []) or [])
        result.text = visible_text(content)
        result.content = history_blocks(content)
        self.logger.log(
            "response",
            requested_model=result.requested_model, served_model=result.served_model,
            request_id=result.request_id, stop_reason=result.stop_reason, stop_details=result.stop_details,
            usage=result.usage.__dict__, latency_s=round(result.latency_s, 3),
            ttft_s=None if result.ttft_s is None else round(result.ttft_s, 3),
            text=result.text,
        )
        return result
