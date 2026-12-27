# RESULTS - ClaudeCLI (W01)

Run date: **18 Dec 2026** (IST). Raw data: [results/benchmark_cache-off_2026-12-18.json](results/benchmark_cache-off_2026-12-18.json),
[results/benchmark_session_cache-on_2026-12-18.json](results/benchmark_session_cache-on_2026-12-18.json).
Reproduce: `uv run python scripts/benchmark.py --cache off` then `--cache on --session-only`.
USD->INR = 93.04 (FBIL reference rate, 4 Dec 2026, indicative).

## 1. Acceptance criteria

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | `python -m claudecli` on a fresh clone with only the key | **Pass** | `.env` optional (`config.load_env`); all defaults are in `config.yaml`. Smoke-tested with `-p` and with the scripted REPL in [results/demo_transcript.txt](results/demo_transcript.txt) |
| 2 | Streaming, clean Ctrl+C | **Pass** | `test_streams_token_by_token_*`, `test_ctrl_c_*`. Live: control returned **0.11 s** after the interrupt, stream closed |
| 3 | Memory, /reset /save /load | **Pass** | `test_multi_turn_memory_*`, `test_reset_save_load_roundtrip`, live transcript |
| 4 | YAML profiles | **Pass** | 3 profiles; `test_profiles_*`, `test_system_prompt_comes_from_profile` |
| 5 | Live meter, USD + INR | **Pass** | `test_meter_shows_usd_and_inr` (1M Haiku input tokens shows `$0.1000 (Rs 9.30)`) |
| 6 | Every stop_reason handled | **Pass** | 7-row parametrised test. Live: `max_tokens` stop at 80 tokens, then continue ended with `end_turn` (563 tokens) |
| 7 | Backoff with jitter on 429/529/5xx; none on 400/401/403 | **Pass** | 5 retryable plus 4 non-retryable cases tested; jitter bounds checked over 1,600 samples; `retry-after` respected. Live: 401 and 404 failed with **0 retries**, the 404 in 0.6 s |
| 8 | JSONL logs, no key | **Pass** | Redaction tests. Live scan of 93 log lines: **0** `sk-ant-` strings, real key not present |
| 9 | Tests pass in CI | **Pass locally (57/57)**; CI run on push | `.github/workflows/tests.yml` |
| 10 | Meter within 2% of Console, 20-turn session | **Pending (manual)** | See section 4 |
| S1 | `--model` + `/compare` | **Done** | section 3 |
| S2 | Count tokens before sending, warn above budget | **Done** | pre-count = billed input on **20/20 turns (0.0% error)**; `test_budget_warning_can_block_send` |

## 2. 20-turn session (Haiku 5.5, credit-analyst profile, prompts P01-P20 in one conversation, max_tokens 1024)

| | Cache off (baseline) | Cache on (`auto_cache: true`) | Change |
|---|---|---|---|
| Fresh input tokens | 184,335 | 365 | |
| Cache write / read tokens | 0 / 0 | 17,746 / 164,298 | |
| Output tokens | 18,290 | 17,674 | |
| **Cost** | **USD 0.0276 (Rs 2.57)** | **USD 0.0127 (Rs 1.18)** | **-54%** |
| Latency mean (95% bootstrap CI) | 5.9 s (5.3-6.4) | 5.4 s (4.7-6.0) | overlapping CIs: no significant change |
| Latency p50 / p90 | 6.4 / 6.9 s | 6.3 / 6.6 s | |
| TTFT p50 / p90 | 3.1 / 5.0 s | 2.8 / 5.7 s | |
| Turns ending `max_tokens` | 15 / 20 | 13 / 20 | see error analysis |
| Retries needed | 0 | 0 | |

Input cost fell by about 90%. What remains is mostly output, so the overall saving is 54%.

## 3. /compare: Haiku 5.5 vs Sonnet 5.5 (5 exec-briefer prompts, max_tokens 4000)

| Model | Total cost | Mean output tokens | Mean words | Mean latency |
|---|---|---|---|---|
| claude-haiku-5-5 | USD 0.0036 | 1,411 | 268 | 7.2 s |
| claude-sonnet-5-5 | USD 0.0791 (**22x**) | 1,550 | 280 | 11.9 s |

Quality was not scored this week. Grading comes in W04 (evals). Sonnet ran through the refusal-fallback
beta endpoint, and no fallback fired on these prompts.

## 4. Cost meter vs Console (criterion 10): procedure, not yet done
The meter re-prices `usage` from each response, so it can only differ from the Console if:
(a) a price in `pricing.csv` is wrong, (b) we miss a usage field, or (c) some calls never get logged.
- Today's meter total from the logs (`scripts/meter_from_logs.py 2026-12-18`): Haiku 5.5, 51 calls, **USD 0.04484**;
  Sonnet 5.5, 5 calls, **USD 0.07913**; total **USD 0.12397**.
- **To do:** in the Console, open Usage/Cost for 18 Dec (UTC), same workspace. Then write
  `error % = |meter - console| / console` here. Any other traffic on this key that day (e.g. `trials.py`) has to be
  subtracted first.

## 5. Error analysis: what failed or surprised
1. **`max_tokens` hit on 65-75% of turns at a 1,024 cap.** Haiku 5.5 runs adaptive thinking by default, and
   thinking tokens count against `max_tokens` and are billed as output. Answers averaged ~270 words, yet output averaged
   ~1,400 tokens. *Action:* the default cap stays at 16,000 (streaming makes that safe). The 1,024 cap was a deliberate
   cost limit in the benchmark only.
2. **No caching was happening by default.** The full history is re-sent each turn, so input grows roughly with the square
   of the turn count (184k input tokens for 20 turns). *Action:* turned on top-level automatic caching (-54%).
3. **Test bug found while building:** the fake SDK kept a reference to the live history list, so a test saw
   later turns. *Fix:* the fake now deep-copies its params, the same way the real SDK serialises at call time.
4. **Pre-count costs one extra round trip per turn** (`count_tokens`). It is free, but adds latency. It can be turned off with
   `--no-precount`.

## 6. Cost of this week's live testing
About **USD 0.124 (Rs 11.5)** in total, from the log re-pricing above.
