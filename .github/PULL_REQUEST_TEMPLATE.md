## Summary

- What changed and why?

## Related Issue / Evolution Task

- Closes #

## Agent-First & Production Invariants Checklist

- [ ] **Dual-Engine Law preserved**: No LLM hand-calculated scheduling; mathematical constraints live in `src/aps_agent_foundry/solver/`.
- [ ] **ERP Safety preserved**: All ERP queries remain read-only by default; any write-back tool enforces `needs_approval=True`.
- [ ] **Docs & Map synced**: Updated `docs/REPO_MAP.md` (and `docs/adr/` if an architectural decision changed).
- [ ] **Evals & Tests updated**: Added/updated deterministic test cases in `tests/` and `evals/scheduling_scenarios.json`.
- [ ] **Local Quality Gates Passed**:
  - [ ] `uv run ruff check .`
  - [ ] `uv run pytest -v`
  - [ ] `uv run python scripts/verify_repo.py`
  - [ ] `uv run python examples/01_offline_solver_demo.py`
