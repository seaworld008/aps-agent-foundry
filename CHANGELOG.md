# Changelog

All notable changes to **aps-agent-foundry** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Added a local high-flex cable planning workbench with Excel/CSV imports, minute-based continuous-reel scheduling, independent validation, SVG and CSV outputs, and a reproducible field trial guide.
- Added snapshot-bound language extraction, an approval-gated simulation, and read-only MCP tools for comparing cable plans.

### Fixed

- Block exhausted supply even with overtime, and map actual Kingdee due dates and remaining quantities in read-only ingestion.
- The default MCP entry opens the cable pilot. The hourly teaching service is available as `aps-legacy-mcp`.

### Changed

- Centered the system architecture diagram in the README.

- Added a scalable SVG version of the README schedule comparison and its matching CSV of operations and downtime.
- Expanded the README into an illustrated introduction for learners, planners and engineers. Added architecture, scheduling and approval diagrams, a reproducible five-scenario lab, and worked examples in the field and engineering guides.

- 2026-12-04 · Reorganized the Chinese documentation around the offline scheduling case, with a solver-generated Gantt chart, a reading guide, a source and test map, and separate field checklists for workshop use.
- Clarified the Kingdee collector's three source forms and placeholder mappings, the solver's objective profiles, and the scope of approval and in-memory publish receipts.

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
