# ClaudeCLI: full project report (W01, Claude API foundations)

**This report covers** what was asked, what was built, how it was built, every file and function written, how it
was tested and measured, what went wrong, and how it was delivered. A reader should be able to follow, rebuild,
run and change the project from this document alone.

| | |
|---|---|
| Programme | 24-week "Top 1% Claude builder" course, Week 01: *The Claude API from first principles* |
| Project | **ClaudeCLI**: a production-grade terminal client for the Claude API |
| Built | 18 Dec 2026, by directing Claude Code (Opus 5.5) in VS Code; follow-ups 27 Dec 2026 |
| Repository | `github.com/sardulrai/claude-top1`, folder `w01_api_foundations/claudecli_project/` |
| Size | 2,066 lines: 1,128 Python in the package, 68 YAML, 589 tests, 279 scripts, 2 conftest |
| Status | All brief requirements met, 57/57 tests, CI green; Console cost check and judge session pending |
| Live API spend | About USD 0.124 (Rs 11.5) on 18 Dec, USD 0.0015 on 27 Dec |

---

## Contents
1. [The ask](#1-the-ask)
2. [Starting point](#2-starting-point)
3. [Method: how the work was organised](#3-method-how-the-work-was-organised)
4. [Build timeline, step by step](#4-build-timeline-step-by-step)
5. [Architecture](#5-architecture)
6. [File map](#6-file-map)
7. [Code walkthrough, module by module](#7-code-walkthrough-module-by-module)
8. [Configuration and data](#8-configuration-and-data)
9. [Traceability: requirement to code to test to evidence](#9-traceability-requirement--code--test--evidence)
10. [Tests](#10-tests)
11. [Continuous integration](#11-continuous-integration)
12. [Live verification and benchmark](#12-live-verification-and-benchmark)
13. [Problems met and how they were fixed](#13-problems-met-and-how-they-were-fixed)
14. [Design decisions](#14-design-decisions-summary)
15. [Delivery: commits, GitHub, tracker, documents](#15-delivery-commits-github-tracker-documents)
16. [How to rebuild this project from scratch](#16-how-to-rebuild-this-project-from-scratch)
17. [How to run and use it](#17-how-to-run-and-use-it)
18. [How to change common things](#18-how-to-change-common-things)
19. [Limitations and open items](#19-limitations-and-open-items)
20. [Glossary](#20-glossary)

---

## 1. The ask

### 1.1 The user's request (verbatim, 18 Dec 2026)
> "start working on this project. create a new project folder in `...\claude-top1\w01_api_foundations` with data and all
> other required materials. You already have access to my github, make sure everything is pushed/synced there as well.
> Ensure that the code is written with sufficient notes for easy rework"

Follow-up requests in the same session:
- *"copy all project related files in one folder and leave everything else as is"*. The user chose **move**, not copy (section 15.4).
- *"did you write method.md?"*. No; it was only read (section 3).
- *"help me run this step by step"*. A 10-step run guide was given; it is reproduced in section 17.
- *"which piece of code is the main part..."*. The system prompt plus the conversation history (section 7.0).
- *"build a detailed report..."*. That request produced this document.

### 1.2 The project brief (`Top1%/W01_API_Foundations/PROJECT.md`)
**Brief.** Build a minimal "Claude in the terminal": streaming chat with memory, system-prompt profiles, a live token and
INR cost meter, and correct retries. Later weeks reuse it as their base layer.

**Mandatory requirements**
1. Python package `claudecli/` with a `client.py` wrapper around the Anthropic SDK: one place for model, retries and logging.
2. Streaming output token by token; Ctrl+C cancels cleanly.
3. Multi-turn memory with `/reset`, `/save <file>`, `/load <file>`.
4. System-prompt profiles loaded from YAML (e.g. `credit-analyst`, `exec-briefer`).
5. A live meter after each turn: input/output tokens and running cost in USD and INR, from the pricing CSV.
6. Every `stop_reason` handled explicitly: `end_turn`; `max_tokens` offers to continue; `refusal` shows a message.
7. Exponential backoff with jitter on 429/529/5xx; no retry on 400/401/403.
8. Every request and response logged to `logs/YYYY-MM-DD.jsonl`, with no API key in the logs.
9. pytest tests with the API mocked; a README with a GIF or screenshot.

**Stretch goals (do at least one)**
- S1. A `--model` switch and a `/compare` command that sends the same prompt to two models side by side, with cost.
- S2. Count tokens before sending and warn above a budget.
- S3. Batch mode through the Batch API (not chosen).

**Acceptance criteria**
- A1. `python -m claudecli` works on a fresh clone with only `ANTHROPIC_API_KEY` set.
- A2. The cost meter is within 2% of Console usage for a 20-turn session.
- A3. Tests pass in CI (GitHub Actions).

**Deliverables:** code plus README, `RESULTS.md`, `DECISIONS.md`, a screenshot or GIF, and the tracker updated. The course method
(`METHOD.md`) adds `SPEC.md`, `PLAN.md`, `SESSION_LOG.md` and `WALKTHROUGH.md`.

**Data provided:** `prompts_sample.jsonl` (25 synthetic BFSI prompts) and `pricing_template.csv` (prices to fill in).

### 1.3 Standing rules from the repository's `CLAUDE.md`
| Rule | How it was honoured |
|---|---|
| One folder per week; code, tests, RESULTS, DECISIONS inside it | Everything is in `w01_api_foundations/claudecli_project/` |
| Synthetic data only | Only the course's synthetic prompts are used; no real customer data |
| Secrets stay in `.env`; never hard-code or print keys | The SDK reads the key from the environment; logs are redacted; checks print only `True/False` |
| Run with `uv run`; add dependencies with `uv add` | `uv add pyyaml`, `uv add --dev pytest-cov`; `uv.lock` committed |
| Current models; no assistant prefill | Haiku 5.5 / Sonnet 5.5 / Opus 5.5; `max_tokens` continuation uses a new user turn, not prefill |
| Every project needs a measurement in `RESULTS.md` | Benchmark numbers with confidence intervals (section 12) |
| Update the week README status line | `w01_api_foundations/README.md` and the root README table |
| Commit format `W01: <what changed>` | All 5 W01 commits follow it (section 15.1) |
| A Word document of learnings per week | `W01 - Claude API Foundations.docx` (section 15.3) |
| Update the tracker when done | `Top1%/TRACKER.xlsx` (section 15.2) |

---

## 2. Starting point

| Item | State before the build |
|---|---|
| Repository | `claude-top1` on `main`; four W00 commits; `uv` project with `anthropic`, `python-dotenv`, dev `pytest`, `ruff` |
| Week folder | `w01_api_foundations/` held only a template README plus the user's own exploration: `notes_w1.md`, `quickstart.py`, `trials.py`, `trials_websearch.py` (uncommitted) |
| Toolchain | Windows 11, `uv 0.11.8`, Python 3.14 (via uv), `anthropic` SDK **2.8.0**, git with GitHub credentials (no `gh` CLI) |
| Credentials | `.env` at repo root with `ANTHROPIC_API_KEY` and optional `ANTHROPIC_WORKSPACE_ID`, `CLAUDE_MODEL=claude-sonnet-5-5` |
| Reused pattern | W00's `hello.py`: workspace-ID header for keys that span workspaces, carried into `build_sdk_client` |

**First actions.** Claude Code read `PROJECT.md`, `README_DATA.md`, both data files, `METHOD.md`, the W00 code, the
`.gitignore` and `.env.example`, and the user's `notes_w1.md`. It then loaded the Claude API reference (skill) to confirm
current SDK usage:
- `messages.stream()` / `text_stream` / `get_final_message()`
- adaptive thinking is on by default on the 5.5 models
- prefill returns a 400 on current models
- the `stop_details` field on refusals
- the server-side refusal fallback beta
- top-level automatic `cache_control`
- the `count_tokens` endpoint

It also checked the installed SDK itself, confirming that the beta stream accepts `fallbacks` and listing the typed error classes.
A web search gave the USD to INR rate: **93.04** (FBIL reference rate, 4 Dec 2026, indicative).

---

## 3. Method: how the work was organised

The course's `METHOD.md` sets a six-step loop. Each step leaves a file. `METHOD.md` itself was **read, never written or
edited** (last modified 9 Dec 2026, before this work).

| Step | What happened here | File it left |
|---|---|---|
| 1. Specify | Goal, acceptance criteria, constraints and non-goals taken from the brief | [SPEC.md](SPEC.md) (draft; the user must rewrite it) |
| 2. Define done | Tests written for every requirement before declaring done; the API is mocked | [tests/](tests/) |
| 3. Plan | Build order, each step tied to the test that proves it | [PLAN.md](PLAN.md) |
| 4. Build | Small modules, tests run after each change, lint clean | git history (section 15.1) |
| 5. Verify | Live smoke test, scripted REPL, benchmark with baseline, edge cases, secret scan | [RESULTS.md](RESULTS.md), [results/](results/) |
| 6. Explain | Decisions with alternatives; a file-by-file walkthrough | [DECISIONS.md](DECISIONS.md), [WALKTHROUGH.md](WALKTHROUGH.md) (drafts) |
| Throughout | Log of asks, problems and fixes | [SESSION_LOG.md](SESSION_LOG.md) |

---

## 4. Build timeline, step by step

All times are IST, 18 Dec 2026 unless stated. Shell commands were run from the repo root or the project folder as shown.

| # | Step | What was done | Commands / files |
|---|---|---|---|
| 1 | Read the brief and the repo | Read PROJECT.md, data, METHOD.md, W00 code, git status, `pyproject.toml` | `git log`, `cat` |
| 2 | Confirm the SDK surface | Loaded the API reference; checked `anthropic 2.8.0` signatures (beta `stream(..., fallbacks=)`, error classes) | `uv run python -c "import inspect, anthropic ..."` |
| 3 | Exchange rate | Web search for USD to INR, December 2026; 93.04 recorded with its source | to `config.yaml` |
| 4 | Dependencies | `pyyaml` for YAML profiles and config; `pytest-cov` for coverage | `uv add pyyaml`, `uv add --dev pytest-cov` |
| 5 | Folders and data | Created `claudecli/ data/ tests/ scripts/ results/ docs/`; copied the prompts unchanged; wrote a **clean** `pricing.csv` (the template had `$` signs and stray non-ASCII bytes); wrote `data/README_DATA.md`; local `.gitignore` for `logs/`, `sessions/` | section 8 |
| 6 | Config files | `claudecli/config.yaml` (model, max_tokens, INR rate, budget, fallbacks, compare models, retry policy, continue prompt); `claudecli/profiles.yaml` (3 profiles) | section 8 |
| 7 | Support modules | `config.py`, `pricing.py`, `profiles.py`, `logs.py` | section 7 |
| 8 | Core wrapper | `client.py`: retry policy, backoff, streaming, Ctrl+C, fallbacks, count_tokens, usage parsing | section 7.5 |
| 9 | Memory | `session.py`: history, totals, versioned save/load with validation | section 7.6 |
| 10 | Front-end | `cli.py`: REPL, slash commands, meter, stop-reason table, budget check, `/compare`; `__init__.py`, `__main__.py` | section 7.7 |
| 11 | Tests | `tests/w01_fakes.py` (fake SDK), `test_client.py`, `test_cli.py`, `test_support.py`, `conftest.py` | `uv run pytest w01_api_foundations -q` gave **1 failed, 55 passed** |
| 12 | Fix the failing test | The fake SDK stored a live reference to the history list; it now deep-copies its params (section 13) | 56 passed |
| 13 | Lint | `ruff check --fix` on package and tests (import order, `collections.abc`, `datetime.UTC`, quoted annotations); 3 manual fixes | `All checks passed!` |
| 14 | Live smoke test | One-shot question on Haiku: streamed, metered (`in 225 out 402 ... $0.0002 (Rs 0.02) ... ttft 0.9s`) | `uv run python -m claudecli --model claude-haiku-5-5 --profile credit-analyst -p "..."` |
| 15 | Benchmark, run 1 (cache off) | 20-turn session, Haiku vs Sonnet compare, edge cases (09:41-09:45) | `uv run python scripts/benchmark.py` |
| 16 | Finding: no caching | 184k input tokens re-sent over 20 turns; added `auto_cache` (top-level `cache_control`) plus a test | 57 passed |
| 17 | Benchmark, run 2 (cache on) | Session only (09:45-09:47): **-54% cost** | `scripts/benchmark.py --cache on --session-only` |
| 18 | Scripted REPL demo | Piped commands through the interactive CLI; saved the transcript; removed the absolute local path (public repo) | `results/demo_transcript.txt` |
| 19 | Screenshot | Rendered the transcript to a PNG with Pillow (from a scratch script, not committed) | `docs/demo.png` |
| 20 | CI | `.github/workflows/tests.yml` at repo root | section 11 |
| 21 | Log re-pricer | `scripts/meter_from_logs.py` for the Console 2% check | section 12.4 |
| 22 | Docs | README, SPEC, PLAN, RESULTS, DECISIONS, WALKTHROUGH, SESSION_LOG; root README status line | section 15 |
| 23 | Learnings doc | `W01 - Claude API Foundations.docx` generated with python-docx | section 15.3 |
| 24 | Secrets check, commit, push | Grep for key patterns; `.coverage` added to `.gitignore`; fake test key renamed so push protection would not flag it; 2 commits; `git push` | section 15.1 |
| 25 | CI result | GitHub Actions run `50224281694`: **success** | |
| 26 | Tracker | Backup taken, then 15 tasks Done, 3 In progress, Week 1 "In progress", Skills Matrix A1 evidence link | section 15.2 |
| 27 | Folder reorganisation | `git mv` of all project files into `claudecli_project/`; paths, CI, links, `.env` lookup fixed; tests and CI green again | section 15.4 |
| 28 | 27 Dec follow-up | User ran the CLI; meter re-run; 18 Dec total corrected to USD 0.12397 in RESULTS.md | commit `bd46d27` |

---

## 5. Architecture

### 5.1 Components
```
                 +--------------------------- claudecli package ----------------------------+
 terminal  <-->  |  cli.py  (App: REPL, /commands, meter, stop-reason actions, /compare)     |
 (you>)          |     |  uses                                                               |
                 |     +--> session.py   (conversation memory, totals, /save /load)           |
                 |     +--> profiles.py  <-- profiles.yaml   (system prompts)                 |
                 |     +--> pricing.py   <-- data/pricing.csv (USD per MTok)                  |
                 |     +--> client.py    (ONLY module that calls the API)                     |
                 |              |  uses  logs.py --> logs/YYYY-MM-DD.jsonl (redacted)         |
                 |              |  uses  config.py <-- config.yaml + env + CLI flags          |
                 +--------------|-----------------------------------------------------------+
                                v
                     anthropic SDK (max_retries=0)  -->  Claude API (Messages, count_tokens)
```

### 5.2 What happens in one chat turn
```
you> question
  1  session.add_user(question)                              cli.py:176
  2  precheck_budget(): client.count_tokens(system, msgs)    cli.py:157   (free endpoint)
       above token_budget_warn? ask "Send anyway?" -> no: drop turn, stop
  3  client.stream_turn(system, session.messages, on_text)  cli.py:184 -> client.py:219
       _params(): {model, max_tokens, messages, system, cache_control}   client.py:172
       _with_retries(): loop attempts                                     client.py:193
         _open_stream(): messages.stream(...) or beta.messages.stream(..., fallbacks="default")
         for chunk in text_stream: print chunk, record TTFT
         error before first chunk -> retryable? backoff sleep, retry : raise
         error after first chunk  -> StreamBrokenError (never retried)
         Ctrl+C -> cancelled=True (stream closed)
       _finish(): stop_reason, stop_details, usage, served model, content blocks; log "response"
  4  cost = prices.cost_usd(served_model, usage); session.record(...); print meter line   cli.py:203
  5  decide_stop_action(result)                                          cli.py:60
       keep_reply  -> session.add_assistant(content blocks)  else drop the user turn
       offer_continue (max_tokens) -> "Continue the reply? [y/N]" -> y: loop with continue_prompt
```

### 5.3 What shapes Claude's answers
No training happens. Each request carries:
1. **The system prompt.** It comes from [profiles.yaml](claudecli/profiles.yaml) and sets role, tone and rules.
2. **The whole conversation so far.** It comes from [session.py](claudecli/session.py). The API is stateless, so it is re-sent every turn.

These two are combined in `client._params` ([client.py:172](claudecli/client.py#L172)). Everything else in the package
is reliability and measurement plumbing.

---

## 6. File map

Path root: `w01_api_foundations/claudecli_project/`. Line counts are for the version at commit `bd46d27`.

| Path | Lines | Purpose |
|---|---|---|
| `claudecli/__init__.py` | 13 | Package docstring with the module reading order; `__version__ = "0.1.0"` |
| `claudecli/__main__.py` | 7 | Makes `python -m claudecli` run `cli.main()` |
| `claudecli/config.py` | 107 | Paths; `RetrySettings`, `Settings`; `load_env()`; `load_settings()` (flag > env > YAML) |
| `claudecli/config.yaml` | 39 | Checked-in runtime defaults (section 8.1) |
| `claudecli/profiles.yaml` | 29 | System-prompt profiles: `default`, `credit-analyst`, `exec-briefer` |
| `claudecli/profiles.py` | 41 | `Profile` dataclass; `load_profiles()` with validation |
| `claudecli/pricing.py` | 110 | `ModelPrice`, `Usage`, `_money()` parser, `PriceTable` with `cost_usd()` |
| `claudecli/logs.py` | 58 | `redact()`; `RequestLogger` writing daily JSONL |
| `claudecli/client.py` | 307 | `TurnResult`, `StreamBrokenError`, retry policy, `ClaudeClient` (the SDK wrapper) |
| `claudecli/session.py` | 109 | `Totals`, `Session` (memory, totals, save/load) |
| `claudecli/cli.py` | 376 | `StopAction`, `decide_stop_action`, `friendly_error`, `App`, `parse_args`, `main` |
| `conftest.py` | 2 | Puts the project folder on `sys.path` for pytest |
| `tests/w01_fakes.py` | 136 | Fake SDK, replies, errors, in-memory logger, settings factory |
| `tests/test_client.py` | 177 | 22 test cases for `client.py` |
| `tests/test_cli.py` | 161 | 20 test cases for `cli.py` |
| `tests/test_support.py` | 115 | 15 test cases for pricing, logs, profiles, session, config |
| `scripts/benchmark.py` | 230 | Live benchmark: session, compare, edge cases, JSON output |
| `scripts/meter_from_logs.py` | 49 | Re-prices a day's log per model for the Console check |
| `data/prompts_sample.jsonl` | 25 rows | Synthetic BFSI prompts (from the course, unchanged) |
| `data/pricing.csv` | 7 rows | Prices per model per MTok, with `last_checked` |
| `data/README_DATA.md` | - | Data provenance and rules |
| `results/benchmark_cache-off_2026-12-18.json` | - | Run 1: session (cache off), compare, edge cases, per-turn rows |
| `results/benchmark_session_cache-on_2026-12-18.json` | - | Run 2: session with caching on |
| `results/demo_transcript.txt` | - | Scripted REPL transcript |
| `docs/demo.png` | - | Screenshot used in the README |
| `.gitignore` | 2 | `sessions/`, `logs/` (runtime output, never committed) |
| `README.md` | - | Project README: problem, approach, run, results, limitations |
| `SPEC.md`, `PLAN.md`, `SESSION_LOG.md`, `RESULTS.md`, `DECISIONS.md`, `WALKTHROUGH.md` | - | Method files (section 3) |
| `W01 - Claude API Foundations.docx` | - | Learnings document |
| `PROJECT_REPORT.md` | - | This document |
| *Outside the folder:* `../README.md` | - | Week page with status line and link here |
| *Outside:* `../notes_w1.md`, `../quickstart.py`, `../trials*.py` | - | The user's own exploration, untouched |
| *Repo root:* `.github/workflows/tests.yml` | 21 | CI |
| *Repo root:* `pyproject.toml`, `uv.lock` | - | Dependencies (`pyyaml` and `pytest-cov` added) |

---

## 7. Code walkthrough, module by module

Every module starts with a docstring that explains its role and how to change it. Below are each module's public
pieces, with line numbers, and the reasoning behind the important lines.

### 7.0 The "main part" in one sentence
`cli.App.chat` ([cli.py:173](claudecli/cli.py#L173)) runs one turn. `client.ClaudeClient.stream_turn`
([client.py:219](claudecli/client.py#L219)) is the only code that talks to Claude. What Claude is told comes from
`profiles.yaml` (the system prompt) and `session.messages` (the conversation).

### 7.1 `config.py`: settings
| Name | Line | What it does |
|---|---|---|
| `PACKAGE_DIR`, `WEEK_DIR`, `CONFIG_PATH`, `PROFILES_PATH`, `PRICING_PATH`, `LOG_DIR`, `SESSIONS_DIR` | 26-32 | Paths resolved from the file's own location, so the CLI works from any working directory. `WEEK_DIR` is the project root |
| `RetrySettings` | 36 | Frozen dataclass: `max_attempts=5`, `base_delay_s=1.0`, `max_delay_s=30.0` |
| `Settings` | 45 | Frozen dataclass holding every runtime setting (model, max_tokens, usd_inr, budget, fallbacks, compare models, continue prompt, retry, workspace_id, auto_cache) |
| `_read_yaml` | 61 | `yaml.safe_load` (never `yaml.load`, which can run code) |
| `load_env` | 66 | Loads `.env` with `override=False` (a real environment variable wins). Search order: from the current folder upwards, then from the project folder upwards. Missing `.env` is fine (fresh clone) |
| `load_settings` | 77 | Model precedence `--model` > `CLAUDE_MODEL` > `config.yaml`. `USD_INR` env can override the rate. Validates that `compare_models` has exactly 2 entries |

**Why the API key is not a setting:** the SDK reads `ANTHROPIC_API_KEY` itself, so the key never passes through
project code and can never be logged by it.

### 7.2 `pricing.py`: tokens to money
| Name | Line | What it does |
|---|---|---|
| `PER_MTOK` | 23 | 1,000,000 (prices are per million tokens) |
| `ModelPrice` | 27 | input / output / cache_write / cache_read prices plus `last_checked` |
| `Usage` | 37 | Four token counts. `__add__` sums turns. `from_sdk()` (54) reads an SDK usage object and treats `None` cache fields as 0 |
| `_money` | 63 | Strips everything except digits and dots, so `$2.50`, `0.10` and `$0.10` followed by a stray byte all parse |
| `PriceTable.from_csv` | 79 | Loads `data/pricing.csv` into a dict keyed by model id |
| `PriceTable.cost_usd` | 100 | `(in*p_in + out*p_out + cache_w*p_w + cache_r*p_r) / 1e6`. Returns **`None`** for an unknown model, so the meter shows `n/a`, never a misleading `$0` |

Thinking tokens are already counted inside `output_tokens` and billed at the output price; no separate handling is needed.

### 7.3 `profiles.py` + `profiles.yaml`: system prompts
- `Profile(name, description, system)` (line 18).
- `load_profiles()` (line 24) fails loudly (`ValueError`) if the file is empty, a profile is not a mapping, or `system`
  is empty. A silently empty system prompt would change behaviour without warning.
- Profiles: `default` (plain assistant), `credit-analyst` (Indian NBFC credit analyst; Rs/lakh/crore; RBI terms; show
  formulas; separate facts from assumptions; end with "What I would check next"; synthetic cases only), and
  `exec-briefer` (answer first, respect word limits, plain language, name risks).

### 7.4 `logs.py`: JSONL log with redaction
| Name | Line | What it does |
|---|---|---|
| `SECRET_KEYS` | 21 | Dict keys whose values are always replaced: `api_key`, `apikey`, `x-api-key`, `authorization`, `anthropic_api_key`, `auth_token` |
| `KEY_PATTERN` | 22 | Regex `sk-ant-[A-Za-z0-9_\-]+`: any Anthropic-style key inside any string |
| `redact` | 26 | Recursive over dicts and lists; returns a cleaned copy |
| `RequestLogger.path_for_today` | 48 | `logs/YYYY-MM-DD.jsonl` (local date) |
| `RequestLogger.log` | 51 | Adds a UTC timestamp and event name, redacts, writes one JSON line (UTF-8) |

Events written by the client: `request` (full params), `response` (models, request_id, stop_reason, stop_details, usage,
latency, TTFT, text), `retry`, `error`, `cancelled`, `count_tokens`.

### 7.5 `client.py`: the only module that calls the API
**Module-level policy**
| Name | Line | What it does |
|---|---|---|
| `RETRYABLE_STATUS` | 42 | `{408, 409, 429, 529}`; any status >= 500 is retried too |
| `FALLBACK_BETA` | 43 | `"server-side-fallback-2026-07-01"` |
| `TurnResult` | 50 | Everything the CLI needs after a request: `text`, `content` (blocks for history), `stop_reason`, `stop_details`, `usage`, `requested_model`, `served_model`, `request_id`, `latency_s`, `ttft_s`, `attempts`, `cancelled` |
| `StreamBrokenError` | 67 | Raised when the stream fails *after* text was shown; carries `partial_text` and `cause` |
| `status_of` | 79 | Reads `status_code` from an error, if it has one |
| `is_retryable` | 83 | `APIConnectionError` (includes timeouts) gives True; `APIStatusError` gives True if the status is in `RETRYABLE_STATUS` or >= 500; anything else gives False |
| `retry_after_seconds` | 93 | Parses the `retry-after` response header, if present |
| `backoff_delay` | 105 | **Full jitter:** `uniform(0, min(cap, base*2**attempt))`, floored at `min(retry_after, cap)` |
| `history_blocks` | 120 | Converts SDK blocks to dicts. Keeps thinking and fallback blocks (current models expect thinking blocks back unchanged); drops a thinking block with **no signature** (cut off by max_tokens), which the API would reject |
| `visible_text` | 135 | Joins only `text` blocks |
| `build_sdk_client` | 139 | `anthropic.Anthropic(max_retries=0, default_headers={"anthropic-workspace-id": ...})`. SDK retries are off because the project owns retries |

**`ClaudeClient`** (line 149). The constructor takes injectable `sdk`, `sleep`, `rng` and `clock`, so tests run offline and
deterministically.

| Method | Line | What it does |
|---|---|---|
| `_uses_fallback` | 169 | True if fallbacks are enabled and the model is in `fallback_models` |
| `_params` | 172 | Builds `{model, max_tokens, messages, system?, cache_control?}`. This is the exact request Claude receives |
| `_open_stream` | 183 | `sdk.messages.stream(**params)`, or for fallback models `sdk.beta.messages.stream(**params, betas=[FALLBACK_BETA], fallbacks="default")` |
| `_with_retries` | 193 | The retry loop (below) |
| `stream_turn` | 219 | Streams one turn into `on_text` (below) |
| `complete` | 265 | `stream_turn` with a no-op printer (used by `/compare` and the benchmark; still streams on the wire) |
| `count_tokens` | 271 | `sdk.messages.count_tokens(model, messages, system)`, wrapped in the same retry loop, then logged |
| `_finish` | 287 | Fills `TurnResult` from the final message and writes the `response` log line |

The retry loop ([client.py:193-215](claudecli/client.py#L193-L215)):
```python
for attempt in range(1, max_attempts + 1):
    try:
        result = call(attempt); result.attempts = attempt; return result
    except StreamBrokenError:
        raise                                    # text already shown - never retry
    except anthropic.APIError as exc:
        retry = is_retryable(exc) and attempt < max_attempts
        self.logger.log("retry" if retry else "error", ...)
        if not retry:
            raise
        self._sleep(backoff_delay(attempt - 1, base, cap, self._rng, retry_after_seconds(exc)))
```

Streaming one attempt ([client.py:236-261](claudecli/client.py#L236-L261)):
```python
with self._open_stream(params) as stream:          # leaving the block closes the HTTP stream
    for chunk in stream.text_stream:
        if result.ttft_s is None: result.ttft_s = self._clock() - start
        parts.append(chunk); on_text(chunk)        # token-by-token to the terminal
    final = stream.get_final_message()
except KeyboardInterrupt:                          # Ctrl+C
    result.cancelled = True; ...; return result
except anthropic.APIError as exc:
    if parts: raise StreamBrokenError(...)          # failure after text: never retry
    raise                                           # nothing shown yet: the retry loop decides
```
*What breaks if the `if parts:` check is removed?* A 529 mid-reply would be retried, and the user would see half of one answer followed by a full second one.

### 7.6 `session.py`: memory and totals
| Name | Line | What it does |
|---|---|---|
| `FORMAT` | 22 | `"claudecli-session/1"`, a version tag in every saved file |
| `Totals` | 26 | `usage`, `cost_usd`, `turns`, `unpriced_turns` |
| `Session.add_user` / `add_assistant` | 42 / 45 | Append `{"role", "content"}`; the assistant turn stores full content blocks |
| `drop_last_user_turn` | 49 | Removes a trailing user turn after a cancel, error, refusal or empty reply, so history keeps alternating user/assistant |
| `reset` | 54 | Clears messages and **keeps** cost totals (money spent stays spent) |
| `record` | 58 | Adds usage and cost; counts unpriced turns |
| `resolve` | 69 | A bare name such as `demo` becomes `sessions/demo.json`; a full path is used as given |
| `save` | 78 | Writes JSON `{format, model, profile, messages, totals}` |
| `load` | 92 | Checks the format tag and validates user/assistant alternation before trusting the file |

### 7.7 `cli.py`: the REPL
| Name | Line | What it does |
|---|---|---|
| `HELP` | 36 | The `/help` text |
| `StopAction` | 54 | `keep_reply`, `offer_continue`, `message` |
| `decide_stop_action` | 60 | Pure function mapping every stop reason (table below) |
| `friendly_error` | 82 | One-line actionable messages for 401/403/404/429/400/other status codes/network errors |
| `App.__init__` | 104 | Holds settings, client, prices, profiles and session; I/O goes through `out`/`ask` (injectable for tests) |
| `App.system` | 131 | The active profile's system prompt |
| `App.inr` | 134 | USD times `usd_inr` |
| `App.meter_line` | 137 | `[model | in N out N | cache w N r N | turn $x (Rs y) | session $x (Rs y) | secs, ttft | stop_reason]`; flags when a fallback model served the turn |
| `App.confirm` | 149 | y/N prompt; EOF or Ctrl+C counts as "no" |
| `App.precheck_budget` | 157 | Stretch S2: `count_tokens`; above the budget it asks before sending (with an estimated input cost). A failed count never blocks sending |
| `App.chat` | 173 | The per-turn flow in section 5.2, including the `max_tokens` "continue" loop |
| `App.compare` | 221 | Stretch S1: two models in a `ThreadPoolExecutor`, current profile, no memory change; prints both answers plus a table (in, out, USD, INR, secs, stop); adds the cost to session totals |
| `App.handle_command` | 257 | `/quit /help /reset /save /load /profiles /profile /model /compare /cost`; unknown commands get a hint |
| `App.run` | 325 | Banner, then loop on `you>`; Ctrl+C or Ctrl+D at the prompt exits |
| `parse_args` | 347 | `--model`, `--profile`, `--max-tokens`, `--no-precount`, `-p/--prompt` (one-shot) |
| `main` | 357 | UTF-8 stdout (for the rupee sign on Windows), `load_env`, `load_settings`, builds the client (a clear message if there are no credentials), runs one-shot or the REPL |

**Stop-reason table** (`decide_stop_action`):

| stop_reason | keep reply? | offer continue? | message |
|---|---|---|---|
| `end_turn` | yes | no | none |
| `max_tokens` | yes (partial) | **yes** | "Reply hit the max_tokens limit..." |
| `stop_sequence` | yes | no | "Stopped at a stop sequence." |
| `refusal` | **no** (turn dropped) | no | "Claude declined this request (category: X)..." |
| `pause_turn` | yes | no | send any message to carry on |
| `tool_use` | yes | no | "ClaudeCLI defines no tools" |
| anything else | yes | no | "Unexpected stop_reason ..." |

**Continue after `max_tokens`:** the partial reply stays in history, then `continue_prompt` is sent as a **new user
turn**. Prefill is not used because current models reject it.

---

## 8. Configuration and data

### 8.1 `claudecli/config.yaml`
| Key | Value | Meaning |
|---|---|---|
| `default_model` | `claude-sonnet-5-5` | Used when there is no `--model` flag and no `CLAUDE_MODEL` env var |
| `max_tokens` | 16000 | Output cap per turn; safe because we always stream; thinking counts toward it |
| `usd_inr` / `usd_inr_source` | 93.04 / FBIL 4 Dec 2026 | Meter conversion and where it came from |
| `precount_tokens` / `token_budget_warn` | true / 30000 | Stretch S2 |
| `auto_cache` | true | Top-level `cache_control: {type: ephemeral}` |
| `refusal_fallbacks` / `fallback_models` | true / opus-5-5, sonnet-5-5, fable-5-2 | Server-side refusal fallback beta |
| `compare_models` | haiku-5-5, sonnet-5-5 | `/compare` pair |
| `retry` | 5 attempts, base 1.0 s, cap 30 s | Backoff policy |
| `continue_prompt` | "Your previous reply was cut off..." | Sent when the user accepts "continue" |

### 8.2 `data/pricing.csv` (USD per million tokens, checked 13 Nov 2026)
| model_id | input | output | cache write 5m | cache read |
|---|---|---|---|---|
| claude-haiku-5-5 | 0.10 | 0.50 | 0.125 | 0.01 |
| claude-sonnet-5-5 | 2.00 | 10.00 | 2.50 | 0.10 |
| claude-opus-5-5 | 4.00 | 20.00 | 5.00 | 0.20 |
| claude-fable-5-2 | 8.00 | 40.00 | 10.00 | 0.20 |
| claude-opus-5, claude-opus-4-8, claude-sonnet-5 | 5 / 5 / 2 | 25 / 25 / 10 | ratio-derived | ratio-derived |

The last three are fallback-only rows, derived with the standard ratios (cache write 1.25x, cache read 0.1x).
`README_DATA.md` flags them to be checked before relying on them.

### 8.3 `data/prompts_sample.jsonl`
25 rows of `{id, profile, prompt}` (P01-P25), split between `credit-analyst` and `exec-briefer`. They are **test inputs**
used by the benchmark, not knowledge given to Claude.

---

## 9. Traceability: requirement to code to test to evidence

| Req | Requirement | Code | Tests | Live evidence |
|---|---|---|---|---|
| R1 | `claudecli/` + `client.py` wrapper | `client.ClaudeClient` | all of `test_client.py` | only module importing the SDK for calls |
| R2 | Streaming; clean Ctrl+C | `stream_turn`, `KeyboardInterrupt` branch; `App.chat` drops the turn | `test_streams_token_by_token_and_reads_usage`, `test_ctrl_c_cancels_cleanly_and_closes_stream`, `test_cancel_and_error_leave_history_unchanged` | control returned 0.11 s after the interrupt |
| R3 | Memory, /reset /save /load | `session.py`; `handle_command` | `test_multi_turn_memory_sends_full_history`, `test_reset_save_load_roundtrip`, `test_session_*` | demo transcript |
| R4 | YAML profiles | `profiles.yaml`, `load_profiles`, `/profile` | `test_profiles_load_required_ones`, `test_bad_profile_file_fails_loudly`, `test_system_prompt_comes_from_profile`, `test_model_and_profile_switch` | demo transcript |
| R5 | Meter USD + INR | `pricing.py`, `App.meter_line`, `/cost` | `test_cost_formula_matches_hand_calculation`, `test_meter_shows_usd_and_inr`, `test_unknown_model_cost_is_none_not_zero` | meter on every turn |
| R6 | Every stop_reason | `decide_stop_action`, continue loop in `chat` | `test_every_stop_reason_has_an_explicit_action` (7 cases), `test_refusal_message_*`, `test_max_tokens_*` (2) | max_tokens at 80 tokens, then continue ended with end_turn |
| R7 | Backoff + jitter; no retry on 4xx | `is_retryable`, `backoff_delay`, `_with_retries` | `test_retryable_errors_are_retried_then_succeed` (5), `test_client_errors_are_never_retried` (4), `test_gives_up_after_max_attempts`, `test_failure_after_text_is_not_retried`, `test_backoff_*` (2), `test_retry_after_header_used_in_loop`, `test_is_retryable_table` | 401 and 404: 0 retries, 0.6 s |
| R8 | JSONL logs, no key | `logs.py`, `client` log calls | `test_redact_removes_keys_and_key_like_strings`, `test_logger_writes_dated_jsonl_without_secrets` | 93 lines scanned: 0 `sk-ant-` strings |
| R9 | Mocked pytest + README screenshot | `tests/`, `w01_fakes.py`; `docs/demo.png` | 57 tests | README |
| S1 | `--model` + `/compare` | `parse_args`, `/model`, `App.compare` | `test_compare_runs_two_models_without_touching_memory`, `test_model_and_profile_switch` | Haiku vs Sonnet table |
| S2 | Pre-count + budget warning | `App.precheck_budget`, `client.count_tokens` | `test_budget_warning_can_block_send`, `test_budget_under_limit_sends_without_asking`, `test_count_tokens` | 0.0% count error on 20/20 turns |
| A1 | Fresh clone, key only | `load_env` (optional `.env`), defaults in YAML, paths from `__file__` | `test_model_precedence_flag_over_env_over_yaml` | `-p` smoke test; run from another cwd |
| A2 | Meter within 2% of Console | `pricing.py`; `scripts/meter_from_logs.py` | cost formula test | **pending:** meter USD 0.12397 for 18 Dec |
| A3 | Tests pass in CI | `.github/workflows/tests.yml` | - | runs `50224281694` and the one for `cc91230`: success |
| extra | Prompt caching | `_params` `cache_control` | `test_auto_cache_adds_top_level_cache_control` | -54% session cost |
| extra | Refusal fallback | `_open_stream`, `served_model` pricing | `test_fallback_beta_only_for_listed_models`, `test_served_model_recorded_when_fallback_runs` | Sonnet ran via beta; no refusals occurred |

---

## 10. Tests

**Run:** `uv run pytest -q` from the project folder, or `uv run pytest w01_api_foundations/claudecli_project -q` from the repo root.
Result: **57 passed in about 3 s**, offline, no API key. Coverage on the first run: client.py 97%, overall package 84%.

### 10.1 How the API is mocked ([tests/w01_fakes.py](tests/w01_fakes.py))
- `FakeSDK` exposes `messages.stream`, `beta.messages.stream` and `messages.count_tokens`. Each call takes the next
  item from a script: a `FakeReply` (success) or an exception, which is raised when the stream opens, i.e. before any text.
- `FakeReply` sets chunks, stop_reason, model, usage, stop_details and extra blocks. `fail_after=N` raises an API error
  after N chunks (mid-stream failure); `interrupt_after=N` raises `KeyboardInterrupt` (simulated Ctrl+C).
- `FakeStream.__exit__` records `closed=True`, so tests can prove the HTTP stream is released.
- `status_error(cls, code, headers)` builds a real SDK error object (e.g. `RateLimitError` 429) without HTTP.
- `MemoryLogger` collects log events in a list. `make_settings()` builds `Settings` with test values (retry: 4 attempts,
  base 1 s, cap 8 s).
- The client receives `sleep=list.append` (records delays instead of sleeping) and `rng=random.Random(0)`, so runs are deterministic.
- Calls are **deep-copied** when recorded, matching the real SDK, which serialises params at call time (section 13).

### 10.2 All 57 test cases
**`test_client.py` (22)**
| Test | Proves |
|---|---|
| `test_streams_token_by_token_and_reads_usage` | chunks delivered one by one; text, usage and stop_reason read; system sent; stream closed |
| `test_thinking_blocks_kept_unsigned_ones_dropped` | signed thinking blocks kept for history; unsigned ones dropped |
| `test_ctrl_c_cancels_cleanly_and_closes_stream` | Ctrl+C gives cancelled=True, partial text, stream closed, `cancelled` logged |
| `test_retryable_errors_are_retried_then_succeed` x5 | 429, 500, 529, 503 and a network error: retried twice, then success; 2 sleeps; 2 `retry` logs |
| `test_client_errors_are_never_retried` x4 | 400, 401, 403, 404: one call, no sleep, `error` logged |
| `test_gives_up_after_max_attempts` | 4 attempts, 3 sleeps, then the error is raised |
| `test_failure_after_text_is_not_retried` | mid-stream 529 gives `StreamBrokenError` with the partial text; no retry |
| `test_is_retryable_table` | 408 and 502 retryable; 413 and non-API errors not |
| `test_backoff_is_exponential_jittered_and_capped` | 1,600 samples within `[0, min(cap, 2^n)]`, actually random, never above the cap |
| `test_backoff_respects_retry_after_header` | delay >= retry-after; capped at max_delay |
| `test_retry_after_header_used_in_loop` | a real 429 with `retry-after: 3` sleeps >= 3 s |
| `test_fallback_beta_only_for_listed_models` | Sonnet goes through beta with `fallbacks="default"`; Haiku does not |
| `test_served_model_recorded_when_fallback_runs` | requested vs served model both captured |
| `test_count_tokens` | returns the count and passes the system prompt |
| `test_auto_cache_adds_top_level_cache_control` | `cache_control` present only when enabled |

**`test_cli.py` (20)**
| Test | Proves |
|---|---|
| `test_every_stop_reason_has_an_explicit_action` x7 | the table in section 7.7 |
| `test_refusal_message_names_category_and_turn_is_dropped` | message includes the category; history empty; still metered |
| `test_max_tokens_offers_continue_and_sends_continue_prompt` | "y" gives user/assistant/user(continue)/assistant |
| `test_max_tokens_declined_keeps_partial` | "n" keeps the partial reply; no second call |
| `test_multi_turn_memory_sends_full_history` | turn 2 sends Q1, A1, Q2 |
| `test_cancel_and_error_leave_history_unchanged` | Ctrl+C and 401 both leave history empty; messages shown |
| `test_system_prompt_comes_from_profile` | credit-analyst text is sent |
| `test_meter_shows_usd_and_inr` | 1M Haiku input tokens show `turn $0.1000 (Rs 9.30)` |
| `test_budget_warning_can_block_send` | above budget, "n": nothing sent |
| `test_budget_under_limit_sends_without_asking` | below budget: sent, no prompt |
| `test_reset_save_load_roundtrip` | save, reset, load restores history and profile |
| `test_model_and_profile_switch` | `/model` and `/profile` change the request; a bad profile gives a hint |
| `test_compare_runs_two_models_without_touching_memory` | both models called; memory untouched; 2 turns metered |
| `test_quit_returns_false` | `/quit` ends; `/help` continues |

**`test_support.py` (15)**
| Test | Proves |
|---|---|
| `test_pricing_csv_has_current_models` | Haiku/Sonnet/Opus 5.5 rows present |
| `test_cost_formula_matches_hand_calculation` | all four token types priced correctly |
| `test_unknown_model_cost_is_none_not_zero` | `None`, not 0 |
| `test_money_parser_tolerates_template_format` x4 | `$2.50`, `0.10`, `$0.10` plus a stray byte, ` 4 ` |
| `test_usage_adds_and_reads_none_as_zero` | `None` cache fields read as 0; addition works |
| `test_redact_removes_keys_and_key_like_strings` | header keys and in-text keys removed |
| `test_logger_writes_dated_jsonl_without_secrets` | one dated file; a key from env and messages never written |
| `test_profiles_load_required_ones` | 3 profiles, all non-empty |
| `test_bad_profile_file_fails_loudly` | missing `system` raises `ValueError` |
| `test_session_load_rejects_broken_alternation` | bad file rejected |
| `test_session_save_keeps_totals` | totals survive save/load |
| `test_model_precedence_flag_over_env_over_yaml` | YAML < env < flag |

---

## 11. Continuous integration
File: `.github/workflows/tests.yml` (repo root). It triggers on every push and pull request, on `ubuntu-latest`.
1. `actions/checkout@v4`
2. `astral-sh/setup-uv@v5` (with cache)
3. `uv sync --locked`: installs exactly what `uv.lock` pins
4. `uv run ruff check w01_api_foundations/claudecli_project`
5. `uv run pytest w01_api_foundations/claudecli_project -q`

No API key is needed in CI because the API is mocked. Results: run `50224281694` (commit `f8540d9`) succeeded, and so did the run
for `cc91230` after the folder move.

---

## 12. Live verification and benchmark

### 12.1 How it was measured ([scripts/benchmark.py](scripts/benchmark.py))
- **A. Session:** prompts P01-P20 sent as **one** 20-turn conversation on Haiku 5.5, credit-analyst profile,
  `max_tokens=1024` (a deliberately low cap, to keep the cost small). Before each turn, `count_tokens` is called and compared
  with the billed input (fresh + cache write + cache read).
- **B. Compare:** the first 5 exec-briefer prompts on Haiku 5.5 and Sonnet 5.5 (`max_tokens=4000`).
- **C. Edge cases:**
  - unknown model (expects 404)
  - an obviously fake key (expects 401, with the retry count read from the log)
  - `max_tokens=80`, then a continue turn
  - Ctrl+C simulated after 5 chunks
  - a scan of the day's log for the real key and for `sk-ant-` strings
- **Statistics:** mean with a 95% bootstrap CI (2,000 resamples, `random.Random(0)`), plus p50/p90.
- **Output:** `results/benchmark_[session_]cache-<on|off>_<date>.json` (summary, per-turn rows, compare rows).
- **Runs:** run 1 `--cache off` (all parts); run 2 `--cache on --session-only`.

### 12.2 Results
| 20-turn session (Haiku 5.5) | Cache off | Cache on | Change |
|---|---|---|---|
| Fresh input tokens | 184,335 | 365 | |
| Cache write / read | 0 / 0 | 17,746 / 164,298 | |
| Output tokens | 18,290 | 17,674 | |
| **Cost** | **USD 0.0276 (Rs 2.57)** | **USD 0.0127 (Rs 1.18)** | **-54%** |
| Latency mean (95% CI) | 5.9 s (5.3-6.4) | 5.4 s (4.7-6.0) | overlapping CIs: no significant change |
| Latency p50 / p90 | 6.4 / 6.9 s | 6.3 / 6.6 s | |
| TTFT p50 / p90 | 3.1 / 5.0 s | 2.8 / 5.7 s | |
| Turns ending at max_tokens | 15/20 | 13/20 | thinking uses the cap |
| Pre-count error | 0.0% (20/20) | 0.0% (20/20) | |
| Retries | 0 | 0 | |

| /compare (5 exec prompts) | Haiku 5.5 | Sonnet 5.5 |
|---|---|---|
| Total cost | USD 0.0036 | USD 0.0791 (22x) |
| Mean output tokens / words | 1,411 / 268 | 1,550 / 280 |
| Mean latency | 7.2 s | 11.9 s |
| Fallbacks served | 0 | 0 |

| Edge case | Result |
|---|---|
| Unknown model | 404 `NotFoundError` in 0.6 s, 1 attempt |
| Invalid key | 401 `AuthenticationError`, 0 retries |
| max_tokens then continue | stopped at 80 tokens, then continued and ended with `end_turn` (563 tokens) |
| Ctrl+C | cancelled after 5 chunks; control back in 0.113 s |
| Log scan | 93 lines; real key found: **no**; `sk-ant-` strings: **0** |

### 12.3 Other live checks
- **One-shot smoke test:** Haiku, credit-analyst, a FOIR question. It streamed the answer with the formula and a worked example; the meter showed `$0.0002`.
- **Scripted REPL:** `/profiles`, `/profile`, two remembered turns, `/save demo`, `/reset`, `/load demo`, `/cost`, an unknown
  `/model` (warning: not priced), `/model` back, `/quit`. The transcript and screenshot are in `results/` and `docs/`.
- **After the folder move:** `--help` works; `.env` is found from the project folder and from an unrelated working directory.

### 12.4 Cost meter vs Console (acceptance A2)
`scripts/meter_from_logs.py <date>` re-prices every `response` event in that day's log, per served model.
18 Dec: Haiku 51 calls **USD 0.04484**, Sonnet 5 calls **USD 0.07913**, total **USD 0.12397**.
**Pending:** compare with the Console for 18 Dec (UTC, same workspace), then record `|meter - console| / console` in RESULTS.md.
Any other traffic on the key that day has to be subtracted first.

---

## 13. Problems met and how they were fixed
| # | Problem | Cause | Fix |
|---|---|---|---|
| 1 | Course `pricing_template.csv` would not parse | `$` signs and stray non-ASCII bytes in numbers | Clean `data/pricing.csv`; `_money()` tolerates the original format (tested) |
| 2 | `test_multi_turn_memory_sends_full_history` failed (1 of 56) | The fake SDK stored a *reference* to the live history list, so later appends showed up in "turn 2" | The fake deep-copies params, like the real SDK serialising at call time |
| 3 | 20 lint findings | Style (imports, `typing.Callable`, quoted annotations, `timezone.utc`) | `ruff --fix` plus 3 manual edits; the user's own trial scripts were left untouched |
| 4 | 13-15 of 20 turns hit `max_tokens` at 1,024 | Haiku 5.5's adaptive thinking spends output tokens before the visible answer (~270 words but ~1,400 output tokens) | Kept the 16,000 default; the low cap was benchmark-only; recorded as a learning |
| 5 | Cost grew fast in long chats | No caching, so the full history was billed at the full input price every turn | `auto_cache` added (-54%), measured against the baseline |
| 6 | Demo transcript leaked the local Windows path and user name | `/save` prints the absolute path | Path stripped before committing (public repo) |
| 7 | Push-protection risk | A fake key in the benchmark used the `sk-ant-` prefix | Renamed to `invalid-test-key-not-real` |
| 8 | `.coverage` would be committed | Not ignored | Added `.coverage` and `coverage.xml` to the root `.gitignore` |
| 9 | User typed a shell command at the `you>` prompt | Confusion between the chat prompt and PowerShell | Explained: `/quit` first, then run commands at `PS C:\...>` |
| 10 | RESULTS.md 18 Dec total was slightly low | Counted before the last logged Haiku call | Corrected to USD 0.12397 (commit `bd46d27`) |

---

## 14. Design decisions (summary)
Full reasoning and alternatives are in [DECISIONS.md](DECISIONS.md).
1. **We own retries** (`max_retries=0` on the SDK): one visible, logged, testable policy, and no stacked retries.
2. **Full-jitter backoff** honouring `retry-after` as a floor, capped at `max_delay_s`.
3. **History keeps full content blocks** (thinking and fallback blocks), dropping only unsigned thinking blocks.
4. **The continue after `max_tokens` is a new user turn**, because prefill returns a 400 on current models.
5. **Prices in CSV, INR rate in YAML, each turn priced by the served model**; unknown models show `n/a`.
6. **Automatic prompt caching on by default**: -54% measured, no significant latency change.
7. **Retry only before the first token**, so the user never sees two different answers.
8. **Everything injectable** (SDK, sleep, RNG, clock, I/O), so the 57 tests run offline in about 3 s.

---

## 15. Delivery: commits, GitHub, tracker, documents

### 15.1 Git history (branch `main`, pushed to `origin`)
| Commit | Date | Message | Content |
|---|---|---|---|
| `96cdacf` | 18 Dec | W01: sync week notes and API exploration scripts | user's `CLAUDE.md` and W00 notes edits, `basic_workflows.py`, `notes_w1.md`, `quickstart.py`, `trials*.py` |
| `f8540d9` | 18 Dec | W01: ClaudeCLI - streaming client with memory, profiles, cost meter, retries, logs | package, tests, scripts, data, results, docs, CI, deps, all method files, docx, root README |
| `cc91230` | 18 Dec | W01: move ClaudeCLI project into w01_api_foundations/claudecli_project | `git mv` of all project files; week README; CI and path fixes |
| `bd46d27` | 27 Dec | W01: correct 18 Dec meter total in RESULTS.md | one number fix |

All commits end with `Co-Authored-By: Claude Opus 5.5`. Before each commit: a secret scan by grep, tests run, and lint run.

### 15.2 Tracker (`Top1%/TRACKER.xlsx`)
A backup was taken first (a scratch copy). Updated with openpyxl. The workbook has no charts, so nothing was lost.
- **Tasks sheet, Done (18 Dec, with evidence and a GitHub link):** W01-01, 04, 05, 07-16, 18, 19.
- **In progress:** W01-02 (cheat sheet), W01-17 (Console 2% check), W01-26 (method files to rewrite in own words).
- **Weekly Plan:** Week 1 is "In progress", with a note.
- **Skills Matrix A1:** evidence link to RESULTS.md.
- After the folder move, 19 links were rewritten to the `claudecli_project` path.

### 15.3 Learnings document
`W01 - Claude API Foundations.docx`, titled "W01: The Claude API from first principles - Messages API, streaming, memory,
cost, retries and stop reasons". Sections:
1. executive summary
2. Messages API fundamentals
3. streaming and cancellation
4. stop-reason table
5. errors and retries
6. money, tokens and caching (price table)
7. production hygiene
8. what failed and what changed
9. open items

The filename uses " - " because Windows filenames cannot contain ":".

### 15.4 Folder reorganisation
At the user's request, all project files were **moved** (with `git mv`, so history is kept) into `claudecli_project/`.
The user's own files stayed in `w01_api_foundations/`. Follow-up edits:
- `config.py` path comments; the `.env` lookup now walks up from the project folder
- `__main__.py` and `benchmark.py` docstrings
- project README (run path, links to the trial files as `../`)
- a new short week README
- CI paths
- the root README run command
- the Word doc repo link
- tracker links

Tests and CI passed again afterwards.

---

## 16. How to rebuild this project from scratch
To reproduce it by hand, follow this order. Each step is small and testable.

1. **Environment:** install `uv` and git; `uv init`; `uv add anthropic python-dotenv pyyaml`; `uv add --dev pytest ruff pytest-cov`.
   Put `ANTHROPIC_API_KEY=...` in a git-ignored `.env`.
2. **Data:** create `data/pricing.csv` with the columns in section 8.2 and today's prices from the pricing page; copy the prompts.
3. **`config.yaml` + `config.py`:** paths from `__file__`; frozen `Settings`; precedence flag > env > YAML. Test the precedence.
4. **`pricing.py`:** `Usage` (4 counts, `+`, `from_sdk` with None as 0), tolerant `_money`, `PriceTable.cost_usd` returning None for
   unknown models. Test the formula by hand-calculation.
5. **`profiles.yaml` + `profiles.py`:** validate and fail loudly. Test a bad file.
6. **`logs.py`:** recursive `redact` (key names plus `sk-ant-` regex); daily JSONL. Test that a key from env and messages is never written.
7. **`client.py`:**
   1. `is_retryable`, `backoff_delay` (full jitter, retry-after floor).
   2. `_with_retries` loop.
   3. `stream_turn` using `client.messages.stream()` / `text_stream` / `get_final_message()`; catch `KeyboardInterrupt`; raise `StreamBrokenError` if text was already shown.
   4. `_finish` reads stop_reason, stop_details, usage, model, content blocks.
   5. Build the SDK with `max_retries=0`.
   6. Write a fake SDK and test every branch (section 10).
8. **`session.py`:** alternating history, `drop_last_user_turn`, versioned save/load with alternation check.
9. **`cli.py`:**
   1. `decide_stop_action` (pure; test all 7 reasons).
   2. `App.chat` (section 5.2).
   3. Meter line.
   4. Slash commands, `precheck_budget`, `compare`.
   5. `main` with argparse.
   6. `__main__.py`.
10. **CI:** the workflow in section 11.
11. **Verify live:** a one-shot question on Haiku; the benchmark with cache off and on; record results with CIs; scan the logs for keys.
12. **Document:** README, RESULTS, DECISIONS, and the rest of the method files; commit `W01: ...`; push; check CI.

---

## 17. How to run and use it
```powershell
cd "C:\Users\Sardul.Rai\claude experiments\claude-top1\w01_api_foundations\claudecli_project"
uv sync                                                                          # first time
uv run python -c "from claudecli.config import load_env; import os; load_env(); print('key found:', bool(os.getenv('ANTHROPIC_API_KEY')))"
uv run pytest -q                                                                 # 57 passed, no API cost
uv run python -m claudecli --model claude-haiku-5-5 --profile credit-analyst -p "Explain FOIR in 3 bullets"
uv run python -m claudecli --model claude-haiku-5-5                              # interactive
uv run python -m claudecli --model claude-haiku-5-5 --max-tokens 150             # see the "continue?" prompt
Get-Content logs\2026-12-18.jsonl -Tail 3                                        # look at the logs
uv run python scripts/benchmark.py                                               # ~USD 0.10
uv run python scripts/meter_from_logs.py 2026-12-18                              # Console check
```
Inside the chat, `you>` means you are talking to Claude. Use `/quit` to get back to the PowerShell prompt (`PS C:\...>`)
before running commands. In-chat commands: `/help /profiles /profile <name> /model <id> /compare <prompt> /save <file>
/load <file> /reset /cost /quit`. Ctrl+C cancels only the current reply.

Model choice: without `--model`, the CLI uses `CLAUDE_MODEL` from `.env` (Sonnet 5.5), which costs about 20x Haiku per token.

---

## 18. How to change common things
| To change... | Edit | Python change? |
|---|---|---|
| How Claude answers (role, tone, rules) | `claudecli/profiles.yaml` | No |
| Add a profile | add a key in `profiles.yaml` | No |
| Prices | `data/pricing.csv` (update `last_checked`) | No |
| INR rate | `usd_inr` in `config.yaml` or the `USD_INR` env var | No |
| Default model / output cap / budget | `config.yaml` | No |
| `/compare` models | `compare_models` in `config.yaml` | No |
| Turn caching or fallbacks off | `auto_cache` / `refusal_fallbacks` in `config.yaml` | No |
| Retry policy numbers | `retry:` in `config.yaml` | No |
| Which errors are retried | `RETRYABLE_STATUS` / `is_retryable` in `client.py` | Yes, then update `test_is_retryable_table` |
| A new slash command | `App.handle_command` in `cli.py` and `HELP` | Yes, add a test in `test_cli.py` |
| What gets logged | `client._finish` / `stream_turn` log calls | Yes, keep `redact` |

---

## 19. Limitations and open items
**Limitations**
- Retries only happen before the first token. A stream that breaks mid-reply is discarded, not resumed.
- In a fallback turn, the whole turn is priced at the serving model's rate (an approximation). Live runs had no refusals, so that path is tested only with mocks.
- One synchronous conversation; no tools (W05), no documents (W03), no retrieval (W06).
- The pre-count adds one extra (free) round trip per turn. Turn it off with `--no-precount`.
- Answer quality is not yet scored; that comes with evals in W04.

**Open items (owner: the user)**
1. Console check for acceptance A2 (section 12.4).
2. Rewrite SPEC, DECISIONS and WALKTHROUGH in your own words (`METHOD.md` requires this).
3. Optional 60-second GIF in `docs/`.
4. Finish the W01-02 cheat sheet; run the judge session (W01-06) and log it in the tracker.

---

## 20. Glossary
| Term | Meaning |
|---|---|
| Messages API | The Claude endpoint: send a model, max_tokens, a system prompt and messages; get content blocks back |
| System prompt | Instructions that set Claude's role and rules for the whole conversation (here: a profile) |
| Token | The unit of text the model reads and writes; billing is per million tokens (MTok) |
| Streaming | Receiving the reply piece by piece as it is generated |
| TTFT | Time to first token: how long until the first text appears |
| stop_reason | Why the model stopped: `end_turn`, `max_tokens`, `refusal`, ... |
| Adaptive thinking | Internal reasoning the model does before answering; billed as output tokens |
| Prompt caching | Re-sent prompt prefixes are billed at about 10% of the input price |
| Refusal fallback | A beta feature that re-runs a declined request on another model in the same call |
| Backoff with jitter | Waiting a random, growing time between retries |
| 429 / 529 / 5xx | Rate limited / overloaded / server errors (worth retrying) |
| 400 / 401 / 403 / 404 | Bad request / bad key / no permission / not found (never retried) |
| JSONL | JSON Lines: one JSON object per line |
| uv | The Python package and environment manager used by this repo |
| CI | Continuous integration: GitHub Actions runs the tests on every push |
