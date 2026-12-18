# Background and Objective
- We want to learn claude to the level of top1% claude users and for that we have already created a 24 weeks course here - C:\Users\Sardul.Rai\claude experiments\Top1%. 
- You have access to that folder already. 
- We want to create and maintain a folder structure under C:\Users\Sardul.Rai\claude experiments\claude-top1 for every week.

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

## Commits
- For every week, creatre a word document with all the learnings, with a format `W03: <Topics>`.

## Update tracker
- once the weeks task is done update the tracker present in C:\Users\Sardul.Rai\claude experiments\Top1%
