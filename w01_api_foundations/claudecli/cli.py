"""Interactive terminal front-end (the REPL).

Flow of one chat turn  (App.chat)
---------------------------------
  1. add the user message to memory
  2. (optional) count input tokens first; if above the budget, ask before spending
  3. stream the reply to the terminal token by token          -> client.stream_turn
  4. print the live meter (tokens, turn cost, session cost USD + INR)
  5. act on stop_reason                                         -> decide_stop_action
       end_turn / stop_sequence  keep the reply
       max_tokens                keep the partial reply, offer to continue
       refusal                   tell the user, drop the turn from memory
       anything else             keep it, print a note
  On Ctrl+C or an API error the whole turn is removed from memory so the next request is valid.

All I/O goes through `self.out` / `self.ask` so tests can drive the App without a terminal.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import anthropic

from .client import ClaudeClient, StreamBrokenError, TurnResult
from .config import Settings, load_env, load_settings
from .logs import RequestLogger
from .pricing import PriceTable
from .profiles import Profile, load_profiles
from .session import Session

HELP = """Commands
  /help                 show this help
  /reset                forget the conversation (cost totals are kept)
  /save <file>          save the conversation (bare name -> sessions/<name>.json)
  /load <file>          load a saved conversation
  /profile [name]       show or switch the system-prompt profile
  /profiles             list profiles
  /model [id]           show or switch the model
  /compare <prompt>     send one prompt to two models side by side (no memory)
  /cost                 session token and cost totals
  /quit                 exit (Ctrl+D also works)
Ctrl+C while Claude is writing cancels that reply only."""


# --------------------------------------------------------------------------- stop reasons


@dataclass(frozen=True)
class StopAction:
    keep_reply: bool        # append the assistant reply to memory?
    offer_continue: bool    # ask the user whether to continue (max_tokens)
    message: str | None     # note to print, if any


def decide_stop_action(result: TurnResult) -> StopAction:
    """Explicit handling for every stop_reason. Pure function -> easy to unit-test."""
    reason = result.stop_reason
    if reason == "end_turn":
        return StopAction(True, False, None)
    if reason == "max_tokens":
        return StopAction(True, True, "Reply hit the max_tokens limit and was cut off.")
    if reason == "stop_sequence":
        return StopAction(True, False, "Stopped at a stop sequence.")
    if reason == "refusal":
        details = result.stop_details or {}
        category = details.get("category") or "unspecified"
        return StopAction(False, False,
                          f"Claude declined this request (category: {category}). It has been removed from "
                          "the conversation; rephrase or ask something else.")
    if reason == "pause_turn":
        return StopAction(True, False, "The model paused a long server-side step (pause_turn); send any message to let it carry on.")
    if reason == "tool_use":
        return StopAction(True, False, "The model asked to use a tool, but ClaudeCLI defines no tools.")
    return StopAction(True, False, f"Unexpected stop_reason: {reason!r}.")


def friendly_error(exc: BaseException) -> str:
    """Turn API errors into a one-line, actionable message."""
    if isinstance(exc, anthropic.AuthenticationError):
        return "401 authentication failed - check ANTHROPIC_API_KEY (and ANTHROPIC_WORKSPACE_ID if your key spans workspaces)."
    if isinstance(exc, anthropic.PermissionDeniedError):
        return "403 permission denied - this key cannot use that model or workspace."
    if isinstance(exc, anthropic.NotFoundError):
        return "404 not found - is the model id right? Try /model claude-sonnet-5-5."
    if isinstance(exc, anthropic.RateLimitError):
        return "429 still rate-limited after all retries - wait a minute and try again."
    if isinstance(exc, anthropic.BadRequestError):
        return f"400 bad request - {getattr(exc, 'message', exc)}"
    if isinstance(exc, anthropic.APIStatusError):
        return f"{exc.status_code} API error after retries - {getattr(exc, 'message', exc)}"
    if isinstance(exc, anthropic.APIConnectionError):
        return "Network error after retries - check your connection."
    return f"{type(exc).__name__}: {exc}"


# --------------------------------------------------------------------------- the app


class App:
    def __init__(
        self,
        settings: Settings,
        client: ClaudeClient,
        prices: PriceTable,
        profiles: dict[str, Profile],
        profile: str = "default",
        out: Callable[[str], None] | None = None,
        ask: Callable[[str], str] = input,
    ):
        self.settings = settings
        self.client = client
        self.prices = prices
        self.profiles = profiles
        if profile not in profiles:
            raise ValueError(f"unknown profile {profile!r}; choose from {', '.join(profiles)}")
        self.session = Session(model=client.model, profile=profile)
        self.out = out or (lambda s: print(s, end="", flush=True))
        self.ask = ask

    # ---- small helpers --------------------------------------------------------------

    def say(self, text: str = "") -> None:
        self.out(text + "\n")

    @property
    def system(self) -> str:
        return self.profiles[self.session.profile].system

    def inr(self, usd: float) -> float:
        return usd * self.settings.usd_inr

    def meter_line(self, result: TurnResult, cost: float | None) -> str:
        u, t = result.usage, self.session.totals
        turn = "turn n/a (model not in pricing.csv)" if cost is None else f"turn ${cost:.4f} (Rs {self.inr(cost):.2f})"
        model = result.served_model or result.requested_model
        if result.served_model and result.served_model != result.requested_model:
            model += f" (fallback from {result.requested_model})"
        ttft = f", ttft {result.ttft_s:.1f}s" if result.ttft_s is not None else ""
        return (f"[{model} | in {u.input_tokens:,} out {u.output_tokens:,}"
                f" | cache w {u.cache_creation_input_tokens:,} r {u.cache_read_input_tokens:,}"
                f" | {turn} | session ${t.cost_usd:.4f} (Rs {self.inr(t.cost_usd):.2f})"
                f" | {result.latency_s:.1f}s{ttft} | {result.stop_reason}]")

    def confirm(self, question: str) -> bool:
        try:
            return self.ask(f"{question} [y/N] ").strip().lower() in {"y", "yes"}
        except (EOFError, KeyboardInterrupt):
            return False

    # ---- one chat turn ------------------------------------------------------------------

    def precheck_budget(self) -> bool:
        """Stretch goal: count tokens before sending. Returns False if the user backs out."""
        if not self.settings.precount_tokens:
            return True
        try:
            tokens = self.client.count_tokens(self.system, self.session.messages)
        except anthropic.APIError as exc:      # counting is advisory; never block on it
            self.say(f"(token pre-count skipped: {friendly_error(exc)})")
            return True
        if tokens > self.settings.token_budget_warn:
            price = self.prices.get(self.client.model)
            est = f" (~${tokens * price.input / 1e6:.4f} input)" if price else ""
            return self.confirm(f"This request is {tokens:,} input tokens{est}, above the "
                                f"{self.settings.token_budget_warn:,} budget. Send anyway?")
        return True

    def chat(self, text: str) -> TurnResult | None:
        """Send `text` as a user turn; loops while the user keeps choosing 'continue'."""
        while True:
            self.session.add_user(text)
            if not self.precheck_budget():
                self.session.drop_last_user_turn()
                self.say("Not sent.")
                return None

            self.out("\nclaude> ")
            try:
                result = self.client.stream_turn(self.system, self.session.messages, on_text=self.out)
            except StreamBrokenError as exc:
                self.say(f"\n[stream broke after partial output: {friendly_error(exc.cause)} - turn discarded]")
                self.session.drop_last_user_turn()
                return None
            except anthropic.APIError as exc:
                self.say(f"\n[error] {friendly_error(exc)}")
                self.session.drop_last_user_turn()
                return None
            except KeyboardInterrupt:           # Ctrl+C during a retry back-off sleep
                self.say("\n[cancelled]")
                self.session.drop_last_user_turn()
                return None

            if result.cancelled:
                self.say("\n[cancelled - reply discarded, conversation unchanged]")
                self.session.drop_last_user_turn()
                return result

            cost = self.prices.cost_usd(result.served_model or result.requested_model, result.usage)
            self.session.record(result.usage, cost)
            self.say("\n" + self.meter_line(result, cost))

            action = decide_stop_action(result)
            if action.keep_reply and result.content:
                self.session.add_assistant(result.content)
            else:
                self.session.drop_last_user_turn()   # refusal or empty reply: keep history valid
            if action.message:
                self.say(f"note: {action.message}")
            if action.offer_continue and self.confirm("Continue the reply?"):
                text = self.settings.continue_prompt
                continue
            return result

    # ---- /compare (stretch goal) --------------------------------------------------------

    def compare(self, prompt: str) -> list[TurnResult]:
        """Same prompt, same profile, two models in parallel. Does not touch memory."""
        models = self.settings.compare_models
        msgs = [{"role": "user", "content": prompt}]
        self.say(f"Comparing {models[0]} vs {models[1]} ...")
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(self.client.complete, self.system, msgs, m) for m in models]
            results: list[TurnResult | BaseException] = []
            for f in futures:
                try:
                    results.append(f.result())
                except anthropic.APIError as exc:
                    results.append(exc)

        rows, ok = [], []
        for model, res in zip(models, results):
            self.say(f"\n===== {model} =====")
            if isinstance(res, BaseException):
                self.say(f"[error] {friendly_error(res)}")
                continue
            self.say(res.text.strip())
            cost = self.prices.cost_usd(res.served_model or model, res.usage)
            self.session.record(res.usage, cost)
            rows.append((model, res, cost))
            ok.append(res)

        self.say("\n" + f"{'model':<22}{'in':>8}{'out':>8}{'USD':>10}{'INR':>9}{'secs':>7}  stop")
        for model, res, cost in rows:
            usd = "n/a" if cost is None else f"{cost:.4f}"
            inr = "n/a" if cost is None else f"{self.inr(cost):.2f}"
            self.say(f"{model:<22}{res.usage.input_tokens:>8,}{res.usage.output_tokens:>8,}"
                     f"{usd:>10}{inr:>9}{res.latency_s:>7.1f}  {res.stop_reason}")
        return ok

    # ---- slash commands -------------------------------------------------------------------

    def handle_command(self, line: str) -> bool:
        """Run a /command. Returns False when the user wants to quit."""
        name, _, arg = line[1:].partition(" ")
        name, arg = name.lower(), arg.strip()

        if name in {"quit", "exit", "q"}:
            return False
        if name == "help":
            self.say(HELP)
        elif name == "reset":
            self.session.reset()
            self.say("Conversation cleared (cost totals kept).")
        elif name == "save":
            if not arg:
                self.say("usage: /save <file>")
            else:
                self.session.model = self.client.model
                self.say(f"Saved {len(self.session.messages)} messages to {self.session.save(arg)}")
        elif name == "load":
            if not arg:
                self.say("usage: /load <file>")
            else:
                try:
                    loaded = Session.load(arg)
                except (OSError, ValueError, KeyError) as exc:
                    self.say(f"Could not load: {exc}")
                else:
                    if loaded.profile not in self.profiles:
                        loaded.profile = "default"
                    self.session = loaded
                    self.client.model = loaded.model
                    self.say(f"Loaded {len(loaded.messages)} messages (model {loaded.model}, profile {loaded.profile}).")
        elif name == "profiles":
            for p in self.profiles.values():
                mark = "*" if p.name == self.session.profile else " "
                self.say(f" {mark} {p.name:<16} {p.description}")
        elif name == "profile":
            if not arg:
                self.say(f"Current profile: {self.session.profile}")
            elif arg not in self.profiles:
                self.say(f"No profile {arg!r}. Try /profiles.")
            else:
                self.session.profile = arg
                self.say(f"Profile -> {arg} (applies from the next turn; history kept).")
        elif name == "model":
            if not arg:
                self.say(f"Current model: {self.client.model}. Priced models: {', '.join(self.prices.models())}")
            else:
                self.client.model = self.session.model = arg
                warn = "" if self.prices.get(arg) else "  (warning: not in pricing.csv - cost will show n/a)"
                self.say(f"Model -> {arg}{warn}")
        elif name == "compare":
            if not arg:
                self.say("usage: /compare <prompt>")
            else:
                self.compare(arg)
        elif name == "cost":
            t = self.session.totals
            self.say(f"turns {t.turns} | in {t.usage.input_tokens:,} out {t.usage.output_tokens:,} "
                     f"| cache w {t.usage.cache_creation_input_tokens:,} r {t.usage.cache_read_input_tokens:,} "
                     f"| ${t.cost_usd:.4f} (Rs {self.inr(t.cost_usd):.2f} at {self.settings.usd_inr}/USD)"
                     + (f" | {t.unpriced_turns} unpriced turn(s)" if t.unpriced_turns else ""))
        else:
            self.say(f"Unknown command /{name}. Type /help.")
        return True

    # ---- main loop --------------------------------------------------------------------------

    def run(self) -> None:
        self.say(f"ClaudeCLI | model {self.client.model} | profile {self.session.profile} | "
                 f"Rs {self.settings.usd_inr}/USD | /help for commands")
        while True:
            try:
                line = self.ask("\nyou> ").strip()
            except (EOFError, KeyboardInterrupt):
                self.say("\nbye")
                return
            if not line:
                continue
            if line.startswith("/"):
                if not self.handle_command(line):
                    self.say("bye")
                    return
            else:
                self.chat(line)


# --------------------------------------------------------------------------- entry point


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="python -m claudecli", description="Claude in your terminal.")
    p.add_argument("--model", help="model id, e.g. claude-haiku-5-5 (default: CLAUDE_MODEL or config.yaml)")
    p.add_argument("--profile", default="default", help="system-prompt profile from profiles.yaml")
    p.add_argument("--max-tokens", type=int, help="output cap per turn")
    p.add_argument("--no-precount", action="store_true", help="skip the token pre-count / budget check")
    p.add_argument("-p", "--prompt", help="one-shot: send this prompt, print the reply and meter, exit")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):          # Windows consoles default to cp1252
        sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args(argv)
    load_env()
    settings = load_settings({
        "model": args.model,
        "max_tokens": args.max_tokens,
        "precount_tokens": False if args.no_precount else None,
    })
    try:
        client = ClaudeClient(settings, RequestLogger())
    except anthropic.AnthropicError as exc:          # e.g. no credentials at all
        print(f"Cannot start: {exc}\nSet ANTHROPIC_API_KEY (or run `ant auth login`).", file=sys.stderr)
        return 2
    app = App(settings, client, PriceTable.from_csv(), load_profiles(), profile=args.profile)
    if args.prompt:
        return 0 if app.chat(args.prompt) else 1
    app.run()
    return 0
