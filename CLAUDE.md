# claude-top1 - rules for Claude

Public portfolio repo for a 24-week Claude builder programme. Python-first, managed with `uv`.

## Layout
- One folder per week: `wNN_<topic>/`. Keep each week's code, tests, `RESULTS.md` and `DECISIONS.md` inside its own folder.
- Shared helpers only go in a top-level package once two or more weeks need them.

## Rules
- **Synthetic data only.** Never add real customer, borrower or bank data. Treat any file that looks real as a stop-and-ask.
- **Secrets stay in `.env`** (git-ignored). Never hard-code or print API keys; read them from the environment.
- Run code with `uv run ...`; add dependencies with `uv add ...` so `pyproject.toml` and `uv.lock` stay in sync.
- Prefer current Claude models (Opus 5.5 / Sonnet 5.5 / Haiku 5.5). Do not use assistant prefill; use structured outputs.
- Every project needs a measurement: put numbers in the week's `RESULTS.md`, not just a description.
- Update the week's `README.md` status line when work lands.

## Commits
- Message format: `W03: <what changed>`.
