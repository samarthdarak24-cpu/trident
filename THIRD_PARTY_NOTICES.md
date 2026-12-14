# Third-Party Notices

## Repositories Cloned into `.references/`

| Repository | Purpose | License |
|---|---|---|
| `agent-guard` | Reference gateway implementation; studied for MCP interception, default-deny policy engine, approval workflow, and audit logging. | Apache-2.0 |
| `smolagents` | Reference AI agent framework; studied for structured tools and model-provider options. Compared with LangGraph; preferred LangGraph for durable pause-and-resume approvals. | Apache-2.0 |
| `mcp-python-sdk` | MCP Python SDK for tool discovery and standardized tool communication. Used as optional adapter; does not replace authorization, risk checks, or execution enforcement. | MIT |

## Included Dependencies (from `backend/pyproject.toml` / `client/package.json`)

| Package | Version | License |
|---|---|---|
| `fastapi` | latest | MIT |
| `langchain-ai/langgraph` | 1.2.14 | MIT |
| `langchain-core` | 1.6.7 | MIT |
| `langchain-anthropic` | 1.7.5 | Apache-2.0 |
| `pydantic-ai` | 2.64.0 | Apache-2.0 |
| `mcp` | 2.3.0 | MIT |
| `openai` | 3.42.0 | Apache-2.0 |
| `react` | 18.3.1 | MIT |
| `react-dom` | 18.3.1 | MIT |
| `vite` | 6.0.7 | MIT |
| `tailwindcss` | 3.4.17 | MIT |
| `framer-motion` | 11.15.0 | MIT |
| `lucide-react` | 0.469.0 | Apache-2.0 |

## Optional / Not Installed

| Package | Reason |
|---|---|
| `langchain_openai` | Not installed in this environment; live LLM mode requires `OPENAI_API_KEY` and `pip install "backend[langgraph-openai]"`. |
| `agent-governance-toolkit-core` | AGT adapter verified in an isolated venv; AIGuard's native evaluator remains authoritative. |
| `opa` | Binary not installed; native deterministic evaluator remains authoritative. |

## Attribution

- Project icons and design tokens referenced from the Finexy design system (coral `#C4421B`/`#E55A31`, charcoal `#18181B`).
- Lucide React icons for the UI (`lucide-react` 0.469.0, Apache-2.0).
- Vite and React documentation for build tooling.

No copyrighted source code from the reference repositories has been copied into this project. All reused concepts and patterns have been re-implemented to be framework-agnostic and consistent with the AIGuard architecture.

## External Data

- Synthetic customer records and email simulator are used throughout; no production customer information is present.
- All audit events, approval records, and execution logs are derived from the synthetic demo database.