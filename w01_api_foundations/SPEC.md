# SPEC - ClaudeCLI (W01)

> Draft written with Claude Code from PROJECT.md. **Edit it into your own words before the judge session**
> (METHOD.md: SPEC is yours).

## Goal
A terminal client for the Claude API that I can trust and reuse. It should show what each turn
costs and why it stopped, and behave correctly when the API is busy or returns an error.

## Users
Me, and every later project in this repo (W02 onwards import or copy `ClaudeClient`).

## Acceptance criteria (definition of done)
1. `python -m claudecli` starts on a fresh clone with only `ANTHROPIC_API_KEY` set.
2. Replies stream token by token. Ctrl+C cancels only the current reply, and the conversation stays valid.
3. Multi-turn memory works, with `/reset`, `/save <file>` and `/load <file>`.
4. System-prompt profiles come from YAML; at least `credit-analyst` and `exec-briefer`.
5. A meter after each turn shows input/output tokens plus turn and session cost in USD and INR, using prices from `pricing.csv`.
6. Every `stop_reason` has explicit handling: `max_tokens` offers to continue, and `refusal` shows a message.
7. 429/529/5xx get exponential backoff with jitter. 400/401/403 are never retried.
8. Every request and response goes to `logs/YYYY-MM-DD.jsonl`, with no API key in them.
9. pytest runs with the API mocked and passes in GitHub Actions.
10. The cost meter is within 2% of Console usage for a 20-turn session.
11. Stretch goals: `--model` plus `/compare`, and a token count before sending that warns above a budget.

## Constraints
- Synthetic data only. Secrets stay in `.env`. Use `uv` for everything.
- Current models (Haiku 5.5 / Sonnet 5.5 / Opus 5.5). No assistant prefill.
- Prices live in a CSV, never in code.

## Non-goals
- Tool use, RAG and agents (later weeks).
- A GUI or a web UI.
- Async or concurrent conversations.
- Batch API mode. It was the third stretch option and was not chosen this week.
