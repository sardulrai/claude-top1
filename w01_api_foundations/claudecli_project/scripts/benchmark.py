"""Live benchmark for RESULTS.md. Spends real (small) money: about USD 0.10 in total.

    uv run python scripts/benchmark.py [--cache on/off] [--session-only]   (from w01_api_foundations/claudecli_project)

What it measures
  A. 20-turn session on Haiku 5.5 (prompts P01-P20 in ONE conversation, credit-analyst profile):
     per-turn tokens, cost, latency, time-to-first-token; and how close the free pre-count
     (count_tokens) is to the input tokens actually billed.
  B. Model comparison: 5 exec-briefer prompts on Haiku 5.5 vs Sonnet 5.5 (cost, latency, length).
  C. Live edge cases: unknown model (404), invalid key (401), max_tokens + continue, Ctrl+C,
     and a scan of today's log file for the API key.
Writes results/benchmark_[session_]cache-<on/off>_<date>.json and prints a markdown summary to paste into RESULTS.md.
"""

from __future__ import annotations

import json
import os
import random
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

WEEK_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WEEK_DIR))           # so `import claudecli` works when run as a script

import anthropic
from claudecli.client import ClaudeClient
from claudecli.config import load_env, load_settings
from claudecli.logs import RequestLogger
from claudecli.pricing import PriceTable, Usage
from claudecli.profiles import load_profiles

HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
TURN_MAX_TOKENS = 1024        # keeps the 20-turn session cheap and comparable


def load_prompts() -> list[dict]:
    path = WEEK_DIR / "data" / "prompts_sample.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def bootstrap_ci(values: list[float], n: int = 2000, seed: int = 0) -> tuple[float, float]:
    """95% bootstrap confidence interval for the mean (no scipy needed)."""
    rng = random.Random(seed)
    means = sorted(statistics.fmean(rng.choices(values, k=len(values))) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n)]


def pct(values: list[float], q: float) -> float:
    s = sorted(values)
    return s[min(len(s) - 1, round(q * (len(s) - 1)))]


def session_benchmark(client: ClaudeClient, prices: PriceTable, system: str, prompts: list[dict]) -> dict:
    messages: list[dict] = []
    turns = []
    for p in prompts[:20]:
        messages.append({"role": "user", "content": p["prompt"]})
        precount = client.count_tokens(system, messages, model=HAIKU)
        r = client.stream_turn(system, messages, on_text=lambda _t: None, model=HAIKU, max_tokens=TURN_MAX_TOKENS)
        messages.append({"role": "assistant", "content": r.content})
        cost = prices.cost_usd(r.served_model, r.usage)
        turns.append({
            "id": p["id"], "input_tokens": r.usage.input_tokens, "output_tokens": r.usage.output_tokens,
            "cache_w": r.usage.cache_creation_input_tokens, "cache_r": r.usage.cache_read_input_tokens,
            "precount": precount, "cost_usd": cost, "latency_s": r.latency_s, "ttft_s": r.ttft_s,
            "stop_reason": r.stop_reason, "attempts": r.attempts, "request_id": r.request_id,
        })
        print(f"  {p['id']}: in {r.usage.input_tokens:>6} cw {r.usage.cache_creation_input_tokens:>6} "
              f"cr {r.usage.cache_read_input_tokens:>6} out {r.usage.output_tokens:>5} "
              f"${cost:.5f} {r.latency_s:5.1f}s {r.stop_reason}")
    total = sum((Usage(t["input_tokens"], t["output_tokens"], t["cache_w"], t["cache_r"]) for t in turns), Usage())
    return {"turns": turns, "total_usage": total.__dict__,
            "total_cost_usd": sum(t["cost_usd"] for t in turns),
            "precount_abs_err_pct": [abs(t["precount"] - billed_input(t)) / billed_input(t) * 100 for t in turns]}


def billed_input(t: dict) -> int:
    """All input tokens of a turn, whether billed fresh, written to cache or read from cache."""
    return t["input_tokens"] + t["cache_w"] + t["cache_r"]


def compare_benchmark(client: ClaudeClient, prices: PriceTable, system: str, prompts: list[dict]) -> list[dict]:
    rows = []
    for p in [x for x in prompts if x["profile"] == "exec-briefer"][:5]:
        for model in (HAIKU, SONNET):
            r = client.complete(system, [{"role": "user", "content": p["prompt"]}], model=model, max_tokens=4000)
            rows.append({"id": p["id"], "model": model, "served_model": r.served_model,
                         "input_tokens": r.usage.input_tokens, "output_tokens": r.usage.output_tokens,
                         "cost_usd": prices.cost_usd(r.served_model, r.usage), "latency_s": r.latency_s,
                         "ttft_s": r.ttft_s, "words": len(r.text.split()), "stop_reason": r.stop_reason})
            print(f"  {p['id']} {model:<18} out {r.usage.output_tokens:>5} {r.latency_s:5.1f}s")
    return rows


def edge_cases(settings, logger: RequestLogger) -> dict:
    out: dict = {}
    msgs = [{"role": "user", "content": "Say hi in three words."}]

    # 404 unknown model: must fail fast, exactly one attempt
    c = ClaudeClient(settings, logger)
    t0 = time.perf_counter()
    try:
        c.stream_turn("", msgs, on_text=lambda _t: None, model="claude-does-not-exist")
        out["unknown_model"] = "UNEXPECTED SUCCESS"
    except anthropic.APIStatusError as exc:
        out["unknown_model"] = {"status": exc.status_code, "error": type(exc).__name__,
                                "seconds": round(time.perf_counter() - t0, 2)}

    # 401 invalid key: must fail fast, not retried (separate SDK object; key is obviously fake)
    bad_sdk = anthropic.Anthropic(api_key="invalid-test-key-not-real", max_retries=0)
    c = ClaudeClient(settings, logger, sdk=bad_sdk)
    before = len(logger_lines(logger))
    try:
        c.stream_turn("", msgs, on_text=lambda _t: None, model=HAIKU)
        out["invalid_key"] = "UNEXPECTED SUCCESS"
    except anthropic.APIStatusError as exc:
        retries = sum(1 for line in logger_lines(logger)[before:] if '"event": "retry"' in line)
        out["invalid_key"] = {"status": exc.status_code, "error": type(exc).__name__, "retries": retries}

    # max_tokens then continue (the CLI's "continue?" path, scripted)
    c = ClaudeClient(settings, logger)
    long_q = [{"role": "user", "content": "List 15 early-warning signals for MSME loan stress, one line each."}]
    r1 = c.stream_turn("", long_q, on_text=lambda _t: None, model=HAIKU, max_tokens=80)
    cont = [*long_q, {"role": "assistant", "content": r1.content},
            {"role": "user", "content": settings.continue_prompt}]
    r2 = c.stream_turn("", cont, on_text=lambda _t: None, model=HAIKU, max_tokens=2000)
    out["max_tokens_continue"] = {"first_stop": r1.stop_reason, "first_output_tokens": r1.usage.output_tokens,
                                  "continued_stop": r2.stop_reason, "continued_output_tokens": r2.usage.output_tokens}

    # Ctrl+C: raise KeyboardInterrupt from the token callback after 5 chunks
    seen = {"n": 0, "t": 0.0}

    def interrupt(_t: str) -> None:
        seen["n"] += 1
        if seen["n"] == 5:
            seen["t"] = time.perf_counter()
            raise KeyboardInterrupt

    r = c.stream_turn("", [{"role": "user", "content": "Write 400 words on credit bureaus in India."}],
                      on_text=interrupt, model=HAIKU, max_tokens=2000)
    out["ctrl_c"] = {"cancelled": r.cancelled, "chunks_before_cancel": seen["n"],
                     "seconds_to_return_after_interrupt": round(time.perf_counter() - seen["t"], 3)}

    # Secret scan of today's log
    key = os.getenv("ANTHROPIC_API_KEY", "")
    body = logger.path_for_today().read_text(encoding="utf-8")
    out["log_secret_scan"] = {"log_file": logger.path_for_today().name, "lines": body.count("\n"),
                              "real_key_found": bool(key) and key in body,
                              "sk_ant_strings_found": body.count("sk-ant-")}
    return out


def logger_lines(logger: RequestLogger) -> list[str]:
    p = logger.path_for_today()
    return p.read_text(encoding="utf-8").splitlines() if p.exists() else []


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", choices=["on", "off"], default="on", help="automatic prompt caching")
    ap.add_argument("--session-only", action="store_true", help="run part A only")
    args = ap.parse_args()
    load_env()
    settings = load_settings({"model": HAIKU, "auto_cache": args.cache == "on"})
    logger = RequestLogger()
    client = ClaudeClient(settings, logger)
    prices = PriceTable.from_csv()
    profiles = load_profiles()
    prompts = load_prompts()
    started = datetime.now().astimezone()

    print("A. 20-turn session (Haiku 5.5)")
    session = session_benchmark(client, prices, profiles["credit-analyst"].system, prompts)
    compare, edges = [], {}
    if not args.session_only:
        print("B. Haiku vs Sonnet on 5 exec-briefer prompts")
        compare = compare_benchmark(client, prices, profiles["exec-briefer"].system, prompts)
        print("C. Edge cases")
        edges = edge_cases(settings, logger)

    lat = [t["latency_s"] for t in session["turns"]]
    ttft = [t["ttft_s"] for t in session["turns"] if t["ttft_s"] is not None]
    summary = {
        "started": started.isoformat(timespec="seconds"),
        "finished": datetime.now().astimezone().isoformat(timespec="seconds"),
        "usd_inr": settings.usd_inr,
        "auto_cache": settings.auto_cache,
        "session": {
            "turns": len(session["turns"]), **session["total_usage"],
            "cost_usd": session["total_cost_usd"], "cost_inr": session["total_cost_usd"] * settings.usd_inr,
            "latency_mean_s": statistics.fmean(lat), "latency_mean_ci95": bootstrap_ci(lat),
            "latency_p50_s": pct(lat, 0.5), "latency_p90_s": pct(lat, 0.9),
            "ttft_mean_s": statistics.fmean(ttft), "ttft_mean_ci95": bootstrap_ci(ttft),
            "ttft_p50_s": pct(ttft, 0.5), "ttft_p90_s": pct(ttft, 0.9),
            "precount_err_pct_mean": statistics.fmean(session["precount_abs_err_pct"]),
            "precount_err_pct_max": max(session["precount_abs_err_pct"]),
            "total_retries": sum(t["attempts"] - 1 for t in session["turns"]),
        },
        "compare_by_model": {},
        "edge_cases": edges,
    }
    for model in (HAIKU, SONNET) if compare else ():
        rows = [r for r in compare if r["model"] == model]
        summary["compare_by_model"][model] = {
            "n": len(rows), "cost_usd_total": sum(r["cost_usd"] or 0 for r in rows),
            "output_tokens_mean": statistics.fmean(r["output_tokens"] for r in rows),
            "latency_mean_s": statistics.fmean(r["latency_s"] for r in rows),
            "words_mean": statistics.fmean(r["words"] for r in rows),
            "fallbacks_served": sum(1 for r in rows if r["served_model"] != model),
        }

    out_dir = WEEK_DIR / "results"
    out_dir.mkdir(exist_ok=True)
    tag = "session_" if args.session_only else ""
    out_path = out_dir / f"benchmark_{tag}cache-{args.cache}_{started.strftime('%Y-%m-%d')}.json"
    out_path.write_text(json.dumps({"summary": summary, "session_turns": session["turns"], "compare_rows": compare},
                                   indent=2, default=str), encoding="utf-8")
    print(json.dumps(summary, indent=2, default=str))
    print(f"\nwrote {out_path}")


if __name__ == "__main__":
    main()
