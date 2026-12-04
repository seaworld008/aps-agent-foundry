# 贡献指南

[仓库首页](README.md) / 贡献指南

从 `main` 创建 `feat/<scope>`、`fix/<scope>`、`docs/<scope>` 或 `chore/<scope>` 分支。安装依赖后，按[仓库地图](docs/REPO_MAP.md)定位要改的模块和对应测试。

```bash
git switch main
git pull --ff-only origin main
git switch -c docs/reading-path
uv sync --dev
```

## 提交前核对

- 排程计算集中在求解器，由独立验证器复核。新的约束或护栏规则须配套确定性场景和测试。
- ERP 默认只读。写回工具必须经人工审批。样例数据需脱敏，本地凭据保存在版本控制之外。
- Python 文本读写显式指定 `encoding="utf-8"`。新增、移动或重命名模块、文档、示例或评测时同步更新仓库地图。
- 用户可见变更写入 [CHANGELOG](CHANGELOG.md) 的 Unreleased 部分。架构变化记录在 [ADR](docs/adr/README.md)。

## 运行与 CI 相同的四项检查

```bash
uv run ruff check .
uv run pytest -v
uv run python scripts/verify_repo.py
uv run python examples/01_offline_solver_demo.py
```

使用 Conventional Commits，例如 `docs: clarify scheduling examples` 或 `fix(solver): validate frozen operations`。按模板向 `main` 提交 PR，写明变更范围与验证结果，CI 通过后 squash 合并。[PR 模板](.github/PULL_REQUEST_TEMPLATE.md) · [CI 工作流](.github/workflows/ci.yml) · [完整维护契约](AGENTS.md)
