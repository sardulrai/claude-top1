"""cli.py: stop_reason handling, memory hygiene, meter, slash commands. API fully mocked."""

import random

import anthropic
import pytest
from claudecli.cli import App, decide_stop_action
from claudecli.client import ClaudeClient, TurnResult
from claudecli.pricing import PriceTable
from claudecli.profiles import load_profiles
from w01_fakes import FakeReply, FakeSDK, MemoryLogger, make_settings, status_error


def make_app(script, answers=(), **settings):
    sdk = FakeSDK(script)
    s = make_settings(**settings)
    client = ClaudeClient(s, MemoryLogger(), sdk=sdk, sleep=lambda _: None, rng=random.Random(0))
    printed: list[str] = []
    answers = list(answers)
    app = App(s, client, PriceTable.from_csv(), load_profiles(), profile="credit-analyst",
              out=printed.append, ask=lambda _q: answers.pop(0))
    return app, sdk, printed


# ---- stop reasons ---------------------------------------------------------------------


@pytest.mark.parametrize("reason,keep,cont", [
    ("end_turn", True, False),
    ("max_tokens", True, True),
    ("stop_sequence", True, False),
    ("refusal", False, False),
    ("pause_turn", True, False),
    ("tool_use", True, False),
    ("something_new", True, False),
])
def test_every_stop_reason_has_an_explicit_action(reason, keep, cont):
    action = decide_stop_action(TurnResult(stop_reason=reason))
    assert (action.keep_reply, action.offer_continue) == (keep, cont)
    if reason != "end_turn":
        assert action.message


def test_refusal_message_names_category_and_turn_is_dropped():
    app, _, printed = make_app([FakeReply(chunks=[], stop_reason="refusal", stop_details={"category": "cyber"})])
    app.chat("something")
    assert app.session.messages == []                     # history stays valid
    assert "category: cyber" in "".join(printed)
    assert app.session.totals.turns == 1                  # still metered: refusals can be billed


def test_max_tokens_offers_continue_and_sends_continue_prompt():
    app, sdk, _ = make_app([FakeReply(chunks=["part one"], stop_reason="max_tokens"),
                            FakeReply(chunks=[" part two"])], answers=["y"])
    app.chat("write a long thing")
    roles = [m["role"] for m in app.session.messages]
    assert roles == ["user", "assistant", "user", "assistant"]
    assert app.session.messages[2]["content"] == "continue please"
    assert len(sdk.calls) == 2


def test_max_tokens_declined_keeps_partial():
    app, sdk, _ = make_app([FakeReply(chunks=["part"], stop_reason="max_tokens")], answers=["n"])
    app.chat("x")
    assert [m["role"] for m in app.session.messages] == ["user", "assistant"]
    assert len(sdk.calls) == 1


# ---- memory hygiene -------------------------------------------------------------------


def test_multi_turn_memory_sends_full_history():
    app, sdk, _ = make_app([FakeReply(chunks=["A1"]), FakeReply(chunks=["A2"])])
    app.chat("Q1")
    app.chat("Q2")
    sent = sdk.calls[1]["messages"]
    assert [m["role"] for m in sent] == ["user", "assistant", "user"]
    assert sent[0]["content"] == "Q1" and sent[2]["content"] == "Q2"


def test_cancel_and_error_leave_history_unchanged():
    app, _, printed = make_app([FakeReply(chunks=["a", "b"], interrupt_after=1),
                                status_error(anthropic.AuthenticationError, 401)])
    app.chat("first")
    app.chat("second")
    assert app.session.messages == []
    out = "".join(printed)
    assert "cancelled" in out and "401" in out


def test_system_prompt_comes_from_profile():
    app, sdk, _ = make_app([FakeReply()])
    app.chat("hi")
    assert "credit analyst" in sdk.calls[0]["system"]


# ---- meter + budget -------------------------------------------------------------------


def test_meter_shows_usd_and_inr():
    app, _, printed = make_app([FakeReply(input_tokens=1_000_000, output_tokens=0)])  # haiku: $0.10
    app.chat("hi")
    out = "".join(printed)
    assert "turn $0.1000 (Rs 9.30)" in out
    assert app.session.totals.cost_usd == pytest.approx(0.10)


def test_budget_warning_can_block_send():
    app, sdk, printed = make_app([FakeReply()], answers=["n"], precount_tokens=True, token_budget_warn=50)
    sdk.token_count = 51
    app.chat("big prompt")
    assert sdk.calls == [] and app.session.messages == []
    assert "Not sent" in "".join(printed)


def test_budget_under_limit_sends_without_asking():
    app, sdk, _ = make_app([FakeReply()], answers=[], precount_tokens=True, token_budget_warn=50)
    sdk.token_count = 10
    app.chat("small")
    assert len(sdk.calls) == 1


# ---- commands -------------------------------------------------------------------------


def test_reset_save_load_roundtrip(tmp_path):
    app, _, _ = make_app([FakeReply(chunks=["A1"])])
    app.chat("Q1")
    path = tmp_path / "s.json"
    app.handle_command(f"/save {path}")
    app.handle_command("/reset")
    assert app.session.messages == []
    app.handle_command(f"/load {path}")
    assert [m["role"] for m in app.session.messages] == ["user", "assistant"]
    assert app.session.profile == "credit-analyst"


def test_model_and_profile_switch():
    app, sdk, printed = make_app([FakeReply()])
    app.handle_command("/model claude-sonnet-5-5")
    app.handle_command("/profile exec-briefer")
    app.chat("hi")
    assert sdk.calls[0]["model"] == "claude-sonnet-5-5"
    assert "executives" in sdk.calls[0]["system"]
    app.handle_command("/profile nope")
    assert "No profile" in "".join(printed)


def test_compare_runs_two_models_without_touching_memory():
    app, sdk, _printed = make_app([FakeReply(chunks=["fast"]), FakeReply(chunks=["smart"], model="claude-sonnet-5-5")])
    results = app.compare("same prompt")
    assert len(results) == 2
    assert sorted(c["model"] for c in sdk.calls) == ["claude-haiku-5-5", "claude-sonnet-5-5"]
    assert app.session.messages == []
    assert app.session.totals.turns == 2


def test_quit_returns_false():
    app, _, _ = make_app([])
    assert app.handle_command("/quit") is False
    assert app.handle_command("/help") is True
