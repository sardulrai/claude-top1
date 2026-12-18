# W01 data (synthetic only)

| File | What it is | Where it came from |
|---|---|---|
| `prompts_sample.jsonl` | 25 synthetic BFSI / executive prompts, each tagged with a system-prompt profile (`credit-analyst` or `exec-briefer`). Used by the benchmark script and for manual testing. | Copied unchanged from the course pack (`Top1%/W01_API_Foundations/data/`). |
| `pricing.csv` | USD prices per million tokens, per model. Read by `claudecli/pricing.py` for the cost meter. | Course `pricing_template.csv`, filled from the official pricing page and cleaned (removed `$` signs and stray non-ASCII characters so it parses). |

## Rules for `pricing.csv`
- **Never hard-code prices in Python.** Change them here only, and update `last_checked` (ISO date).
- `claude-opus-5`, `claude-opus-4-8` and `claude-sonnet-5` rows exist because the server-side refusal
  fallback can hand a turn to one of them; the meter prices a turn by the model that *served* it.
- The USD->INR rate is not in this file. It lives in `claudecli/config.yaml` (`usd_inr`), with its source and date.

No real customer, borrower or bank data is stored here.

> Note: the last three rows (fallback-only models) were filled using the standard ratios
> (cache write = 1.25x input, cache read = 0.1x input) from the list prices. Check them on the pricing page
> before you rely on them for a fallback-heavy workload.
