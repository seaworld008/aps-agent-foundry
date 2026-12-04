# Contributing to APS Agent Foundry (`CONTRIBUTING.md`)

欢迎人类开发者与 AI 编码智能体（Coding Agents）共同维护与演进本仓库！

本仓库采用 **Human-Readable & Agent-First（人类易读、Agent 优先维护）** 工程标准。无论你是提交 Bug 修复的工程师，还是受托扩展新 ERP 连接器的 AI Agent，请遵循以下规范。

---

## 1. 核心铁律（提交前自检）

1. **双引擎红线**：绝不让大模型心算排产时间，任何排程数学计算必须放在 `src/aps_agent_foundry/solver/` 中，并由 `validator.py` 独立校验。
2. **ERP 安全红线**：金蝶/用友/SAP/MES 连接器默认只读；任何写回操作工具必须设置 `needs_approval=True`（HITL 人工审批）。
3. **跨平台编码**：所有文件读写必须显式指定 `encoding="utf-8"`。
4. **文档同步**：新增模块、示例或文档时，必须同步更新 [`docs/REPO_MAP.md`](docs/REPO_MAP.md)。

---

## 2. 标准开发与提交流程

### 第一步：拉取最新主干并创建规范分支
```bash
git checkout main
git pull --ff-only origin main
git checkout -b feat/your-feature-name   # 或 fix/xxx, docs/xxx, eval/xxx
```

### 第二步：使用 `uv` 搭建开发环境
```bash
uv sync --dev
```

### 第三步：遵循 Conventional Commits 提交规范
* `feat(connector): add kingdee cosmic REST collector` —— 新功能（触发 MINOR 版本升级）
* `fix(solver): handle zero-duration setup task cleanly` —— Bug 修复（触发 PATCH 版本升级）
* `docs(ecosystem): update MCP streamable-http example` —— 纯文档改进
* `eval(scenarios): add multi-shift overtime test case` —— 新增评测用例
* `chore(ci): bump ruff version` —— 构建/CI/杂项

### 第四步：运行本地全套质量门禁（缺一不可）
```bash
uv run ruff check .
uv run pytest -v
uv run python scripts/verify_repo.py
uv run python examples/01_offline_solver_demo.py
```

### 第五步：发起 Pull Request
提交 PR 时请完整填写 [`.github/PULL_REQUEST_TEMPLATE.md`](.github/PULL_REQUEST_TEMPLATE.md) 中的检查清单，等待 GitHub Actions CI 全部变绿后再合并。

---

## 3. 给 AI Coding Agent 的特别协作指南

如果你是正在执行本仓库 Issue 的 AI Agent：
1. 先读根目录 [`AGENTS.md`](AGENTS.md) 与 [`docs/REPO_MAP.md`](docs/REPO_MAP.md)，再阅读 [`docs/EVOLUTION.md`](docs/EVOLUTION.md)。
2. 严禁把长篇大论写进 `AGENTS.md`（必须严格控制在 200 行以内，由 `scripts/verify_repo.py` 强制门禁校验）。
3. 遇到重大架构选型变更时，请在 `docs/adr/` 新增一份 `ADR-00X-*.md` 架构决策记录。
