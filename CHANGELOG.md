# Changelog

All notable changes to **aps-agent-foundry** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [2.0.0] - 2026-12-04

### Changed

- Positioned APS Agent Foundry as a manufacturing scheduling agent project. Its representative case is high-flex cable for industrial robots. The README and documentation connect the reusable workflow to a runnable pilot.
- **MCP migration:** `aps-mcp` now serves the minute-based cable pilot. Clients that use the v1 hourly tools should change the server command to `aps-legacy-mcp`. The former offline demo is available as `examples/legacy_offline_solver.py`.

### Added

- Local planning workbench, Excel and CSV ZIP imports, continuous-reel scheduling, shift and downtime constraints, and independently checked plans.
- Snapshot-bound language extraction, simulated human approval and read-only MCP scenario comparison.
- Illustrated tutorials, reproducible experiments, vector diagrams with CSV data, and field worksheets for shadow trials.
- Locally hosted capability badges link manufacturing APS, material readiness, rush-order rescheduling, natural-language extraction, CP-SAT solving and independent validation to the relevant guides and code.

### Fixed

- Orders with insufficient stock and inbound supply stay blocked during overtime.
- The read-only Kingdee collector uses actual due dates and remaining quantities.

## [1.0.0] - 2026-12-04

### Added
- **Agent-First Control Plane**: Added `AGENTS.md`, thin `CLAUDE.md` & `.github/copilot-instructions.md` shims, `docs/REPO_MAP.md`, `docs/EVOLUTION.md`, and formal ADRs (`ADR-001` through `ADR-004`).
- **Complete Chinese-First Documentation Playbook (`docs/`)**:
  - `00-discovery/enterprise-interview-and-scoping-handbook.md`: Stage 0 field discovery playbook with 12 P0 first-visit questions, 30 production business questions, 16 IT checks, Route A/B/C/D decision criteria, rule cards (`R-BATCH-001`, `R-FREEZE-001`), and fillable interview templates.
  - `01-architecture/kingdee-aps-blueprint.md`: Dual-engine (LLM + OR-Tools) industrial scheduling blueprint, 5-element ERP/MES data map, 9-state plan lifecycle, publish safeguards, and 12-week rollout roadmap.
  - `02-tutorials/openai-agents-sdk-zero-to-one.md`: Beginner-friendly 6-building-block tutorial for OpenAI Agents SDK + domestic LLM compatibility.
  - `03-integrations/kingdee-erp-mes-and-ortools.md`: Kingdee product matrix, K/3 Cloud `PRD_MO` / `ENG_BOM` / `ENG_Route` / `STK_Inventory` / `PUR_PurchaseOrder` dictionary, paginated client, MCP bridge, and OR-Tools CP-SAT modeling guide.
  - `04-ecosystem/mcp-tools-skills-decision-guide.md`: Practical guide comparing Function Tools, MCP (`stdio` / `Streamable HTTP`), Agent Skills, Code Sandboxes, RAG vs SQL/API, and Multi-Agent/A2A patterns.
  - `04-ecosystem/evals-guardrails-observability.md`: Production engineering guide for deterministic + LLM evals, layered guardrails, HITL approval, tracing, and token cost control.
  - `05-learning-path/official-resources-and-30day-plan.md`: Plain-language glossary, curated official docs reading list, and 30-day execution plan.
- **Modular Python Reference Package (`src/aps_agent_foundry/`)**:
  - Pydantic v2 canonical factory models (`schemas.py`) and dual LLM provider support (`config.py`).
  - `SampleFactoryConnector` + `KingdeeK3CloudCollector` (paginated read-only WebAPI client) implementing `ERPConnector`.
  - Deterministic `data_health` checker and material `kitting` analyzer.
  - Google OR-Tools CP-SAT multi-stage scheduling solver (`ortools_aps.py`) supporting `R-FREEZE-001` frozen task locks, approved `objective_profile_id` profiles, honest 5-state CP-SAT semantics, and independent mathematical verifier (`validator.py`).
  - MCP v2 `MCPServer` (`erp_mes_mcp.py`) exposing 4 read-only annotated scheduling tools + perturbation metrics (`moved_orders`) over `stdio` / `streamable-http`.
  - OpenAI Agents SDK multi-agent team (`orchestrator.py`), HITL `needs_approval=True` idempotent ERP write-back guard (`tools.py`), and input/output guardrails (`guardrails.py`).
- **Runnable Examples, Evals, Tests & CI**:
  - 4 progressive runnable scripts in `examples/` (starting with zero-API-key offline solver demo).
  - 10 structured evaluation scenarios in `evals/scheduling_scenarios.json` verified by `tests/test_eval_scenarios.py`.
  - Unit & contract test suites in `tests/` + `scripts/verify_repo.py` governance gate + `.github/workflows/ci.yml`.
