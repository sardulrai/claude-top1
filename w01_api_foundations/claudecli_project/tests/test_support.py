"""pricing.py, logs.py, profiles.py, session.py, config.py."""

import json

import pytest
from claudecli.config import load_settings
from claudecli.logs import REDACTED, RequestLogger, redact
from claudecli.pricing import PriceTable, Usage, _money
from claudecli.profiles import load_profiles
from claudecli.session import Session

# ---- pricing --------------------------------------------------------------------------


def test_pricing_csv_has_current_models():
    table = PriceTable.from_csv()
    for model in ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"]:
        assert table.get(model) is not None


def test_cost_formula_matches_hand_calculation():
    table = PriceTable.from_csv()
    usage = Usage(input_tokens=1200, output_tokens=800, cache_creation_input_tokens=1000, cache_read_input_tokens=5000)
    # sonnet 5.5: 2 / 10 / 2.50 / 0.10 USD per MTok
    expected = (1200 * 2 + 800 * 10 + 1000 * 2.5 + 5000 * 0.10) / 1e6
    assert table.cost_usd("claude-sonnet-5-5", usage) == pytest.approx(expected)


def test_unknown_model_cost_is_none_not_zero():
    assert PriceTable.from_csv().cost_usd("claude-unknown", Usage(1, 1)) is None


@pytest.mark.parametrize("text,value", [("$2.50", 2.5), ("0.10", 0.10), ("$0.10\ufffd", 0.10), (" 4 ", 4.0)])
def test_money_parser_tolerates_template_format(text, value):
    assert _money(text) == pytest.approx(value)


def test_usage_adds_and_reads_none_as_zero():
    class U:  # SDK usage objects can have None cache fields
        input_tokens, output_tokens = 3, 4
        cache_creation_input_tokens = None
        cache_read_input_tokens = None
    total = Usage.from_sdk(U()) + Usage(1, 1, 1, 1)
    assert total == Usage(4, 5, 1, 1)


# ---- logs -----------------------------------------------------------------------------


def test_redact_removes_keys_and_key_like_strings():
    record = {"api_key": "sk-ant-api03-SECRET", "headers": {"x-api-key": "abc", "Authorization": "Bearer t"},
              "messages": [{"content": "my key is sk-ant-usr-ABC_123-xyz ok"}]}
    clean = redact(record)
    dumped = json.dumps(clean)
    assert "SECRET" not in dumped and "ABC_123" not in dumped and "Bearer" not in dumped
    assert clean["messages"][0]["content"] == f"my key is {REDACTED} ok"


def test_logger_writes_dated_jsonl_without_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-api03-SHOULDNEVERAPPEAR")
    logger = RequestLogger(log_dir=tmp_path)
    logger.log("request", model="m", messages=[{"role": "user", "content": "sk-ant-api03-SHOULDNEVERAPPEAR"}])
    logger.log("response", text="ok")
    files = list(tmp_path.glob("*.jsonl"))
    assert len(files) == 1 and len(files[0].name) == len("2026-12-18.jsonl")
    body = files[0].read_text(encoding="utf-8")
    assert "SHOULDNEVERAPPEAR" not in body
    assert [json.loads(line)["event"] for line in body.splitlines()] == ["request", "response"]


# ---- profiles -------------------------------------------------------------------------


def test_profiles_load_required_ones():
    profiles = load_profiles()
    assert {"default", "credit-analyst", "exec-briefer"} <= set(profiles)
    assert all(p.system for p in profiles.values())


def test_bad_profile_file_fails_loudly(tmp_path):
    bad = tmp_path / "p.yaml"
    bad.write_text("x:\n  description: no system prompt\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_profiles(bad)


# ---- session --------------------------------------------------------------------------


def test_session_load_rejects_broken_alternation(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"format": "claudecli-session/1", "model": "m",
                                "messages": [{"role": "assistant", "content": "x"}]}), encoding="utf-8")
    with pytest.raises(ValueError):
        Session.load(str(path))


def test_session_save_keeps_totals(tmp_path):
    s = Session(model="claude-haiku-5-5")
    s.add_user("q")
    s.add_assistant([{"type": "text", "text": "a"}])
    s.record(Usage(10, 20), 0.5)
    loaded = Session.load(str(s.save(str(tmp_path / "x.json"))))
    assert loaded.totals.cost_usd == 0.5 and loaded.totals.usage == Usage(10, 20)


# ---- config ---------------------------------------------------------------------------


def test_model_precedence_flag_over_env_over_yaml(monkeypatch):
    monkeypatch.delenv("CLAUDE_MODEL", raising=False)
    assert load_settings().model == "claude-sonnet-5-5"
    monkeypatch.setenv("CLAUDE_MODEL", "claude-haiku-5-5")
    assert load_settings().model == "claude-haiku-5-5"
    assert load_settings({"model": "claude-opus-5-5"}).model == "claude-opus-5-5"
