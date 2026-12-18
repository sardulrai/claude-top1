"""client.py: streaming, retry policy, Ctrl+C, fallbacks, usage reading. API fully mocked."""

import random

import anthropic
import pytest
from claudecli.client import (
    ClaudeClient,
    StreamBrokenError,
    backoff_delay,
    is_retryable,
)
from w01_fakes import (
    FakeReply,
    FakeSDK,
    MemoryLogger,
    connection_error,
    make_settings,
    status_error,
)


def make_client(script, **settings):
    sleeps: list[float] = []
    sdk = FakeSDK(script)
    client = ClaudeClient(make_settings(**settings), MemoryLogger(), sdk=sdk,
                          sleep=sleeps.append, rng=random.Random(0))
    return client, sdk, sleeps


# ---- streaming ------------------------------------------------------------------------


def test_streams_token_by_token_and_reads_usage():
    client, sdk, _ = make_client([FakeReply(chunks=["Hel", "lo", "!"], input_tokens=12, output_tokens=3)])
    seen = []
    result = client.stream_turn("sys", [{"role": "user", "content": "hi"}], on_text=seen.append)
    assert seen == ["Hel", "lo", "!"]                      # delivered chunk by chunk
    assert result.text == "Hello!"
    assert result.usage.input_tokens == 12 and result.usage.output_tokens == 3
    assert result.stop_reason == "end_turn"
    assert result.attempts == 1
    assert sdk.calls[0]["system"] == "sys"
    assert sdk.streams[0].closed


def test_thinking_blocks_kept_unsigned_ones_dropped():
    from w01_fakes import Block
    reply = FakeReply(extra_blocks=[Block(type="thinking", thinking="", signature="sig123"),
                                    Block(type="thinking", thinking="", signature="")])
    client, _, _ = make_client([reply])
    result = client.stream_turn("", [{"role": "user", "content": "hi"}], on_text=lambda t: None)
    types = [b["type"] for b in result.content]
    assert types == ["thinking", "text"]
    assert result.content[0]["signature"] == "sig123"


def test_ctrl_c_cancels_cleanly_and_closes_stream():
    client, sdk, _ = make_client([FakeReply(chunks=["a", "b", "c"], interrupt_after=2)])
    result = client.stream_turn("", [{"role": "user", "content": "hi"}], on_text=lambda t: None)
    assert result.cancelled and result.text == "ab"
    assert sdk.streams[0].closed                           # HTTP connection released
    assert "cancelled" in client.logger.events()


# ---- retry policy ---------------------------------------------------------------------


@pytest.mark.parametrize("exc", [
    status_error(anthropic.RateLimitError, 429),
    status_error(anthropic.InternalServerError, 500),
    status_error(anthropic.APIStatusError, 529),
    status_error(anthropic.APIStatusError, 503),
    connection_error(),
])
def test_retryable_errors_are_retried_then_succeed(exc):
    client, _sdk, sleeps = make_client([exc, exc, FakeReply()])
    result = client.stream_turn("", [{"role": "user", "content": "hi"}], on_text=lambda t: None)
    assert result.text == "Hello world"
    assert result.attempts == 3
    assert len(sleeps) == 2
    assert client.logger.events().count("retry") == 2


@pytest.mark.parametrize("cls,code", [
    (anthropic.BadRequestError, 400),
    (anthropic.AuthenticationError, 401),
    (anthropic.PermissionDeniedError, 403),
    (anthropic.NotFoundError, 404),
])
def test_client_errors_are_never_retried(cls, code):
    client, sdk, sleeps = make_client([status_error(cls, code), FakeReply()])
    with pytest.raises(cls):
        client.stream_turn("", [{"role": "user", "content": "hi"}], on_text=lambda t: None)
    assert len(sdk.calls) == 1 and sleeps == []
    assert client.logger.events()[-1] == "error"


def test_gives_up_after_max_attempts():
    err = status_error(anthropic.RateLimitError, 429)
    client, sdk, sleeps = make_client([err] * 4)
    with pytest.raises(anthropic.RateLimitError):
        client.stream_turn("", [{"role": "user", "content": "hi"}], on_text=lambda t: None)
    assert len(sdk.calls) == 4 and len(sleeps) == 3       # 4 tries, 3 sleeps between them


def test_failure_after_text_is_not_retried():
    reply = FakeReply(chunks=["partial", " more"], fail_after=1,
                      fail_with=status_error(anthropic.APIStatusError, 529))
    client, sdk, sleeps = make_client([reply, FakeReply()])
    with pytest.raises(StreamBrokenError) as info:
        client.stream_turn("", [{"role": "user", "content": "hi"}], on_text=lambda t: None)
    assert info.value.partial_text == "partial"
    assert len(sdk.calls) == 1 and sleeps == []


def test_is_retryable_table():
    assert is_retryable(status_error(anthropic.APIStatusError, 408))
    assert is_retryable(status_error(anthropic.APIStatusError, 502))
    assert not is_retryable(status_error(anthropic.APIStatusError, 413))
    assert not is_retryable(ValueError("not an API error"))


def test_backoff_is_exponential_jittered_and_capped():
    rng = random.Random(42)
    for attempt in range(8):
        ceiling = min(8.0, 1.0 * 2 ** attempt)
        samples = [backoff_delay(attempt, 1.0, 8.0, rng) for _ in range(200)]
        assert all(0 <= s <= ceiling for s in samples)
        assert len(set(samples)) > 150                     # really random, not a fixed delay
    assert max(backoff_delay(10, 1.0, 8.0, rng) for _ in range(200)) <= 8.0


def test_backoff_respects_retry_after_header():
    rng = random.Random(1)
    assert backoff_delay(0, 1.0, 30.0, rng, retry_after=7.0) >= 7.0
    assert backoff_delay(0, 1.0, 5.0, rng, retry_after=60.0) == 5.0   # but never above the cap


def test_retry_after_header_used_in_loop():
    err = status_error(anthropic.RateLimitError, 429, headers={"retry-after": "3"})
    client, _, sleeps = make_client([err, FakeReply()])
    client.stream_turn("", [{"role": "user", "content": "hi"}], on_text=lambda t: None)
    assert sleeps[0] >= 3.0


# ---- fallbacks, count_tokens ----------------------------------------------------------


def test_fallback_beta_only_for_listed_models():
    client, sdk, _ = make_client([FakeReply(model="claude-sonnet-5-5"), FakeReply()])
    client.stream_turn("", [{"role": "user", "content": "x"}], on_text=lambda t: None, model="claude-sonnet-5-5")
    client.stream_turn("", [{"role": "user", "content": "x"}], on_text=lambda t: None, model="claude-haiku-5-5")
    assert sdk.calls[0]["beta"] and sdk.calls[0]["fallbacks"] == "default"
    assert not sdk.calls[1]["beta"] and "fallbacks" not in sdk.calls[1]


def test_served_model_recorded_when_fallback_runs():
    client, _, _ = make_client([FakeReply(model="claude-opus-4-8")])
    r = client.stream_turn("", [{"role": "user", "content": "x"}], on_text=lambda t: None, model="claude-sonnet-5-5")
    assert r.requested_model == "claude-sonnet-5-5" and r.served_model == "claude-opus-4-8"


def test_count_tokens():
    client, sdk, _ = make_client([])
    sdk.token_count = 4242
    assert client.count_tokens("sys", [{"role": "user", "content": "x"}]) == 4242
    assert sdk.count_calls[0]["system"] == "sys"


def test_auto_cache_adds_top_level_cache_control():
    client, sdk, _ = make_client([FakeReply(), FakeReply()], auto_cache=True)
    client.stream_turn("", [{"role": "user", "content": "x"}], on_text=lambda t: None)
    assert sdk.calls[0]["cache_control"] == {"type": "ephemeral"}
    client.settings = make_settings(auto_cache=False)
    client.stream_turn("", [{"role": "user", "content": "x"}], on_text=lambda t: None)
    assert "cache_control" not in sdk.calls[1]
