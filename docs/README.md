# 文档中心 · 跟一盘线缆读源码

[仓库首页](../README.md) / 文档中心

`CBL-02` 是一盘 200 米的急单，承诺交期为上午 11:30。要解释它为什么迟交，先找数据，再找机台上的时间块。

| 追踪步骤 | 在样例中寻找 | 进入实现 |
| --- | --- | --- |
| 接单 | 数量 200 米，指定单盘 200 米，规格 `FLEX-B` | [七张原始 CSV](../data/sample_factory/cable/) → [导入与类型转换](../src/aps_agent_foundry/connectors/cable_files.py) |
| 齐套 | 每米耗用 6 米线芯，600 米现货，另有 600 米确认 08:45 到货 | [物料核算](../src/aps_agent_foundry/services/kitting.py) |
| 建模 | 每道工序的机台、线速、准备工时、班次与冻结 | [分钟级模型](../src/aps_agent_foundry/schemas.py) → [CP-SAT](../src/aps_agent_foundry/solver/ortools_aps.py) |
| 复核 | 按工单、盘号和工序逐项核验机台、时长、时间窗和物料 | [独立校验器](../src/aps_agent_foundry/solver/validator.py) |
| 解释与审阅 | 对比正常、提权、检修、检修并提权四个情景 | [对照实验](02-tutorials/rescheduling-lab.md) · [工作台操作](02-tutorials/planner-workbench.md) |

## 适合第一次动手的顺序

1. 开[本地工作台](02-tutorials/planner-workbench.md)，在甘特图上找到 02 单第一盘的三道工序。
2. 用[SDK 教程](02-tutorials/openai-agents-sdk-zero-to-one.md)把一句检修要求变成待确认条件。没有模型账号也可用表单与 MCP 客户端。
3. 按[选型指南](04-ecosystem/mcp-tools-skills-decision-guide.md)比较进程内和 stdio 接口，再查看[回归样例](../evals/README.md)如何判定结果。

## 从学习转入现场

与计划主管先做[首访](00-discovery/enterprise-interview-and-scoping-handbook.md)，与物控、工艺和 IT 填[核查表](00-discovery/field-checklists.md)，按[导入契约](03-integrations/kingdee-erp-mes-and-ortools.md)收集同一时点资料。试运行使用[评测与十次配对记录](04-ecosystem/evals-guardrails-observability.md)，技术评审使用[系统蓝图](01-architecture/kingdee-aps-blueprint.md)和[决策索引](adr/README.md)。

[30 天学习与官方资料](05-learning-path/official-resources-and-30day-plan.md) · [源码与测试地图](REPO_MAP.md) · [维护工作流](EVOLUTION.md)
