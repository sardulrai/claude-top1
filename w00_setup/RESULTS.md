# Week 00 - Results

## First Messages API call (`hello.py`) - 16 Nov 2026

| Measure | Value |
|---|---|
| Model | `claude-haiku-5-5` |
| Stop reason | `end_turn` |
| Input tokens | 31 |
| Output tokens | 103 |
| Est. cost | ~$0.000055 (at $0.10 / $0.50 per M tokens) |
| Workspace | `claude-top1` (confirmed from the `anthropic-workspace-id` response header) |

Notes:
- The key is not scoped to one workspace, so `hello.py` sends `ANTHROPIC_WORKSPACE_ID` as the
  `anthropic-workspace-id` header. Without it the API returns a 400.
- Run with `uv run`, not plain `python`, so the project's `.venv` is used.
