---
name: Agent-First Evolution Task
about: Structured specification for an AI coding agent to safely evolve this repository.
title: "[Agent Task] <type>: <concise goal>"
labels: agent-task
---

## Objective
Clear single-sentence goal for the coding agent.

## Context Pointers (Load First)
- Read `AGENTS.md`
- Read `docs/REPO_MAP.md`
- Relevant module(s): `src/aps_agent_foundry/...`

## Invariants That Must Not Break
- Dual-Engine Law (LLM never hand-calculates schedule times)
- Read-only ERP default & `needs_approval=True` for write-backs
- `AGENTS.md` stays <= 200 lines

## Files Allowed / Expected to Change
- `...`

## Required Verification Commands
```bash
uv run ruff check .
uv run pytest -v
uv run python scripts/verify_repo.py
uv run python examples/01_offline_solver_demo.py
```
