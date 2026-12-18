"""Settings for ClaudeCLI.

Where each setting comes from (highest priority first):
  1. command-line flags (handled in cli.py, passed in as `overrides`)
  2. environment variables (CLAUDE_MODEL, ANTHROPIC_WORKSPACE_ID, USD_INR)
  3. claudecli/config.yaml (checked-in defaults)

The API key is NOT a setting here. The Anthropic SDK reads ANTHROPIC_API_KEY from the
environment itself, so the key never passes through our code (and so can never be logged).

To rework: add a field to `Settings`, give it a default in config.yaml, and read it in
`load_settings`. Nothing else needs to change.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import find_dotenv, load_dotenv

# Folder layout, resolved from this file so the CLI works from any working directory.
PACKAGE_DIR = Path(__file__).resolve().parent          # .../w01_api_foundations/claudecli_project/claudecli
WEEK_DIR = PACKAGE_DIR.parent                          # .../w01_api_foundations/claudecli_project (project root)
CONFIG_PATH = PACKAGE_DIR / "config.yaml"
PROFILES_PATH = PACKAGE_DIR / "profiles.yaml"
PRICING_PATH = WEEK_DIR / "data" / "pricing.csv"
LOG_DIR = WEEK_DIR / "logs"                            # git-ignored
SESSIONS_DIR = WEEK_DIR / "sessions"                   # git-ignored; default place for /save


@dataclass(frozen=True)
class RetrySettings:
    """Back-off policy. See client.py `backoff_delay` for the formula."""

    max_attempts: int = 5
    base_delay_s: float = 1.0
    max_delay_s: float = 30.0


@dataclass(frozen=True)
class Settings:
    model: str
    max_tokens: int
    usd_inr: float
    usd_inr_source: str
    precount_tokens: bool
    token_budget_warn: int
    refusal_fallbacks: bool
    fallback_models: tuple[str, ...]
    compare_models: tuple[str, str]
    continue_prompt: str
    retry: RetrySettings = field(default_factory=RetrySettings)
    workspace_id: str = ""
    auto_cache: bool = False          # top-level cache_control: re-sent history is billed at the cache-read rate


def _read_yaml(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_env() -> None:
    """Load the repo's .env if there is one (local dev). On a fresh clone with only
    ANTHROPIC_API_KEY exported this does nothing, which is fine.
    override=False: a real environment variable always beats the .env file."""
    found = find_dotenv(usecwd=True)
    if not found:                                     # not under cwd: walk up from the project folder
        found = next((str(d / ".env") for d in WEEK_DIR.parents if (d / ".env").exists()), "")
    if found and Path(found).exists():
        load_dotenv(found, override=False)


def load_settings(overrides: dict[str, Any] | None = None, config_path: Path = CONFIG_PATH) -> Settings:
    """Build the Settings object. `overrides` holds CLI flags (None values are ignored)."""
    raw = _read_yaml(config_path)
    overrides = {k: v for k, v in (overrides or {}).items() if v is not None}

    model = overrides.get("model") or os.getenv("CLAUDE_MODEL", "").strip() or raw["default_model"]
    usd_inr = float(os.getenv("USD_INR") or raw["usd_inr"])
    retry_raw = raw.get("retry", {})
    compare = tuple(raw.get("compare_models", ["claude-haiku-5-5", "claude-sonnet-5-5"]))
    if len(compare) != 2:
        raise ValueError("config.yaml: compare_models must list exactly two models")

    return Settings(
        model=model,
        max_tokens=int(overrides.get("max_tokens") or raw.get("max_tokens", 16000)),
        usd_inr=usd_inr,
        usd_inr_source=str(raw.get("usd_inr_source", "")),
        precount_tokens=bool(overrides.get("precount_tokens", raw.get("precount_tokens", True))),
        token_budget_warn=int(raw.get("token_budget_warn", 30000)),
        refusal_fallbacks=bool(raw.get("refusal_fallbacks", True)),
        fallback_models=tuple(raw.get("fallback_models", [])),
        compare_models=(compare[0], compare[1]),
        continue_prompt=str(raw["continue_prompt"]),
        retry=RetrySettings(
            max_attempts=int(retry_raw.get("max_attempts", 5)),
            base_delay_s=float(retry_raw.get("base_delay_s", 1.0)),
            max_delay_s=float(retry_raw.get("max_delay_s", 30.0)),
        ),
        workspace_id=os.getenv("ANTHROPIC_WORKSPACE_ID", "").strip(),
        auto_cache=bool(overrides.get("auto_cache", raw.get("auto_cache", True))),
    )
