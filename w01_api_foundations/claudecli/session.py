"""Conversation memory + running cost totals.

The Messages API is stateless: we keep the whole conversation in `messages` and send all of
it on every turn. That list must always alternate user -> assistant and start with a user
turn, so every method here keeps that invariant (e.g. a cancelled turn is removed whole).

/save and /load write/read this file format (JSON, versioned so we can change it later):
    {"format": "claudecli-session/1", "model": ..., "profile": ..., "messages": [...],
     "totals": {"usage": {...}, "cost_usd": ..., "turns": ...}}
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .config import SESSIONS_DIR
from .pricing import Usage

FORMAT = "claudecli-session/1"


@dataclass
class Totals:
    usage: Usage = field(default_factory=Usage)
    cost_usd: float = 0.0
    turns: int = 0
    unpriced_turns: int = 0          # turns whose model was missing from pricing.csv


@dataclass
class Session:
    model: str
    profile: str = "default"
    messages: list[dict[str, Any]] = field(default_factory=list)
    totals: Totals = field(default_factory=Totals)

    # ---- memory ---------------------------------------------------------------------

    def add_user(self, text: str) -> None:
        self.messages.append({"role": "user", "content": text})

    def add_assistant(self, content: list[dict[str, Any]]) -> None:
        """Store the full content blocks (not just text) - see client.history_blocks."""
        self.messages.append({"role": "assistant", "content": content})

    def drop_last_user_turn(self) -> None:
        """Undo the last add_user (used after Ctrl+C, a refusal or an error)."""
        if self.messages and self.messages[-1]["role"] == "user":
            self.messages.pop()

    def reset(self) -> None:
        """/reset: forget the conversation. Cost totals are kept - money already spent is spent."""
        self.messages.clear()

    def record(self, usage: Usage, cost_usd: float | None) -> None:
        self.totals.usage = self.totals.usage + usage
        self.totals.turns += 1
        if cost_usd is None:
            self.totals.unpriced_turns += 1
        else:
            self.totals.cost_usd += cost_usd

    # ---- persistence ----------------------------------------------------------------

    @staticmethod
    def resolve(path_text: str) -> Path:
        """A bare name like 'demo' goes to sessions/demo.json; a path is used as given."""
        path = Path(path_text).expanduser()
        if not path.suffix:
            path = path.with_suffix(".json")
        if path.parent == Path("."):
            path = SESSIONS_DIR / path.name
        return path

    def save(self, path_text: str) -> Path:
        path = self.resolve(path_text)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "format": FORMAT,
            "model": self.model,
            "profile": self.profile,
            "messages": self.messages,
            "totals": {**asdict(self.totals), "usage": asdict(self.totals.usage)},
        }
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    @classmethod
    def load(cls, path_text: str) -> Session:
        path = cls.resolve(path_text)
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("format") != FORMAT:
            raise ValueError(f"{path} is not a {FORMAT} file")
        messages = data["messages"]
        for i, msg in enumerate(messages):          # validate alternation before trusting it
            expected = "user" if i % 2 == 0 else "assistant"
            if msg.get("role") != expected:
                raise ValueError(f"{path}: message {i} should be role={expected}")
        t = data.get("totals", {})
        totals = Totals(
            usage=Usage(**t.get("usage", {})),
            cost_usd=float(t.get("cost_usd", 0.0)),
            turns=int(t.get("turns", 0)),
            unpriced_turns=int(t.get("unpriced_turns", 0)),
        )
        return cls(model=data["model"], profile=data.get("profile", "default"), messages=messages, totals=totals)
