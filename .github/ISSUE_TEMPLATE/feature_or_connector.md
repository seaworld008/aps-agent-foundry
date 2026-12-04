---
name: New ERP/MES Connector or Scheduling Feature
about: Propose a new Kingdee/MES/WMS data connector, MCP tool, or OR-Tools scheduling constraint.
title: "feat(scope): concise summary"
labels: enhancement
---

## Business Scenario
Describe the factory scheduling requirement (e.g., changeover/setup matrix, multi-plant routing, Kingdee Cosmic REST API).

## Target Systems & Fields
- System (Kingdee K/3 Cloud / Cosmic / MES / WMS):
- Forms / Endpoints (`PRD_MO`, `ENG_BOM`, etc.):
- Read-only or approval-gated write-back?

## Proposed Canonical Schema / Solver Impact
- `schemas.py` / `connectors/` / `solver/` / `mcp_server/`:

## Acceptance Criteria
- [ ] Unit tests with mocked upstream response
- [ ] Evaluation scenario added to `evals/scheduling_scenarios.json`
- [ ] `docs/REPO_MAP.md` updated
