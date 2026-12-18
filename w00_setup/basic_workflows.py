"""Week 0 warm-up: basic multi-LLM workflow patterns.

Modelled on the Anthropic cookbook "Basic Workflows" (prompt chaining,
parallelization, routing), using synthetic BFSI data.

Built step by step:
  Step 1 - shared helpers (llm_call, extract_xml) + prompt chaining   <- done
  Step 2 - parallelization                                            <- done
  Step 3 - routing                                                    <- next

Run:
  uv run w00_setup/basic_workflows.py chain
  uv run w00_setup/basic_workflows.py parallel
"""

import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# The Windows console defaults to cp1252, which can't print symbols like ₹.
sys.stdout.reconfigure(encoding="utf-8")

MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")

# Same client setup as hello.py: key comes from ANTHROPIC_API_KEY,
# workspace header only if the key needs one.
workspace_id = os.getenv("ANTHROPIC_WORKSPACE_ID", "").strip()
client = anthropic.Anthropic(
    default_headers={"anthropic-workspace-id": workspace_id} if workspace_id else None,
)

# Running totals so every pattern can report what it cost (our "measurement").
STATS = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "seconds": 0.0}
# Parallel calls update STATS from several threads at once; the lock makes
# sure two threads never overwrite each other's update.
STATS_LOCK = threading.Lock()


# ---------------------------------------------------------------------------
# Step 1a - helpers shared by all three patterns
# ---------------------------------------------------------------------------

def llm_call(prompt: str, system_prompt: str = "", model: str = MODEL,
             effort: str = "low") -> str:
    """Send one user prompt to Claude and return the text reply.

    This is the single building block every workflow is made of: each "step"
    in a workflow is just one call to this function.
    """
    kwargs = {}
    # Opus/Sonnet 5.5 can decline on safety grounds; "default" fallbacks let the
    # API retry on another model inside the same call. Haiku has no fallback.
    if "haiku" not in model:
        kwargs = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}

    start = time.perf_counter()
    response = client.beta.messages.create(
        model=model,
        max_tokens=4000,
        system=system_prompt or anthropic.NOT_GIVEN,
        output_config={"effort": effort},  # low effort: these are simple steps
        messages=[{"role": "user", "content": prompt}],
        **kwargs,
    )
    with STATS_LOCK:
        STATS["seconds"] += time.perf_counter() - start
        STATS["calls"] += 1
        STATS["input_tokens"] += response.usage.input_tokens
        STATS["output_tokens"] += response.usage.output_tokens

    if response.stop_reason == "refusal":
        raise RuntimeError(f"Model refused: {response.stop_details}")
    # The reply can contain thinking blocks too; keep only the text.
    return "".join(b.text for b in response.content if b.type == "text")


def extract_xml(text: str, tag: str) -> str:
    """Return the contents of <tag>...</tag> in text, or "" if absent.

    Used later (routing) to pull a structured answer out of a free-text reply.
    """
    match = re.search(rf"<{tag}>(.*?)</{tag}>", text, re.DOTALL)
    return match.group(1).strip() if match else ""


def print_stats(label: str) -> None:
    s = STATS
    print(f"\n[{label}] calls={s['calls']}  in={s['input_tokens']}  "
          f"out={s['output_tokens']}  time={s['seconds']:.1f}s  model={MODEL}")


# ---------------------------------------------------------------------------
# Step 1b - Pattern 1: prompt chaining
#
# A fixed sequence of LLM calls. The output of step N becomes the input of
# step N+1. Each step does one small, easy-to-check job, which is more
# reliable than asking for everything in one prompt.
# ---------------------------------------------------------------------------

def chain(input_text: str, prompts: list[str]) -> str:
    """Run input_text through each prompt in order, feeding results forward."""
    # A docstring is documentation only; it is never sent to Claude.
    # Instructions for Claude must go into the API call itself.
    system_prompt = "Output only the transformed data. No commentary or explanations."
    result = input_text
    for i, prompt in enumerate(prompts, 1):
        print(f"\n--- Step {i} ---")
        result = llm_call(f"{prompt}\n\nInput:\n{result}", system_prompt=system_prompt)
        print(result)
    return result


# Synthetic quarterly report for a made-up bank branch (no real data).
BRANCH_REPORT = """
Q3 performance summary - Northfield branch (synthetic).
Our customer satisfaction score rose to 87 points this quarter.
Loan disbursements grew 23% compared with last quarter.
The gross NPA ratio improved from 4.1% to 3.2%.
CASA ratio stood at 41%.
Average loan turnaround time is now 6 days, down from 9.
Digital channel adoption reached 68% of active customers.
Staff attrition was 12% annualised.
"""

CHAIN_STEPS = [
    """Extract only the numerical values and their associated metrics from the text.
Format each as 'value: metric' on a new line.
Example:
87 : customer satisfaction score""",

    """Convert all numerical values to percentages where possible.
If it is not a percentage or points, do not convert to a decimal. Leave its as is (e.g. 87 points -> 87 points, 6 days -> 6 days).
Keep one number per line. Round every number to 0 decimal point (e.g. 9.0 ->9)
Example:
87%: customer satisfaction score""",

    """Sort all lines in descending order by numerical value.
Keep the format 'value: metric' on each line.""",

    """Format the sorted data as a markdown table with columns:
| Metric | Value |
Output only the table.""",
]


def run_chain() -> None:
    print("=== Prompt chaining: branch report -> metrics table ===")
    chain(BRANCH_REPORT, CHAIN_STEPS)
    print_stats("chain")


# ---------------------------------------------------------------------------
# Step 2 - Pattern 2: parallelization
#
# The same prompt run on several independent inputs at the same time.
# Nothing here depends on another call's output (unlike chaining), so there
# is no reason to wait for one to finish before starting the next.
# Total time ~= the slowest single call, instead of the sum of all calls.
# ---------------------------------------------------------------------------

def parallel(prompt: str, inputs: list[str], n_workers: int = 4) -> list[str]:
    """Run llm_call(prompt + input) for every input concurrently.

    Results come back in the same order as inputs.
    """
    with ThreadPoolExecutor(max_workers=n_workers) as executor:
        futures = [executor.submit(llm_call, f"{prompt}\n\nInput:\n{x}") for x in inputs]
        return [f.result() for f in futures]


# Synthetic scenario: a made-up central bank raises its policy rate.
RATE_HIKE_PROMPT = """A central bank has just raised its policy rate by 50 basis points
(from 6.00% to 6.50%). Analyse how this affects the stakeholder group below.
Give: 1) the main impact, 2) one risk, 3) one recommended action for a retail bank.
Keep it under 120 words."""

STAKEHOLDERS = [
    "Retail borrowers with floating-rate home loans",
    "Savers holding fixed deposits",
    "Small businesses (MSMEs) with working-capital loans",
    "The bank's own treasury and net interest margin",
]


def run_parallel() -> None:
    print("=== Parallelization: rate-hike impact on 4 stakeholder groups ===")
    wall_start = time.perf_counter()
    results = parallel(RATE_HIKE_PROMPT, STAKEHOLDERS)
    wall = time.perf_counter() - wall_start

    for group, analysis in zip(STAKEHOLDERS, results):
        print(f"\n--- {group} ---\n{analysis}")

    print_stats("parallel")
    # STATS["seconds"] adds up every call's duration = what running them one
    # after another would have taken. Compare it with the real elapsed time.
    print(f"wall-clock {wall:.1f}s vs {STATS['seconds']:.1f}s if run one by one "
          f"-> {STATS['seconds'] / wall:.1f}x faster")


if __name__ == "__main__":
    patterns = {"chain": run_chain, "parallel": run_parallel}
    choice = sys.argv[1] if len(sys.argv) > 1 else "chain"
    if choice not in patterns:
        sys.exit(f"Unknown pattern {choice!r}. Choose from: {', '.join(patterns)}")
    patterns[choice]()
