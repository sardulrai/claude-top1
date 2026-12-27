# ClaudeCLI - W01 project (The Claude API from first principles)

**Phase:** Foundations  |  **23 Nov 2026 - 29 Nov 2026** (built 18 Dec 2026)

## Project
**ClaudeCLI** - a production-grade terminal client: streaming chat with memory, system-prompt profiles,
a live token + USD/INR cost meter, explicit stop-reason handling and correct retries. It is the base
layer reused by later weeks.

## Status
**Built, tested and benchmarked (18 Dec 2026).** 57 mocked tests pass; the live benchmark was run on
Haiku 5.5 and Sonnet 5.5. Still open: the Console 2% cost check (needs your Console login) and the GIF.

![demo](docs/demo.png)

## Problem
Raw SDK calls hide everything that matters in production: what a turn costs, why it stopped,
what happens on a 429 or 529, and what was sent. Later projects need one well-behaved client
that answers those questions every time.

## Approach
| Concern | Where | How |
|---|---|---|
| One place for model, retries, logging | [claudecli/client.py](claudecli/client.py) | `ClaudeClient` wraps the SDK (SDK retries off, ours on) |
| Streaming + Ctrl+C | `client.stream_turn` | `messages.stream()` -> `text_stream`; KeyboardInterrupt closes the stream, turn is discarded |
| Memory, /reset /save /load | [claudecli/session.py](claudecli/session.py) | full content blocks kept (thinking blocks included), versioned JSON |
| Profiles | [claudecli/profiles.yaml](claudecli/profiles.yaml) | `default`, `credit-analyst`, `exec-briefer`; `/profile <name>` |
| Live meter | [claudecli/pricing.py](claudecli/pricing.py) + `cli.meter_line` | prices from [data/pricing.csv](data/pricing.csv), INR from [config.yaml](claudecli/config.yaml) |
| Stop reasons | `cli.decide_stop_action` | end_turn, max_tokens (offer continue), refusal (message + drop turn), stop_sequence, pause_turn, tool_use, unknown |
| Retries | `client.is_retryable` / `backoff_delay` | full-jitter exponential backoff on 408/409/429/5xx/529 + network; never on 400/401/403/404 |
| Logs | [claudecli/logs.py](claudecli/logs.py) | `logs/YYYY-MM-DD.jsonl`, secrets redacted |
| Stretch 1 | `--model`, `/model`, `/compare` | same prompt to Haiku and Sonnet in parallel, with a cost table |
| Stretch 2 | `App.precheck_budget` | free `count_tokens` before every send; asks before sending above the budget |
| Extra | `auto_cache` | automatic prompt caching cut the 20-turn session cost by 54% |

## How to run
```bash
# from the repo root, once
uv sync
# credentials: ANTHROPIC_API_KEY in the environment or in the repo's .env  (or `ant auth login`)

cd w01_api_foundations/claudecli_project
uv run python -m claudecli                                  # interactive
uv run python -m claudecli --model claude-haiku-5-5 --profile credit-analyst
uv run python -m claudecli -p "Explain FOIR in 3 bullets"   # one-shot
uv run pytest -q                                            # tests (no key needed)
uv run python scripts/benchmark.py                          # live benchmark (~USD 0.10)
uv run python scripts/meter_from_logs.py 2026-12-18         # re-price a day's log for the Console check
```
Type `/help` inside the CLI for the commands.

## Results (full detail in [RESULTS.md](RESULTS.md))
| Metric | Value |
|---|---|
| Tests | 57 passed (API mocked), client.py coverage 97% |
| 20-turn session, Haiku 5.5, cache off -> on | USD 0.0276 -> **USD 0.0127 (-54%)**, Rs 2.57 -> Rs 1.18 |
| Latency per turn (cache on) | mean 5.4 s (95% CI 4.7-6.0), p50 6.3 s; TTFT p50 2.8 s |
| Pre-count accuracy (`count_tokens` vs billed input) | 0.0% error on 20/20 turns |
| Haiku 5.5 vs Sonnet 5.5, 5 exec prompts | USD 0.0036 vs 0.0791 (22x); 7.2 s vs 11.9 s mean |
| 401 / 404 | fail in < 1 s, 0 retries |
| Ctrl+C | stream closed, control back in 0.11 s |
| Log secret scan | 0 key strings in 93 log lines |

## Limitations
- The cost meter has not yet been checked against the Console (the procedure is in RESULTS.md).
- Retries happen only before the first token. A stream that breaks mid-reply is discarded, not resumed.
- When a refusal fallback runs, the meter prices the whole turn at the serving model's rate.
  This is an approximation. The test models had no refusals, so this path is untested live.
- One synchronous conversation; no tool use (that comes in W05).

## Files
`claudecli/` the package · `tests/` pytest (mocked) · `scripts/` benchmark + log re-pricer ·
`data/` prompts + prices · `results/` benchmark JSON + demo transcript · `docs/` screenshot ·
[PROJECT_REPORT.md](PROJECT_REPORT.md) (full report, start here) · [SPEC.md](SPEC.md) · [PLAN.md](PLAN.md) · [SESSION_LOG.md](SESSION_LOG.md) · [RESULTS.md](RESULTS.md) ·
[DECISIONS.md](DECISIONS.md) · [WALKTHROUGH.md](WALKTHROUGH.md) · `W01 - Claude API Foundations.docx` (learnings)

Your own exploration scripts from the week ([quickstart.py](../quickstart.py), [trials.py](../trials.py),
[trials_websearch.py](../trials_websearch.py), [notes_w1.md](../notes_w1.md)) stay one level up, in `w01_api_foundations/`.
