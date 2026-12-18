# DECISIONS - ClaudeCLI (W01)

> Draft by Claude Code. METHOD.md says DECISIONS.md is written by hand. Use this as a checklist, then
> rewrite each one in your own words so you can defend it in the judge session without notes.

## D1. We own retries; the SDK's built-in retries are off (`max_retries=0`)
- **Context.** The SDK already retries (2 tries by default). The brief needs a specific policy: no retries on 400/401/403, and every attempt logged.
- **Options.** (a) Keep the SDK retries. (b) Turn them off and write our own. (c) Use both.
- **Chosen: (b).** One policy, visible in one function (`is_retryable` / `backoff_delay`). Every attempt goes to the log, and tests can inject the sleep and RNG.
  Option (c) would multiply attempts (2 x 5 = 10 tries) and hide them.
- **Trade-off.** We now maintain code the SDK gave us for free. We also retry only *before the first token*; after that a retry would print a second, different answer.

## D2. Full-jitter exponential backoff, honouring `retry-after`
- **Options.** Fixed delay, exponential without jitter, "equal jitter", "full jitter" (`uniform(0, min(cap, base*2^n))`).
- **Chosen: full jitter, floored at the server's `retry-after`.** When many clients hit a 429 together, full jitter spreads them out the most. The server's hint is a floor, capped at `max_delay_s`, so a bad header cannot freeze the CLI.

## D3. History stores full content blocks, not just text
- **Context.** Current models (Haiku/Sonnet/Opus 5.5) produce thinking blocks and expect them to be passed back unchanged. Refusal fallbacks add `fallback` blocks.
- **Options.** (a) Keep text only, the simplest and the ConversationManager pattern in the docs. (b) Keep everything.
- **Chosen: (b), with one filter.** A thinking block with no signature (cut off by `max_tokens`) is dropped, because the API rejects it.
  `/save` files are therefore larger, and they hold opaque signatures.

## D4. `max_tokens` "continue" is a new user turn, not a prefill
- **Context.** The usual trick (cookbook: *sampling past max_tokens*) puts the partial reply as the last assistant message and lets the model carry on. On current models that is assistant prefill, which returns a 400.
- **Chosen.** Keep the partial reply in history and send a fixed user message asking the model to continue exactly where it stopped (`continue_prompt` in config).
  Live test: stopped at 80 tokens, continued and ended with `end_turn`.
- **Trade-off.** The joined text can have a small seam (a repeated or missing word). Acceptable for a CLI.

## D5. Prices in CSV, INR rate in YAML, cost priced by the *served* model
- **Context.** Prices change, and a refusal fallback can serve a turn on a different model from the one requested.
- **Chosen.** No price in Python. `pricing.csv` carries `last_checked`. An unknown model shows `n/a`, never `$0`.
  The fallback-only model rows are in the CSV so a fallback turn is still priced.
- **Trade-off.** In a fallback turn, part of the tokens may belong to the first model. Pricing the whole turn at the served model's rate is an approximation, written down in the Limitations section.

## D6. (Extra) Automatic prompt caching on by default
- **Evidence.** 20-turn session cost fell from USD 0.0276 to 0.0127 (-54%), with no significant change in latency (RESULTS.md section 2).
- **Trade-off.** The first turn pays the 1.25x cache-write price on its prefix, and short prompts below the minimum length are not cached. It can be switched off with `auto_cache: false`.

## What I did differently from the reference course notebooks
- The notebooks call `messages.create` and print the text. Here a single wrapper owns retries, logging and usage.
- The notebooks use prefill for continuation (now a 400). Here continuation is a new user turn.
- The notebooks keep history as text. Here history keeps full content blocks (thinking blocks included).
