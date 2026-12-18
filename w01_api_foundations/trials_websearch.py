"""
Same question as trials.py, but with Anthropic's built-in WEB SEARCH tool.

Difference from trials.py:
  - trials.py:  Claude ASKS for get_weather -> OUR code calls Open-Meteo -> we send the result back.
  - this file:  Claude searches the web ITSELF on Anthropic's servers. We write no
                weather code and no tool_result loop - it's one request.

Run both and compare the answers.
"""

import os

import anthropic
from anthropic.types import MessageParam
from dotenv import load_dotenv

load_dotenv()  # pull ANTHROPIC_API_KEY etc. from .env into the environment

MODEL = "claude-opus-5-5"

# Our key isn't scoped to one workspace, so every request must name the workspace.
workspace_id = os.getenv("ANTHROPIC_WORKSPACE_ID", "").strip()
client = anthropic.Anthropic(
    default_headers={"anthropic-workspace-id": workspace_id} if workspace_id else None,
)

# A server tool: just a "type" and a "name" - no description or input_schema,
# because Anthropic already defines it. max_uses caps how many searches Claude
# may run in one request (each search is billed on top of tokens).
web_search_tool = {
    "type": "web_search_20260318",
    "name": "web_search",
    "max_uses": 3,
}

question = "What's the weather like in San Francisco right now? Include wind and cloud cover."
messages: list[MessageParam] = [{"role": "user", "content": question}]

# Usually ONE request is enough. The loop is only for "pause_turn": on a long
# search the server may stop partway. We then send the conversation back
# unchanged (no new user message) and Claude carries on where it left off.
for _ in range(5):  # safety cap so we never loop forever
    response = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        tools=[web_search_tool],  # type: ignore[list-item]
        messages=messages,
    )
    if response.stop_reason != "pause_turn":
        break
    messages.append({"role": "assistant", "content": response.content})

# Show what happened inside the response, block by block.
sources = []
for block in response.content:
    if block.type == "server_tool_use":
        # A tool call Claude made itself, run on Anthropic's servers (not by our code).
        # Two kinds show up:
        #   - web_search:      a search query Claude wrote
        #   - code_execution:  Python Claude wrote to filter the search results
        #                      (the newer web_search version does this automatically)
        if block.name == "web_search":
            print(f"[Claude searched: {block.input.get('query')}]")  # type: ignore[union-attr]
        else:
            print(f"[Claude ran {block.name} to process the results]")
    elif block.type == "web_search_tool_result":
        # The search results Anthropic's server fetched. On success .content is a
        # LIST of results; on failure it's a single error object - check first.
        if isinstance(block.content, list):
            print(f"[got {len(block.content)} search results]")
        else:
            print(f"[search failed: {block.content.error_code}]")
    elif block.type == "text":
        print(block.text, end="")
        # Sentences based on a web page carry citations pointing to that page.
        for citation in getattr(block, "citations", None) or []:
            url = getattr(citation, "url", None)
            if url and url not in sources:
                sources.append(url)

print()
if response.stop_reason != "end_turn":
    print(f"[stopped early: stop_reason={response.stop_reason}]")

if sources:
    print("\nSources:")
    for url in sources:
        print(f"  - {url}")

# How many searches were billed for this answer.
server_usage = response.usage.server_tool_use
if server_usage:
    print(f"\n[web searches used: {server_usage.web_search_requests}]")
