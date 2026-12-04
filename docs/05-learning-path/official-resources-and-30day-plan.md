# 30 天学习计划与资料索引

[文档中心](../README.md) / 学习路径

这条路线面向希望开发制造业智能排产 Agent 的读者。练习使用机器人高柔电缆这一代表案例：先让计划员生成一版可审阅草案，再追踪这版结果背后的数据、求解与审批。30 天是练习安排，是否准备好试运行由最后交付的证据判断。模型账号可用于自然语言提取与模拟签收，本地表单和 MCP 试算可以离线完成。

## 每阶段的操作与交付

| 天数 | 操作 | 交付物 |
| --- | --- | --- |
| 1–4 | `uv sync --dev` 后执行 `uv run aps-workbench`。查找 `CBL-04` 的缺料原因，点开一块设备工序色块。[工作台手册](../02-tutorials/planner-workbench.md) | 一份带快照编号、方案版本和单位的工序表、阻塞清单 |
| 5–7 | 用教学样例复演一次停机，向计划员确认“已领料”“已开工”“已冻结”在现场各有什么证据。[现场核查表](../00-discovery/field-checklists.md) | 指定适用规格、工序、机台、时点和责任人的规则卡 |
| 8–11 | 运行 `uv run python examples/01_offline_solver_demo.py`，读取 `CBL-02` 的交期。对照示例 02 把“护套线 09:30–11:00 检修”提取为可核对的分钟区间。[SDK 教程](../02-tutorials/openai-agents-sdk-zero-to-one.md) | 原始指令、经确认的结构化条件、工序证据和延期解释 |
| 12–14 | 运行 `uv run python examples/04_mcp_client_demo.py`。观察客户端如何获取快照，再用同一标识做两版比较。[工具选型](../04-ecosystem/mcp-tools-skills-decision-guide.md) | 三个只读 MCP 工具各自的输入、返回和调用顺序 |
| 15–18 | 下载 Excel 与 CSV 模板包，调整库存、到料时点与线速后分别导入。用生产订单行连接 BOM、工艺和设备。[集成指南](../03-integrations/kingdee-erp-mes-and-ortools.md) | 以米、千克、米/分钟与相对分钟标注的字段字典，以及不能直接从 ERP 获取的数据清单 |
| 19–21 | 对同一快照分别只改急单、只改停机、组合改变。对照一盘的准备区间、加工区间、冻结位置和班次边界。[重排实验](../02-tutorials/rescheduling-lab.md) | 参数、求解状态、独立校验、受影响工单、延期分钟和变更工序 |
| 22–26 | 模拟供应不足、冻结与检修相冲突的输入，观察阻塞和无解。具备模型账号时运行示例 03，分别批准和拒绝草案签收。[评测与影子运行](../04-ecosystem/evals-guardrails-observability.md) | 成功草案、失败诊断和签收状态各一份 |
| 27–30 | 用相同粒度与业务方设计配对试验，从当前时点保留现场输入。选择一条实际规则补充测试。[维护手册](../EVOLUTION.md) | 影子运行记录样表、验收负责人、待确认假设和可复现的改动 |

## 阅读代码时常见的术语

| 术语 | 在线缆试点对应的含义 |
| --- | --- |
| APS / PMC | 高级计划与排程 / 生产计划与物料控制。计划员确认交付优先级与现场例外 |
| ERP / MES / WMS | 业务单据 / 现场执行 / 仓库作业。明确交期、可用料、线速和机台窗口分别谁维护 |
| MO / BOM | 生产订单行和物料清单。数量乘每米单耗得到原料需求 |
| 交付盘 / Reel | 交付盘的连续长度。工序记录带盘号和盘长，审阅时逐盘追踪 |
| 齐套 / 冻结 | 齐套约束取决于现货与确认到料；冻结记录约束机台和已承诺时段 |
| 准备 / 加工 | `start_min` 起设备被占用，`run_start_min` 开始实际加工，`end_min` 释放设备 |
| CP-SAT / Makespan | 约束求解器 / 最后一盘最后工序的完工时点（相对零点的分钟数） |
| Structured output / Function tool | 用结构化字段表达请求 / 把程序能力注册给模型。前者校验参数形状，具体单号仍需业务核对 |
| MCP / stdio | 跨进程工具协议 / 标准输入输出通信。示例 04 会启动独立服务进程 |
| Guardrail / HITL | 运行检查 / 人工介入审批。实际签收前核对快照、版本和审批人 |
| Session / Trace | 多轮上下文 / 一次调用的轨迹。试点的条件提取关闭该轮 SDK tracing |
| 齐料时点与机台可用时点 | 材料到齐时机台还可能检修，读交期时应继续追踪对应盘的完整工艺路线 |

## 官方资料怎么与仓库对读

| 想回答的问题 | 官方资料 | 对照仓库 |
| --- | --- | --- |
| 何时使用 Agent？怎样开始？ | [构建 Agent 实践指南（PDF）](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf) · [SDK 快速开始](https://openai.github.io/openai-agents-python/zh/quickstart/) | [线缆条件提取](../../src/aps_agent_foundry/agents/cable_agent.py) |
| 如何定义 Agent、工具和运行循环？ | [Agents](https://openai.github.io/openai-agents-python/zh/agents/) · [Tools](https://openai.github.io/openai-agents-python/zh/tools/) · [Running agents](https://openai.github.io/openai-agents-python/zh/running_agents/) | [草案签收工具](../../src/aps_agent_foundry/agents/cable_agent.py) |
| 如何保留会话、选择模型和委派任务？ | [Sessions](https://openai.github.io/openai-agents-python/zh/sessions/) · [Models](https://openai.github.io/openai-agents-python/zh/models/) · [Handoffs](https://openai.github.io/openai-agents-python/zh/handoffs/) | [模型配置](../../src/aps_agent_foundry/config.py) · [旧版多专员编排](../../src/aps_agent_foundry/agents/orchestrator.py) |
| 从哪里接入审批、护栏和追踪？ | [Human-in-the-loop](https://openai.github.io/openai-agents-python/zh/human_in_the_loop/) · [Guardrails](https://openai.github.io/openai-agents-python/zh/guardrails/) · [Tracing](https://openai.github.io/openai-agents-python/zh/tracing/) | [审批流](../../examples/03_hitl_approval_flow.py) |
| 谁启动 MCP 服务，怎样注册工具？ | [SDK 的 MCP 集成](https://openai.github.io/openai-agents-python/zh/mcp/) · [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) | [MCP 客户端](../../examples/04_mcp_client_demo.py) |
| 如何约束工序与设备？求解状态怎么读？ | [Job shop 建模](https://developers.google.com/optimization/scheduling/job_shop) · [CP-SAT 状态](https://developers.google.com/optimization/cp/cp_solver) · [班次排班](https://developers.google.com/optimization/scheduling/employee_scheduling) | [求解器](../../src/aps_agent_foundry/solver/ortools_aps.py) |
| 金蝶接口和字段以什么为准？ | [星空 OpenAPI](https://openapi.open.kingdee.com/) · [苍穹开发者门户](https://dev.kingdee.com/sub/index/open/api/home) · [星辰开放平台](https://open.jdy.com/) | [星空采集器](../../src/aps_agent_foundry/connectors/kingdee_k3cloud.py)，结合企业版本与字段字典 |
| 标准数据对象如何限制字段？ | [Pydantic 文档](https://docs.pydantic.dev/latest/) | [线缆分钟制模型](../../src/aps_agent_foundry/schemas.py) |

## 结业时怎样复核

- **计划员**能在新标签页导入同一工作簿，运行相同急单与停机条件，在版本、分钟区间和导出 CSV 中追溯本次结果。
- **工程师**能解释为什么供应不足时工单进入阻塞清单，以及已冻结工序或停机窗口违反要求时程序怎样报告。新增约束有独立校验和确定性回归样例。
- **试点负责人**能区分演示测量与现场实绩，使用相同工单集和配对计时口径复核试排效率。[十次影子运行记录](../04-ecosystem/evals-guardrails-observability.md)

学习旧版整小时练习时，可单独阅读[历史 CNC 示例](../../examples/legacy_offline_solver.py)。现行线缆试点使用米、分钟和交付盘，核对结果时保留相应的场景版本。
