"""System-prompt profiles, loaded from profiles.yaml.

A profile is just a named system prompt plus a one-line description. Keeping them in
YAML means a non-programmer can add or edit one without touching Python.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from .config import PROFILES_PATH


@dataclass(frozen=True)
class Profile:
    name: str
    description: str
    system: str


def load_profiles(path: Path = PROFILES_PATH) -> dict[str, Profile]:
    """Read and validate every profile. Fails loudly on a malformed file, because a
    silently empty system prompt would change the model's behaviour without warning."""
    with path.open(encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    if not isinstance(raw, dict) or not raw:
        raise ValueError(f"{path}: expected a mapping of profile-name -> {{description, system}}")

    profiles: dict[str, Profile] = {}
    for name, body in raw.items():
        if not isinstance(body, dict) or not str(body.get("system", "")).strip():
            raise ValueError(f"{path}: profile {name!r} needs a non-empty 'system' field")
        profiles[name] = Profile(
            name=name,
            description=str(body.get("description", "")).strip(),
            system=str(body["system"]).strip(),
        )
    return profiles
