## 变更与原因

说明使用场景、受影响的入口以及关联 Issue。

## 核对范围

- 排程规则或护栏变更对应的实现、独立校验及回归场景
- ERP 查询权限、写回审批和脱敏数据
- 新增或移动文件对应的仓库地图条目，用户可见变更对应的变更记录

请写明本次适用的项目及其验证结果。

## 本地验证

- [ ] `uv run ruff check .`
- [ ] `uv run pytest -v`
- [ ] `uv run python scripts/verify_repo.py`
- [ ] `uv run python examples/01_offline_solver_demo.py`
