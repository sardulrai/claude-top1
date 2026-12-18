# PLAN - ClaudeCLI (W01)

Build order, smallest testable step first. Each step names the test that proves it.

| # | Step | Files | Proven by |
|---|---|---|---|
| 1 | Data: prompts copied, pricing CSV cleaned (`$`, stray non-ASCII removed) | `data/` | `test_pricing_csv_has_current_models`, `test_money_parser_*` |
| 2 | Settings with precedence flag > env > YAML | `config.py`, `config.yaml` | `test_model_precedence_*` |
| 3 | Price table + cost formula incl. cache read/write | `pricing.py` | `test_cost_formula_matches_hand_calculation` |
| 4 | Profiles from YAML, fail loudly on bad file | `profiles.py`, `profiles.yaml` | `test_profiles_*`, `test_bad_profile_file_fails_loudly` |
| 5 | JSONL logger with two-layer redaction | `logs.py` | `test_redact_*`, `test_logger_writes_dated_jsonl_without_secrets` |
| 6 | Client: streaming, retry loop, backoff, Ctrl+C, fallback beta, count_tokens | `client.py` | `tests/test_client.py` (19 tests incl. parametrised status codes) |
| 7 | Session memory + versioned save/load with validation | `session.py` | `test_session_*`, `test_reset_save_load_roundtrip` |
| 8 | CLI: stop-reason table, meter, commands, budget check, /compare | `cli.py` | `tests/test_cli.py` |
| 9 | CI workflow | `.github/workflows/tests.yml` | green run on GitHub |
| 10 | Live smoke + benchmark (cache off vs on) + edge cases | `scripts/benchmark.py` | `results/*.json`, RESULTS.md |
| 11 | Docs, learnings doc, tracker | `*.md`, `.docx` | judge checklist |

## Risks and how the plan handles them
- **Retrying a stream after text is on screen would print two answers.** The client retries only before the first token.
- **Thinking blocks in history.** Current models want them passed back unchanged, so we store the full content blocks. A thinking block without a signature, which happens when a reply is cut off, would get a 400, so we drop it.
- **Prefill is gone.** The `max_tokens` continuation is a new user turn, not an assistant prefill.
- **Flaky tests from random jitter or sleeps.** Sleep, RNG and SDK are all injected, so tests run in about 3 s with no network.
