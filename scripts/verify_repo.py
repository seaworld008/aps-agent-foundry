"""
scripts/verify_repo.py — Agent-First Repository Governance, Link, Schema & Compile Gate.

Run via:
  uv run python scripts/verify_repo.py
"""

from __future__ import annotations

import py_compile
import re
import sys
from pathlib import Path

from aps_agent_foundry.connectors.sample_factory import SampleFactoryConnector

REPO_ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "README.md",
    "AGENTS.md",
    "CLAUDE.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "pyproject.toml",
    ".env.example",
    ".github/copilot-instructions.md",
    ".github/workflows/ci.yml",
    ".github/PULL_REQUEST_TEMPLATE.md",
    "docs/README.md",
    "docs/REPO_MAP.md",
    "docs/EVOLUTION.md",
    "docs/02-tutorials/planner-workbench.md",
    "docs/adr/ADR-005-cable-reels-and-local-trials.md",
    "docs/assets/cable-workbench.png",
    "docs/assets/schedule-comparison.png",
    "docs/assets/schedule-comparison.svg",
    "docs/assets/schedule-comparison.csv",
    "docs/00-discovery/enterprise-interview-and-scoping-handbook.md",
    "docs/00-discovery/field-checklists.md",
    "docs/01-architecture/kingdee-aps-blueprint.md",
    "docs/02-tutorials/openai-agents-sdk-zero-to-one.md",
    "docs/02-tutorials/rescheduling-lab.md",
    "docs/03-integrations/kingdee-erp-mes-and-ortools.md",
    "docs/04-ecosystem/mcp-tools-skills-decision-guide.md",
    "docs/04-ecosystem/evals-guardrails-observability.md",
    "docs/05-learning-path/official-resources-and-30day-plan.md",
    "docs/adr/README.md",
    "docs/adr/ADR-001-dual-engine-llm-plus-ortools.md",
    "docs/adr/ADR-002-canonical-staging-schema-and-mcp.md",
    "docs/adr/ADR-003-human-in-the-loop-erp-writeback.md",
    "docs/adr/ADR-004-plan-lifecycle-freeze-and-idempotent-publish.md",
    "evals/scheduling_scenarios.json",
]

MAX_AGENTS_MD_LINES = 200
_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


def _configure_utf8_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def check_required_files() -> list[str]:
    failures: list[str] = []
    for rel in REQUIRED_FILES:
        if not (REPO_ROOT / rel).exists():
            failures.append(f"Missing required file: {rel}")
    return failures


def check_agents_md_size() -> list[str]:
    agents_path = REPO_ROOT / "AGENTS.md"
    if not agents_path.exists():
        return ["AGENTS.md does not exist"]
    lines = agents_path.read_text(encoding="utf-8").splitlines()
    if len(lines) > MAX_AGENTS_MD_LINES:
        return [
            f"AGENTS.md has {len(lines)} lines, exceeding anti-bloat limit {MAX_AGENTS_MD_LINES}"
        ]
    return []


def check_markdown_links() -> list[str]:
    failures: list[str] = []
    md_files = [
        REPO_ROOT / "README.md",
        REPO_ROOT / "AGENTS.md",
        REPO_ROOT / "CLAUDE.md",
        REPO_ROOT / "CONTRIBUTING.md",
        *sorted((REPO_ROOT / "docs").rglob("*.md")),
        *sorted((REPO_ROOT / "evals").rglob("*.md")),
    ]
    for md_path in md_files:
        if not md_path.exists():
            continue
        in_fence = False
        for line_no, line in enumerate(md_path.read_text(encoding="utf-8").splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("```") or stripped.startswith("````"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for match in _LINK_RE.finditer(line):
                target = match.group(1).strip()
                if not target or target.startswith(("#", "http://", "https://", "mailto:")):
                    continue
                rel_part = target.split("#", 1)[0].strip()
                if not rel_part:
                    continue
                resolved = (md_path.parent / rel_part).resolve()
                if not resolved.exists():
                    rel_doc = md_path.relative_to(REPO_ROOT)
                    failures.append(f"Broken link in {rel_doc}:{line_no} -> {target}")
    return failures


def check_python_compiles() -> list[str]:
    failures: list[str] = []
    roots = ["src", "examples", "tests", "scripts"]
    for root in roots:
        root_dir = REPO_ROOT / root
        if not root_dir.exists():
            continue
        for py_file in sorted(root_dir.rglob("*.py")):
            try:
                py_compile.compile(str(py_file), doraise=True)
            except py_compile.PyCompileError as exc:
                failures.append(f"Compile error in {py_file.relative_to(REPO_ROOT)}: {exc}")
    return failures


def check_sample_factory_schema() -> list[str]:
    try:
        snapshot = SampleFactoryConnector().load_snapshot()
        if not snapshot.orders or not snapshot.machines:
            return ["SampleFactoryConnector returned empty orders or machines"]
        return []
    except Exception as exc:  # pragma: no cover - gate error path
        return [f"SampleFactoryConnector schema validation failed: {exc}"]


def main() -> None:
    _configure_utf8_stdout()
    checks = [
        ("Required Governance & Docs", check_required_files),
        (f"AGENTS.md Anti-Bloat (<= {MAX_AGENTS_MD_LINES} lines)", check_agents_md_size),
        ("Markdown Relative Links Integrity", check_markdown_links),
        ("Python Bytecode Compile Check", check_python_compiles),
        ("Sample Factory Schema Validation", check_sample_factory_schema),
    ]

    all_failures: list[str] = []
    for label, fn in checks:
        errs = fn()
        if errs:
            print(f"[FAIL] {label}")
            for err in errs:
                print(f"  - {err}")
            all_failures.extend(errs)
        else:
            print(f"[PASS] {label}")

    if all_failures:
        print(f"\nRepository gate FAILED with {len(all_failures)} issue(s).")
        sys.exit(1)

    print("\nAll Agent-First repository governance checks PASSED.")


if __name__ == "__main__":
    main()
