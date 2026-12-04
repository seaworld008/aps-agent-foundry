# 文档中心

[仓库首页](../README.md) / 文档中心

第一次打开仓库，可以先跑[离线示例](../examples/01_offline_solver_demo.py)，再带着一个问题来读。下面各章可以独立使用。

## 阅读路径

| 主题 | 要回答的问题 | 配套材料 |
| --- | --- | --- |
| [现场访谈与试点定界](00-discovery/enterprise-interview-and-scoping-handbook.md) | 企业需要订单优先级、班次计划，还是设备级排程？ | [业务与 IT 核查表](00-discovery/field-checklists.md) |
| [系统蓝图](01-architecture/kingdee-aps-blueprint.md) | 从现场数据到计划员批准，哪些环节已经实现？ | [架构决策记录](adr/README.md) |
| [Agents SDK 教程](02-tutorials/openai-agents-sdk-zero-to-one.md) | 一句“插入急单”如何转成工具参数？ | [四个 Python 示例](../examples/) |
| [单因素重排实验](02-tutorials/rescheduling-lab.md) | 检修、冻结、提高优先级，哪个条件改变了交期？ | [两版工序数据 CSV](assets/schedule-comparison.csv) |
| [金蝶、MES 与求解器](03-integrations/kingdee-erp-mes-and-ortools.md) | 表单怎样映射到快照？哪些条件约束机台时间？ | [数据模型](../src/aps_agent_foundry/schemas.py) |
| [工具与协议选型](04-ecosystem/mcp-tools-skills-decision-guide.md) | 同进程调用、跨客户端共享和文档检索各用什么？ | [MCP 服务](../src/aps_agent_foundry/mcp_server/erp_mes_mcp.py) |
| [评测、护栏与追踪](04-ecosystem/evals-guardrails-observability.md) | 怎么判断一次重排值得采纳，错误来自哪一层？ | [场景与断言](../evals/README.md) |
| [术语、官方资料与 30 天学习计划](05-learning-path/official-resources-and-30day-plan.md) | 每个阶段要阅读、运行和验证什么？ | [示例快照](../data/sample_factory/) |

## 带着一张订单读源码

以 `MO20261202` 为例。先检查每张订单需要什么，再检查模型允许它何时占用机台。

1. 在[订单](../data/sample_factory/orders.json)找到产品 `P-202`、数量 300 和交期 11 h。在[物料表](../data/sample_factory/bom_and_inventory.json)查到每件需要一枚 `M-CHIP`，现货 100 枚，在途 500 枚。
2. 跟进[齐套核算](../src/aps_agent_foundry/services/kitting.py)。这张单缺 200 枚芯片，`earliest_start_hour` 取到货时点 4 h。
3. 对照[工艺表](../data/sample_factory/machines_and_routing.json)和[求解器](../src/aps_agent_foundry/solver/ortools_aps.py)。先 CNC，后装配，检修时段作为固定区间占用 CNC。
4. 在[场景 03](../evals/scheduling_scenarios.json)找到 `order_min_start_hour`。打开[参数化测试](../tests/test_eval_scenarios.py)，看这条业务要求如何变成可重复执行的断言。

查找文件和职责用[仓库地图](REPO_MAP.md)。修改规则或接入新系统前，参阅[维护工作流](EVOLUTION.md)。
