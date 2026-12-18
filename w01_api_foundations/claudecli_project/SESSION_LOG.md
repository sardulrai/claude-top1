# SESSION_LOG - W01

| Date | What I asked for | What went wrong | How it was corrected |
|---|---|---|---|
| 11-14 Dec 2026 | Explored the Messages API by hand (`quickstart.py`, `trials.py`, `trials_websearch.py`, `notes_w1.md`) | - | Notes captured in `notes_w1.md` |
| 18 Dec 2026 | "Start working on this project": build ClaudeCLI end to end in `w01_api_foundations`, with data, notes in the code, and push to GitHub | Course `pricing_template.csv` had `$` signs and stray non-ASCII bytes, so it would not parse | Cleaned copy in `data/pricing.csv`; the parser also tolerates the original format (tested) |
| 18 Dec 2026 | Build + tests | Multi-turn test failed: the fake SDK stored a reference to the live history list | Fake deep-copies params, like the real SDK serialising at call time |
| 18 Dec 2026 | Live benchmark | 15/20 turns ended on `max_tokens` at a 1,024 cap, because adaptive thinking spends part of the budget | Kept the 16k default; recorded as a learning; benchmark cap documented as deliberate |
| 18 Dec 2026 | "Put all project files in one folder, leave the rest as is" | - | Project moved to `w01_api_foundations/claudecli_project/`; own exploration files left in place |
| 18 Dec 2026 | Benchmark review | No prompt caching, so 184k input tokens were re-sent over 20 turns | Added `auto_cache` (top-level `cache_control`): -54% cost, re-measured |
| 18 Dec 2026 | Demo transcript | Transcript showed the absolute local path, including the Windows user name | Path removed before committing (public repo) |

## Next session (your to-dos)
- [ ] Console check for criterion 10 (RESULTS.md section 4).
- [ ] Record a 60-second GIF of `python -m claudecli` (e.g. ScreenToGif) and put it in `docs/`.
- [ ] Rewrite SPEC/DECISIONS/WALKTHROUGH in your own words; run a fresh-session review of the diff.
