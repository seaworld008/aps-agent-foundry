# AGENTS.md — Agent-First Maintenance & Evolution Contract

> Canonical repository instructions for AI coding agents (Codex, Claude Code, Antigravity, Copilot, Cursor). Keep this file under **200 lines**; place deep guides in `docs/` and load them on demand.

## 1. Repository Purpose
`aps-agent-foundry` is an **Agent-First Industrial Scheduling (APS)** reference repository and zero-to-one learning foundry built on **OpenAI Agents SDK (`openai-agents`)**, **MCP (`FastMCP`)**, **Kingdee ERP (`K/3 Cloud`)**, and **Google OR-Tools (`CP-SAT`)**. Its goal is reusable scheduling agents for manufacturing. The current representative case is high-flex cable for industrial robots. It serves two audiences equally well:
1. Human beginners & industrial engineers learning and deploying scheduling agents.
2. Autonomous coding agents evolving connectors, scheduling constraints, MCP tools, docs, and evals safely.

## 2. Hard Invariants (Never Violate)
1. **Dual-Engine Law**: LLMs MUST NEVER hand-calculate schedules. All scheduling math runs deterministically in `src/aps_agent_foundry/solver/ortools_aps.py` and is independently verified by `solver/validator.py`.
2. **ERP Read/Write Safety**: Kingdee connectors (`connectors/kingdee_k3cloud.py`) default to read-only `ExecuteBillQuery`. Any ERP/MES write-back tool MUST enforce `needs_approval=True` (`agents/tools.py`). Never write direct SQL `INSERT`/`UPDATE` statements against ERP tables.
3. **No Secret Leaks**: Never commit `.env`, API keys, customer tokens, or real factory credentials. Only commit sanitized fixtures in `data/sample_factory/`.
4. **Windows-Safe UTF-8**: Every Python `open()`/`read_text()`/`write_text()` call MUST explicitly specify `encoding="utf-8"`.
5. **No Silent Drift**: Whenever you add, move, or rename a module, doc, example, or eval file, update `docs/REPO_MAP.md` in the same PR.

## 3. Canonical Commands (`uv`)
```bash
uv sync --dev                                    # Install runtime + dev dependencies
uv run ruff check .                              # Lint & import hygiene (must exit 0)
uv run pytest -v                                 # Run unit + eval + wiring tests
uv run python scripts/verify_repo.py             # Governance, link, schema & compile gate
uv run python examples/01_offline_solver_demo.py # Zero-API-key offline solver smoke check
```

## 4. Progressive Disclosure Map
Load only what your current task needs instead of reading every file:
- **Learning paths and source walkthrough**: [docs/README.md](docs/README.md)
- **Full directory & ownership map**: [docs/REPO_MAP.md](docs/REPO_MAP.md)
- **How agents should evolve this repo**: [docs/EVOLUTION.md](docs/EVOLUTION.md)
- **Architecture decisions (ADRs)**: [docs/adr/](docs/adr/)
- **MCP / Tools / Skills / RAG decision guide**: [docs/04-ecosystem/mcp-tools-skills-decision-guide.md](docs/04-ecosystem/mcp-tools-skills-decision-guide.md)
- **Evals, Guardrails & Observability**: [docs/04-ecosystem/evals-guardrails-observability.md](docs/04-ecosystem/evals-guardrails-observability.md)

## 5. Architecture & Code Conventions
- **Python >= 3.11** with strict type hints and **Pydantic v2** schemas in `src/aps_agent_foundry/schemas.py`.
- **ERP Decoupling**: External systems implement `ERPConnector` (`connectors/base.py`) and normalize into `FactorySnapshot`. Solver & agents never depend on raw Kingdee field names (`FTreeEntity_FChildItemId`).
- **MCP Tool Design**: Tools in `mcp_server/erp_mes_mcp.py` use `MCPServer` (`mcp >= 2.0`, successor to `FastMCP`) with explicit `ToolAnnotations` (`readOnlyHint`, `destructiveHint`, `idempotentHint`). Keep tool count per Agent focused (< 15 tools).
- **Tests First for Solver & Guardrails**: Any new scheduling constraint or guardrail rule requires a deterministic regression case in `evals/scheduling_scenarios.json` and `tests/`.

## 6. PR & Release Workflow for Agents
1. Branch from `main`: `feat/<scope>`, `fix/<scope>`, `docs/<scope>`, or `chore/<scope>`.
2. Use **Conventional Commits** (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`).
3. Pass all 4 gates locally (`ruff check .`, `pytest -v`, `scripts/verify_repo.py`, `examples/01_offline_solver_demo.py`) before opening a PR.
4. Update `CHANGELOG.md` under `[Unreleased]` for user-visible features or fixes.
5. Open PR against `main`, confirm GitHub Actions CI passes green, squash-merge, and tag SemVer releases cleanly.
