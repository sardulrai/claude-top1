# WALKTHROUGH - ClaudeCLI (W01)

> Draft prepared by Claude Code as a reading guide. METHOD.md says to close Claude and write this
> yourself. Read each file in this order, then replace every section with your own explanation.
> The "what breaks if..." questions are the kind the judge asks.

## Reading order
1. `claudecli/config.py` (settings) - 2. `pricing.py` - 3. `profiles.py` - 4. `logs.py` -
5. **`client.py`** (most important) - 6. `session.py` - 7. **`cli.py`** - 8. `tests/w01_fakes.py`

## config.py
Builds one frozen `Settings` object. The model is chosen in this order: `--model` flag, then `CLAUDE_MODEL` env var, then `config.yaml`.
The API key is deliberately *not* here: the SDK reads it from the environment.
- *What breaks if `load_dotenv(..., override=False)` became `True`?* A stale `.env` would silently beat a key you exported in the shell.

## pricing.py
`PriceTable.from_csv` parses prices tolerantly (`$2.50` becomes 2.5). `cost_usd` = sum of (tokens x price) / 1e6 over the four usage fields.
- *What breaks if you drop the cache terms?* With `auto_cache` on, ~90% of input is cache reads, so the meter would under-report.
- *Why return `None` for an unknown model?* `$0.00` would look like a real (and wrong) number.

## logs.py
`redact()` drops credential-named keys and masks `sk-ant-...` strings, recursively. `RequestLogger.log` writes one JSON line per event.
- *What breaks if `redact` were not recursive?* A key inside `messages[...].content` would be written to disk.

## client.py (be ready to explain every function)
- `is_retryable`: network errors and 408/409/429/5xx/529 return True; everything else returns False.
- `backoff_delay`: `uniform(0, min(cap, base*2^attempt))`, floored at `retry-after`.
- `_with_retries`: the loop; logs `retry` or `error` for each failure; re-raises non-retryable errors at once.
- `stream_turn` / `attempt_once`: opens the stream, records TTFT on the first chunk, and pushes each chunk to `on_text`.
  On `KeyboardInterrupt` it returns `cancelled=True` (the `with` block closes the HTTP stream).
  An API error *after* text has been shown raises `StreamBrokenError`, which is never retried.
- `_open_stream`: Sonnet/Opus 5.5 go through the beta endpoint with `fallbacks="default"`.
- `history_blocks`: keeps all blocks, drops an unsigned thinking block.
- *What breaks if the `if parts:` check in `attempt_once` were removed?* A 529 mid-reply would be retried, and the user would see half of one answer followed by a whole different one.

## session.py
A list of `{"role", "content"}` messages that must alternate user/assistant. `drop_last_user_turn` keeps that true after a cancel, error or refusal.
`load` validates the alternation before trusting a file.

## cli.py
`App.chat` is the per-turn flow: add user turn, pre-count tokens, stream, meter, then `decide_stop_action`.
`handle_command` is the slash-command switch. `compare` runs two models in a thread pool.
- *What breaks if a refusal's user turn were kept?* The next request has two user turns in a row. The API merges them, so the refused request is sent again.

## tests/w01_fakes.py
`FakeSDK` scripts a sequence of replies or exceptions. `FakeReply` can fail or "press Ctrl+C" after N chunks.
Sleep and RNG are injected, so the 57 tests run in about 3 s with no network.
