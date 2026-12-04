# 仓库地图

[仓库首页](../README.md) / [文档中心](README.md) / 文件与职责

学习顺序见[文档中心](README.md)。要追踪一次调用或评估某项修改，用下表查找实现和验证入口。新增、移动或重命名模块、文档、示例、评测文件时，同步更新本页。

首页的[行业与技术能力徽章](assets/badges/)使用仓库内的静态 SVG，分别链接到方法说明、实战或实现。

## 当前代表案例 · 机器人高柔电缆试点入口

| 交付物 | 源码与证据 |
| --- | --- |
| 本地工作台 | [HTTP 服务](../src/aps_agent_foundry/webapp.py)、[页面](../src/aps_agent_foundry/static/planner.html)、[样式](../src/aps_agent_foundry/static/planner.css)、[交互与导出](../src/aps_agent_foundry/static/planner.js)、[操作手册](02-tutorials/planner-workbench.md)、[实机截图](assets/cable-workbench.png) |
| 七表输入 | [模拟工厂 CSV](../data/sample_factory/cable/)、[Excel 与 ZIP 读取器](../src/aps_agent_foundry/connectors/cable_files.py)、[文件导入测试](../tests/test_cable_files.py)、[工作台接口验证](../tests/test_workbench.py) |
| 共用计算入口 | [数据契约](../src/aps_agent_foundry/schemas.py)、[当前快照与结果摘要](../src/aps_agent_foundry/services/cable_run.py)、[求解器](../src/aps_agent_foundry/solver/ortools_aps.py)、[独立校验](../src/aps_agent_foundry/solver/validator.py) |
| 模型与协议 | [参数解析和模拟签收](../src/aps_agent_foundry/agents/cable_agent.py)、[MCP 工具](../src/aps_agent_foundry/mcp_server/cable_mcp.py)、[模型契约测试](../tests/test_cable_agent.py) |
| 结果复现 | [甘特图与 CSV 导出脚本](../scripts/export_cable_figures.py)、[交付盘决策](adr/ADR-005-cable-reels-and-local-trials.md) |

## 源码与测试

| 职责 | 实现 | 从哪里验证 |
| --- | --- | --- |
| 包与配置 | [包版本](../src/aps_agent_foundry/__init__.py)、[模型与环境变量](../src/aps_agent_foundry/config.py)、[配置模板](../.env.example) | [对话示例](../examples/02_mini_aps_agent.py) |
| 领域模型 | [快照、齐套、约束、计划与回执](../src/aps_agent_foundry/schemas.py) | [标准样例](../data/sample_factory/)、[快照加载检查](../scripts/verify_repo.py) |
| 读取数据 | [连接器协议](../src/aps_agent_foundry/connectors/base.py)、[本地 JSON](../src/aps_agent_foundry/connectors/sample_factory.py)、[金蝶 K/3 Cloud](../src/aps_agent_foundry/connectors/kingdee_k3cloud.py) | [模拟 HTTP 响应与分页测试](../tests/test_kingdee_connector.py) |
| 准备求解 | [主数据体检](../src/aps_agent_foundry/services/data_health.py)、[物料齐套分配](../src/aps_agent_foundry/services/kitting.py) | [体检与等料测试](../tests/test_data_health_and_kitting.py) |
| 计算与复核 | [CP-SAT 求解器](../src/aps_agent_foundry/solver/ortools_aps.py)、[独立校验器](../src/aps_agent_foundry/solver/validator.py) | [冻结、停机、机台重叠与状态测试](../tests/test_ortools_solver.py) |
| 小时模型兼容编排 | [团队与委派](../src/aps_agent_foundry/agents/orchestrator.py)、[函数工具与模拟回执](../src/aps_agent_foundry/agents/tools.py)、[输入输出护栏](../src/aps_agent_foundry/agents/guardrails.py) | [工具注册、审批标记与幂等测试](../tests/test_agent_wiring_and_hitl.py) |
| 小时模型兼容 MCP | [MCP 服务与 CLI](../src/aps_agent_foundry/mcp_server/erp_mes_mcp.py) | [注册与调用验证](../tests/test_agent_wiring_and_hitl.py) |
| 场景回归 | [评测说明](../evals/README.md)、[场景输入与预期](../evals/scheduling_scenarios.json) | [参数化测试](../tests/test_eval_scenarios.py) |

## 数据、示例与插图

- **旧版小时案例**　[历史离线程序](../examples/legacy_offline_solver.py)。快照输入包括　[订单与排程零点标识](../data/sample_factory/orders.json)、[BOM 与库存](../data/sample_factory/bom_and_inventory.json)、[机台与工艺路线](../data/sample_factory/machines_and_routing.json)。
- **离线入口**　[示例 01](../examples/01_offline_solver_demo.py)运行基线和重排，检查两版复核结果。
- **排产对照图**　[SVG 矢量图](assets/schedule-comparison.svg)、[CSV 工序与检修明细](assets/schedule-comparison.csv)和 [PNG 图](assets/schedule-comparison.png)对应同一次运行。CSV 的开始与结束均为相对排产零点的小时数，区间含开始、不含结束。
- **模型入口**　[示例 02 · 提取、确认与解释](../examples/02_mini_aps_agent.py)、[示例 03 · 人工审批](../examples/03_hitl_approval_flow.py)、[示例 04 · MCP 客户端](../examples/04_mcp_client_demo.py)。

## 文档目录

首页的三张流程图来自相应专题的 Mermaid 源图。更新业务流程时同步核对图和正文。

| 首页插图 | 源图与详细说明 |
| --- | --- |
| [系统架构](assets/scheduling-architecture.svg) | [系统蓝图](01-architecture/kingdee-aps-blueprint.md) |
| [急单工序流程](assets/rush-order-flow.svg) | [分钟级重排实验](02-tutorials/rescheduling-lab.md) |
| [批准或拒绝写回](assets/approval-sequence.svg) | [Agents SDK 教程](02-tutorials/openai-agents-sdk-zero-to-one.md) |

| 位置 | 内容 |
| --- | --- |
| [文档中心](README.md) | 阅读路径及一张订单的源码追踪 |
| [现场访谈](00-discovery/enterprise-interview-and-scoping-handbook.md) · [专题核查表](00-discovery/field-checklists.md) | 首访 12 问、四种路线、业务与 IT 证据、规则卡、责任分工 |
| [系统架构](01-architecture/kingdee-aps-blueprint.md) | 数据流、求解与审批边界、试点规划 |
| [SDK 教程](02-tutorials/openai-agents-sdk-zero-to-one.md) | 工具、结构化条件、多轮运行与审批 |
| [数据与求解](03-integrations/kingdee-erp-mes-and-ortools.md) | 金蝶映射、MCP、约束和目标函数 |
| [选型](04-ecosystem/mcp-tools-skills-decision-guide.md) · [评测与追踪](04-ecosystem/evals-guardrails-observability.md) | 接口选择、质量指标与发布验证 |
| [学习计划](05-learning-path/official-resources-and-30day-plan.md) | 术语、官方资料与 30 天练习 |
| [决策索引](adr/README.md) | [双引擎](adr/ADR-001-dual-engine-llm-plus-ortools.md)、[快照与 MCP](adr/ADR-002-canonical-staging-schema-and-mcp.md)、[审批](adr/ADR-003-human-in-the-loop-erp-writeback.md)、[冻结与发布](adr/ADR-004-plan-lifecycle-freeze-and-idempotent-publish.md) |
| [维护工作流](EVOLUTION.md) | 扩展连接器、修改规则、升级依赖和验收 |

## 工程与协作入口

| 文件 | 用途 |
| --- | --- |
| [AGENTS.md](../AGENTS.md) · [Claude](../CLAUDE.md) · [Copilot](../.github/copilot-instructions.md) | 项目约束与编码助手入口 |
| [贡献指南](../CONTRIBUTING.md) · [PR 模板](../.github/PULL_REQUEST_TEMPLATE.md) | 分支、提交、变更说明与检查命令 |
| [Agent 任务模板](../.github/ISSUE_TEMPLATE/agent_evolution_task.md) · [集成需求模板](../.github/ISSUE_TEMPLATE/feature_or_connector.md) | 描述业务场景和验收条件 |
| [包定义](../pyproject.toml) · [依赖锁](../uv.lock) | Python 环境、CLI 和开发工具 |
| [仓库检查](../scripts/verify_repo.py) · [CI 工作流](../.github/workflows/ci.yml) | 文档路径、编译、快照加载和离线执行 |
| [变更记录](../CHANGELOG.md) · [许可证](../LICENSE) | 版本历史与 MIT 许可 |
