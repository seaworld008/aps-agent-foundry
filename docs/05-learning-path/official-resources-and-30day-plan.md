# 30 天学习计划与资料索引

[文档中心](../README.md) / 学习路径

按天数安排练习，按交付物检查进度。有模型账号可以练习在线编排，有测试账套可以练习只读联调。整条求解和验证路径可以使用本地样例完成。

## 学习与交付

| 天数 | 阅读与操作 | 留下什么 |
| --- | --- | --- |
| 1–4 | 跑[离线案例](../../examples/01_offline_solver_demo.py)，从[样例数据](../../data/sample_factory/)找到被隔离的单和等料的单 | 一张标明工单、产品、机台、时间单位的对照表 |
| 5–7 | 读[访谈手册](../00-discovery/enterprise-interview-and-scoping-handbook.md)与[蓝图](../01-architecture/kingdee-aps-blueprint.md)，用一个真实问题界定试点 | 排程粒度、业务负责人、三条待核实的假设 |
| 8–11 | 按[SDK 教程](../02-tutorials/openai-agents-sdk-zero-to-one.md)运行两轮对话；离线时对照团队定义和工具注册测试 | 一次请求的参数、工具和结果记录 |
| 12–14 | 读[选型指南](../04-ecosystem/mcp-tools-skills-decision-guide.md)，对照示例 04 理解跨进程调用 | 一个请求经过客户端、MCP 和求解器的调用图 |
| 15–18 | 用[集成指南](../03-integrations/kingdee-erp-mes-and-ortools.md)追踪三张源表。具备授权时用只读测试账套核对一行数据，否则复现分页测试 | 工单行、数量、交期、计量单位的字段映射 |
| 19–21 | 运行[评测场景](../../evals/README.md)，选择一条约束，设计正例、反例；阅读或运行审批示例 | 可复现的输入、预期状态、判断依据 |
| 22–26 | 对同一快照分别只改急单、只改停机，再与组合情景比较 | 包含总跨度、延期小时、受影响订单的实验记录 |
| 27–30 | 选一个扩展课题，如换型约束、工序甘特图或第二个连接器，按[维护手册](../EVOLUTION.md)定范围 | 一个可演示的小改动、回归结果和仍待现场确认的条件 |

## 读代码时常遇到的术语

| 术语 | 在这个项目里看什么 |
| --- | --- |
| APS / PMC | 高级计划与排程 / 生产计划与物料控制；计划员确认目标和例外 |
| ERP / MES / WMS | 订单与物料账 / 现场执行 / 仓库作业；先确认一项数据由谁负责 |
| MO / BOM | 生产订单和物料清单；用订单数量乘子件单耗计算需求 |
| Kitting / WIP | 齐套与在制品；前者限制开工时刻，后者影响剩余工作量 |
| Routing / Changeover | 工艺路线与换型；样例为固定机台顺序，换型需扩展建模 |
| CP-SAT / Makespan | 约束求解器与总完工跨度；后者是最后一道工序的结束时刻（相对排产零点） |
| LLM / Instructions | 语言模型和任务指令；总控据此选择工具并组织回复 |
| Token / Context window | 模型处理的文本单位与单次上下文容量；原始订单明细也占上下文 |
| Hallucination / Structured output | 回复可能编造事实；结构化输出使字段能被程序解析，业务值仍需核对 |
| Function tool / MCP | 在应用内注册函数，或通过协议为其他客户端提供工具 |
| Agents as tools / Handoff | 专员把结果交还总控，或将后续对话转交给另一位 Agent |
| Guardrail / HITL | 程序化检查和人工审批；分别在相应的运行或调用阶段生效 |
| Session / Trace | 连续对话的上下文和单次运行的调用记录，用于追问与排查 |

## 官方资料怎么与仓库对读

| 想回答的问题 | 官方资料 | 对照仓库 |
| --- | --- | --- |
| 何时使用 Agent？怎样开始？ | [构建 Agent 实践指南（PDF）](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf) · [SDK 快速开始](https://openai.github.io/openai-agents-python/zh/quickstart/) | [编排入口](../../src/aps_agent_foundry/agents/orchestrator.py) |
| 如何定义 Agent、工具和运行循环？ | [Agents](https://openai.github.io/openai-agents-python/zh/agents/) · [Tools](https://openai.github.io/openai-agents-python/zh/tools/) · [Running agents](https://openai.github.io/openai-agents-python/zh/running_agents/) | [函数工具](../../src/aps_agent_foundry/agents/tools.py) |
| 如何保留会话、选择模型和委派任务？ | [Sessions](https://openai.github.io/openai-agents-python/zh/sessions/) · [Models](https://openai.github.io/openai-agents-python/zh/models/) · [Handoffs](https://openai.github.io/openai-agents-python/zh/handoffs/) | [双轮对话](../../examples/02_mini_aps_agent.py) |
| 从哪里接入审批、护栏和追踪？ | [Human-in-the-loop](https://openai.github.io/openai-agents-python/zh/human_in_the_loop/) · [Guardrails](https://openai.github.io/openai-agents-python/zh/guardrails/) · [Tracing](https://openai.github.io/openai-agents-python/zh/tracing/) | [审批流](../../examples/03_hitl_approval_flow.py) |
| 谁启动 MCP 服务，怎样注册工具？ | [SDK 的 MCP 集成](https://openai.github.io/openai-agents-python/zh/mcp/) · [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) | [MCP 客户端](../../examples/04_mcp_client_demo.py) |
| 如何约束工序与设备？求解状态怎么读？ | [Job shop 建模](https://developers.google.com/optimization/scheduling/job_shop) · [CP-SAT 状态](https://developers.google.com/optimization/cp/cp_solver) · [班次排班](https://developers.google.com/optimization/scheduling/employee_scheduling) | [求解器](../../src/aps_agent_foundry/solver/ortools_aps.py) |
| 金蝶接口和字段以什么为准？ | [星空 OpenAPI](https://openapi.open.kingdee.com/) · [苍穹开发者门户](https://dev.kingdee.com/sub/index/open/api/home) · [星辰开放平台](https://open.jdy.com/) | [星空采集器](../../src/aps_agent_foundry/connectors/kingdee_k3cloud.py)，结合企业版本与字段字典 |
| 标准数据对象如何限制字段？ | [Pydantic 文档](https://docs.pydantic.dev/latest/) | [排产模型](../../src/aps_agent_foundry/schemas.py) |

**实验记录模板**　快照 ID / 方案版本 / 本次改变的唯一条件 / 求解状态与复核结果 / 受影响工单 / 尚需现场确认的假设。

## 用同一份结果做阶段验收

**第一周的自测。** 在示例输出中圈出被隔离的工单，指出哪条错误导致隔离，再说出仅缺 BOM 时体检程序会如何处理。能同时指出工单号、问题代码和严重级别，即可开始看齐套。

**第二周的自测。** 把“CNC 第 4 到第 8 小时检修”写成结构化参数，找到哪个函数实际接收它，以及验证器如何判定区间冲突。分别画出函数工具和 MCP 客户端到同一业务模块的路径。

**第三周的自测。** 使用[重排实验](../02-tutorials/rescheduling-lab.md)运行五种情景，向同事解释为什么仅急单提权与仅检修对订单 02 的结果不同。至少附上一条工序明细和一条校验结果。

**第四周的自测。** 选择一条现场规则，把原话、结构化条件、正反例和确认人写成规则卡。给计划员看一版带冻结工序的候选计划，再讨论审批对象应绑定到哪版快照与方案。结业材料可由实验记录、规则卡和一个通过回归的改动组成。[规则卡模板](../00-discovery/field-checklists.md#rules) · [贡献流程](../../CONTRIBUTING.md)
