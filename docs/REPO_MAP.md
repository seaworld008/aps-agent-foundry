# Repository Map (`docs/REPO_MAP.md`)

> Living 1-hop directory & ownership index for humans and AI coding agents. Update this file in the same PR whenever any module, document, example, or eval is added, moved, or removed.

## 1. Root Governance & Tooling

| Path | Purpose | Maintainer Contract |
| :--- | :--- | :--- |
| `README.md` | Project showcase, Dual-Engine diagram, Quickstart A/B, learning map | Keep quickstart commands runnable and tested in CI |
| `AGENTS.md` | Canonical Agent-First contract (invariants, commands, PR rules) | Strictly `<= 200` lines (enforced by `scripts/verify_repo.py`) |
| `CLAUDE.md` | Thin shim pointing Claude Code to `AGENTS.md` | Never duplicate rules from `AGENTS.md` |
| `.github/copilot-instructions.md` | Thin shim pointing Copilot to `AGENTS.md` | Never duplicate rules from `AGENTS.md` |
| `pyproject.toml` | Package definition, `uv`/PEP 621 dependencies, Ruff & Pytest rules | Requires Python `>= 3.11` |
| `.env.example` | Sanitized environment variable template (OpenAI, compatible LLM, Kingdee) | Never put real credentials here |
| `CHANGELOG.md` | Keep a Changelog + SemVer release history | Update `[Unreleased]` on every functional PR |
| `CONTRIBUTING.md` | Dual human + AI agent contribution workflow | Keep aligned with CI gates |
| `LICENSE` | MIT License | Copyright (c) 2026 SeaWorld |

## 2. Documentation & Architecture Decisions (`docs/`)

| Path | Audience | Topic |
| :--- | :--- | :--- |
| `docs/REPO_MAP.md` | Humans & Agents | This living map of all files and module boundaries |
| `docs/EVOLUTION.md` | Agents & Maintainers | Playbook for evolving connectors, solver constraints, MCP tools, and docs safely |
| `docs/00-discovery/enterprise-interview-and-scoping-handbook.md` | Sales, PMC, IT & Devs | Stage 0 field discovery: 12 P0 + 30 BIZ + 16 IT checks, Route A/B/C/D, rule cards, templates |
| `docs/01-architecture/kingdee-aps-blueprint.md` | Business & Architects | End-to-end blueprint, Dual-Engine law, 9-state plan lifecycle, publish safeguards |
| `docs/02-tutorials/openai-agents-sdk-zero-to-one.md` | Beginners & Devs | Zero-to-one OpenAI Agents SDK 6-building-block tutorial + domestic LLM setup |
| `docs/03-integrations/kingdee-erp-mes-and-ortools.md` | ERP/MES & Backend Devs | Kingdee version matrix, K/3 Cloud field dictionary, paginated client, MCP, OR-Tools |
| `docs/04-ecosystem/mcp-tools-skills-decision-guide.md` | Architects & Learners | When to choose `@function_tool` vs MCP vs Agent Skills vs Code Sandbox vs RAG vs Multi-Agent/A2A |
| `docs/04-ecosystem/evals-guardrails-observability.md` | Production Engineers | Evals, layered guardrails, HITL approval, Tracing & cost budgeting |
| `docs/05-learning-path/official-resources-and-30day-plan.md` | Learners | Plain-language 20-term glossary, curated official URLs, 30-day execution checklist |
| `docs/adr/ADR-001-dual-engine-llm-plus-ortools.md` | Architects & Agents | Why LLM never hand-calculates schedules and delegates to OR-Tools CP-SAT |
| `docs/adr/ADR-002-canonical-staging-schema-and-mcp.md` | Architects & Agents | Why local `FactorySnapshot` staging + MCP decouples ERP vendors and protects ERP DBs |
| `docs/adr/ADR-003-human-in-the-loop-erp-writeback.md` | Security & Agents | Why ERP accounts are read-only by default and write-backs require `needs_approval=True` |
| `docs/adr/ADR-004-plan-lifecycle-freeze-and-idempotent-publish.md` | Architects & Agents | Approved objective profiles, `R-FREEZE-001` freeze locks, 5-state CP-SAT honesty & idempotent publish |

## 3. Core Python Package (`src/aps_agent_foundry/`)

| Module | Responsibility | External Boundaries / Invariants |
| :--- | :--- | :--- |
| `src/aps_agent_foundry/__init__.py` | Package version (`__version__`) | No side effects on import |
| `src/aps_agent_foundry/config.py` | `.env` loader + `build_model()` for OpenAI / compatible LLMs | Auto-disables OpenAI trace upload if custom endpoint without `OPENAI_API_KEY` |
| `src/aps_agent_foundry/schemas.py` | Canonical Pydantic v2 domain & schedule schemas | Vendor-agnostic; zero raw Kingdee field names |
| `src/aps_agent_foundry/connectors/base.py` | `ERPConnector` protocol (`load_snapshot`) | All ERP/MES/Excel sources implement this interface |
| `src/aps_agent_foundry/connectors/sample_factory.py` | Loads sanitized JSON fixtures from `data/sample_factory/` | Explicit `encoding="utf-8"` |
| `src/aps_agent_foundry/connectors/kingdee_k3cloud.py` | Paginated read-only Kingdee K/3 Cloud WebAPI collector | Injects `requests.Session` for unit testing; read-only queries |
| `src/aps_agent_foundry/services/data_health.py` | Pre-scheduling data health auditor | Isolates missing routing/BOM/qty anomalies before solver runs |
| `src/aps_agent_foundry/services/kitting.py` | Priority-aware material kitting & incoming PO arrival calculator | Outputs deterministic `earliest_start_hour` per order |
| `src/aps_agent_foundry/solver/ortools_aps.py` | Google OR-Tools CP-SAT multi-stage scheduling engine | Enforces material readiness, step sequence, downtime blocks, `NoOverlap` |
| `src/aps_agent_foundry/solver/validator.py` | Independent deterministic mathematical schedule verifier | Re-verifies zero overlap, precedence, kitting, maintenance, completeness |
| `src/aps_agent_foundry/mcp_server/erp_mes_mcp.py` | MCP v2 `MCPServer` exposing 4 read-only APS tools (`stdio` / `streamable-http`) | Explicit `ToolAnnotations(readOnlyHint=True, destructiveHint=False)` |
| `src/aps_agent_foundry/agents/tools.py` | `@function_tool` wrappers + `needs_approval=True` ERP write-back guard | Simulated safe dry-run write-back with audit payload |
| `src/aps_agent_foundry/agents/guardrails.py` | Input scope/SQLi guardrail + output safety audit guardrail | Blocks destructive SQL & fabricated unapproved write claims |
| `src/aps_agent_foundry/agents/orchestrator.py` | Multi-agent Manager Pattern (`create_aps_agent_team`) | 1 Supervisor + 3 Specialists via `as_tool()` + guardrails |

## 4. Data, Examples, Evals, Tests, Scripts & CI

| Path | Purpose |
| :--- | :--- |
| `data/sample_factory/orders.json` | 5 sample manufacturing orders (including 1 intentional dirty-data record `MO20261205`) |
| `data/sample_factory/bom_and_inventory.json` | Sample BOM lines, warehouse stock, and incoming PO arrivals |
| `data/sample_factory/machines_and_routing.json` | Sample multi-stage machine routings and shift horizon |
| `examples/01_offline_solver_demo.py` | Zero-API-key end-to-end health check, kitting, OR-Tools solve & validation demo |
| `examples/02_mini_aps_agent.py` | Multi-turn OpenAI Agents SDK + `SQLiteSession` APS orchestrator demo |
| `examples/03_hitl_approval_flow.py` | Interactive `needs_approval=True` interruption & `RunState` resume demo |
| `examples/04_mcp_client_demo.py` | `MCPServerStdio` connecting OpenAI Agents SDK to `erp_mes_mcp.py` |
| `evals/README.md` | Evaluation methodology & scenario schema guide |
| `evals/scheduling_scenarios.json` | 10 regression scenarios (solver feasibility, freeze locks, profiles, rush priority, downtime, guardrails) |
| `tests/test_data_health_and_kitting.py` | Unit tests for dirty-data isolation & kitting allocation |
| `tests/test_ortools_solver.py` | Unit tests for OR-Tools constraints, infeasibility & validator bug detection |
| `tests/test_kingdee_connector.py` | Unit tests for Kingdee auth, pagination & error handling (mocked HTTP) |
| `tests/test_agent_wiring_and_hitl.py` | Offline unit tests for Agent wiring, `needs_approval=True`, guardrails & FastMCP tools |
| `tests/test_eval_scenarios.py` | Parametrized regression suite driven by `evals/scheduling_scenarios.json` |
| `scripts/verify_repo.py` | Automated repo health gate (`AGENTS.md` size, link integrity, py_compile, sample schema) |
| `.github/workflows/ci.yml` | GitHub Actions pipeline running `ruff`, `pytest`, `verify_repo.py`, and `01_offline_solver_demo.py` |
