"""ClaudeCLI - a production-grade terminal client for the Claude API (W01 project).

Module map (read in this order):
  config.py    settings from config.yaml / env / flags
  pricing.py   tokens -> USD/INR, prices from data/pricing.csv
  profiles.py  system-prompt profiles from profiles.yaml
  logs.py      JSONL request log with secret redaction
  client.py    the single wrapper around the Anthropic SDK (streaming, retries, logging)
  session.py   conversation memory, /save, /load, cost totals
  cli.py       the REPL, slash commands, live meter, stop_reason handling
"""

__version__ = "0.1.0"
