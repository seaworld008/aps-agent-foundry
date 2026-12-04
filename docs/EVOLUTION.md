# Agent-First Evolution Playbook (`docs/EVOLUTION.md`)

> 本文档专门告诉未来的 **AI Coding Agent（以及接手项目的工程团队）**：如何在不破坏系统安全红线、不把上下文搞膨胀的前提下，持续把本仓库进化得越来越强。

---

## 1. 为什么本仓库叫 “Agent-First（智能体优先维护）”？

传统的开源仓库通常只考虑“人怎么读”，一旦交由 Coding Agent 改代码，往往发生三种灾难：
1. **指令散落、上下文过载**：规范写得又长又乱，Agent 读两眼就忘了最重要的业务红线。
2. **改了代码忘了改文档和评测**：新增一个约束或连接器，既没有更新目录地图，也没补回归用例。
3. **静默打破架构边界**：Agent 图省事，把金蝶原始字段硬编码进了算法模块，或者让大模型直接去算排程时间。

本仓库通过 **“三层上下文 + 四道确定性门禁”** 彻底解决上述问题：
* **入口极薄**：`AGENTS.md` 只保留不可违背的红线、常用命令和导航指针（严格 `<= 200` 行）。
* **按需加载**：`docs/REPO_MAP.md` 告诉 Agent 改哪个模块该看哪个文件；`docs/adr/` 告诉 Agent 历史上为什么这么定架构。
* **本地即验证**：不花一分钱大模型 API 费，4 条确定性命令就能验出代码规范、数学正确性、护栏逻辑、MCP 注册与文档死链。

---

## 2. 四类常见演进任务的标准作业流程（SOP）

### 场景 A：接入新的 ERP / MES 数据源（如金蝶云·苍穹 / 用友 U8 / 海康 WMS）
1. **读边界**：查看 `src/aps_agent_foundry/connectors/base.py` 与 `schemas.py`。
2. **实现适配器**：在 `src/aps_agent_foundry/connectors/` 下新建文件（例如 `kingdee_cosmic.py`），实现 `ERPConnector` 协议的 `load_snapshot() -> FactorySnapshot` 方法。
   * ✅ 必须通过依赖注入支持传入 `requests.Session` 或客户端对象，方便离线 Mock 测试。
   * ✅ 必须把对方系统的字段清洗映射到 `FactorySnapshot` 标准模型，严禁让下游 `solver/` 感知上游字段名。
   * ❌ 严禁任何直连 ERP 数据库执行 `INSERT/UPDATE/DELETE` 的代码。
3. **补测试与文档**：在 `tests/` 添加 Mock 单元测试，在 `docs/03-integrations/` 补充接入步骤，并更新 `docs/REPO_MAP.md`。

### 场景 B：给排产引擎增加新的工厂约束（如换模时间矩阵、双资源模具/技工约束）
1. **先确认是否违反 ADR-001**：所有约束计算必须写入 `src/aps_agent_foundry/solver/ortools_aps.py`，**绝不写进 Agent Prompt 里让模型猜**！
2. **同步升级独立验证器**：在 `src/aps_agent_foundry/solver/validator.py` 添加对应的数学独立校验规则（比如验证同模具是否发生重叠占用）。
3. **扩展参数契约**：在 `schemas.py` 的 `SchedulingConstraints` 中增加对应字段及清晰的中文/英文 `Field(description=...)`，以便 LLM 结构化提取。
4. **先写评测再合入**：在 `evals/scheduling_scenarios.json` 增加至少 1 个正向案例和 1 个边界冲突案例，确保 `tests/test_eval_scenarios.py` 全绿。

### 场景 C：跟踪升级 OpenAI Agents SDK 或 MCP 协议新特性
1. 当上游 `openai-agents` 或 `mcp` 发布重大版本升级时：
   * 先更新 `pyproject.toml` 版本下界并执行 `uv sync --dev`。
   * 检查 `src/aps_agent_foundry/agents/`（特别是 `needs_approval`、`RunState`、`Guardrails`、`MCPServerStdio`）及 `mcp_server/erp_mes_mcp.py` 是否有 API 签名变化。
   * 同步更新 `docs/02-tutorials/`、`docs/04-ecosystem/` 与 `CHANGELOG.md`。

### 场景 D：扩充评测集（Evals）与知识文档
1. 任何新增的排产规则、安全护栏边界或真实车间踩坑案例，优先沉淀到 `evals/scheduling_scenarios.json` 和 `docs/adr/`。
2. 编写跨文档链接后，务必运行 `uv run python scripts/verify_repo.py` 检查是否出现相对路径死链。

---

## 3. 演进防退化清单（Agent 提交 PR 前自检）

每次完成演进任务准备提交 PR 前，Coding Agent 必须实测以下全部命令均返回退出码 `0`：

```bash
uv run ruff check .
uv run pytest -v
uv run python scripts/verify_repo.py
uv run python examples/01_offline_solver_demo.py
```

如修改了任何架构边界（例如新增长期运行状态存储、引入新的回写渠道），必须按编号在 `docs/adr/` 新增一份 `ADR-00X-*.md` 记录决策背景、备选方案与取舍原因。
