# claude-top1

Hands-on, 24-week programme building production-grade systems with Claude: the API, prompt engineering, evals, agents, RAG, MCP, Claude Code, the Agent SDK, Skills, security and governance.

Every project is set in lending / BFSI (credit memos, bank statements, bureau data, Account Aggregator, collections, early-warning, model-risk governance). **All data in this repo is synthetic.**

## Weeks

| Week | Starts | Module | Project | Status |
|---|---|---|---|---|
| [W00](./w00_setup/) | 16 Nov | Setup & orientation | Environment + first API call + baseline | Not started |
| [W01](./w01_api_foundations/) | 23 Nov | The Claude API from first principles | ClaudeCLI - a production-grade terminal client | Built, tested, benchmarked (18 Dec) - judge pending |
| [W02](./w02_prompt_engineering/) | 30 Nov | Prompt engineering as an engineering discipline | Credit Memo Writer - versioned prompts with a scoreboard | Not started |
| [W03](./w03_structured_outputs_documents/) | 07 Dec | Structured outputs, PDFs, vision & document extraction | StatementIQ - bank statement & KYC extraction engine | Not started |
| [W04](./w04_evals_foundations/) | 14 Dec | Evals foundations | EvalKit - eval harness + CI gate for the credit memo writer | Not started |
| [W05](./w05_tool_use_from_scratch/) | 21 Dec | Tool use and the agent loop, built by hand | LoanOps Agent - hand-rolled tool-using agent over a lending database | Not started |
| [W06](./w06_rag_contextual_retrieval/) | 28 Dec | RAG, contextual retrieval and agentic search | PolicyPilot - regulatory & credit-policy Q&A with measured retrieval | Not started |
| [W07](./w07_workflow_patterns/) | 04 Jan | Workflow patterns | ComplaintFlow - multi-pattern customer complaint resolution | Not started |
| [W08](./w08_context_engineering_memory/) | 11 Jan | Context engineering, memory & long-running agents | CollectAssist - a memory-enabled collections agent | Not started |
| [W09](./w09_multi_agent_research/) | 18 Jan | Multi-agent systems | DueDiligence Swarm - multi-agent research for MSME/corporate credit | Not started |
| [W10](./w10_mcp_fundamentals/) | 25 Jan | MCP fundamentals | BureauMCP - a credit bureau sandbox MCP server | Not started |
| [W11](./w11_mcp_remote_auth/) | 01 Feb | Remote MCP: Streamable HTTP, OAuth, MRTR, elicitation | AA-Connect MCP - remote, OAuth-protected Account Aggregator server | Not started |
| [W12](./w12_mcp_at_scale_code_execution/) | 08 Feb | MCP at scale: tool search, programmatic tool calling, code execution | Enterprise Tool Hub - multi-server MCP host for 150+ tools | Not started |
| [W13](./w13_agent_security_red_team/) | 15 Feb | Agent & MCP security | Red Team Report - attacking and hardening my own agents | Not started |
| [W14](./w14_claude_code_mastery_1/) | 22 Feb | Claude Code mastery I | Legacy Rescue - modernise a messy lending codebase | Not started |
| [W15](./w15_claude_code_mastery_2/) | 01 Mar | Claude Code mastery II | Team Plugin Marketplace for a lending analytics team | Not started |
| [W16](./w16_agent_sdk/) | 08 Mar | Claude Agent SDK | UnderwriteCopilot - an Agent SDK underwriting agent | Not started |
| [W17](./w17_skills_managed_agents/) | 15 Mar | Agent Skills & Managed Agents | Early Warning Agent - BFSI skill pack + scheduled Managed Agent | Not started |
| [W18](./w18_advanced_agent_evals/) | 22 Mar | Advanced agent evals | LendBench - reliability benchmark for a loan-servicing agent | Not started |
| [W19](./w19_observability_cost_latency/) | 29 Mar | Observability, cost & latency | CostCutter - halve agent run-cost without losing quality | Not started |
| [W20](./w20_governance_guardrails/) | 05 Apr | Guardrails & BFSI governance | Governed Underwriting - guardrails + model-risk dossier | Not started |
| [W21](./w21_computer_browser_use/) | 12 Apr | Computer use & browser use | PortalPilot - GUI agent for a legacy loan-origination portal | Not started |
| [W22](./w22_capstone_build/) | 19 Apr | Capstone I: design & build | LendingOS Copilot | Not started |
| [W23](./w23_capstone_ship/) | 26 Apr | Capstone II: harden, evaluate, demo | LendingOS Copilot - ship it | Not started |
| [W24](./w24_final_assessment/) | 03 May | Final assessment | Portfolio wrap-up | Not started |

## Running the code

```
uv sync                  # install dependencies
cp .env.example .env     # then put your API key in .env
uv run w00_setup/hello.py
cd w01_api_foundations/claudecli_project && uv run python -m claudecli   # W01: ClaudeCLI
```

Each week's folder has its own README with what was built, how it was evaluated and the design decisions.
