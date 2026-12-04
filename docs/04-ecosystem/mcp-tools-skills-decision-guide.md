# 如何选择函数工具、MCP、Skills 和 RAG

[文档中心](../README.md) / 技术选型

计划员问“护套线检修，急单还能几点交？”要根据订单、物料和机台日历试算。工艺员问“这个规格换线后按哪版规程检验？”要查有版本的工艺文件。先确定答案所需的证据，再选择接口。

## 按任务选择机制

| 任务 | 对应能力 | 工厂中的用法 |
| --- | --- | --- |
| 按固定步骤准备草案 | Python 函数、CP-SAT、独立校验 | 读本地快照，逐盘排产，返回工序、延期、阻塞和校验结果 |
| 将口头变更转成可审阅条件 | SDK Agent 的结构化输出 | 把订单号、维护机台、时钟窗口翻译成表单，计划员核对后发起本地求解 |
| 模型需要请求具体操作 | SDK `function_tool` | 模拟签收工具绑定已通过校验的草案，在工具执行前由计划员批准或拒绝 |
| 多个应用复用排产接口 | MCP 服务 | 另一个客户端查询同一快照，发起基线与替代方案比较 |
| 复用接入和检查步骤 | Skill / `SKILL.md` | 让维护助手依次确认盘长、单位、冻结输入、回归场景和文档入口 |
| 引用工艺文件条款 | 检索增强生成（RAG） | 检索当前有效的首件检验或替代料规程，注明适用规格、版本和条款 |
| 探索一份临时数据 | 隔离的代码执行环境 | 从脱敏导出统计设备等待或换型时间，保存统计口径与复现脚本 |

本项目提供函数求解、可选模型解析、模拟审批和线缆 MCP。Skills、RAG 与临时分析环境可按企业的使用场景另行接入。[排产入口](../../src/aps_agent_foundry/solver/ortools_aps.py) · [条件提取与签收](../../src/aps_agent_foundry/agents/cable_agent.py) · [项目维护契约](../../AGENTS.md)

## 从工位网页到跨进程客户端

本机网页让计划员直接操作表单。导入 Excel/CSV 后，当前页围绕同一快照编辑条件、比较版本、导出结果。需要与另一个客户端共享同一份输入时，先给两者配置相同的 `APS_CABLE_INPUT` 文件路径，运行后对照 `snapshot_id`。默认输入为仓库自带的脱敏线缆样例。[工作台操作指南](../02-tutorials/planner-workbench.md)

线缆 MCP 使用 stdio 进程通信。可直接运行离线客户端示例，它会拉起服务、发现工具、获取快照并试算，全程使用本地数据。

```bash
uv run python examples/04_mcp_client_demo.py
```

| 工具 | 请求 | 返回及核查方法 |
| --- | --- | --- |
| `cable_snapshot` | 空参数 | `snapshot_id`、`origin`、可选订单与机台编号。先确认时区、排程零点和输入版本 |
| `cable_trial` | `snapshot_id` 与 `scenario` | 单版计划。检查 `solver_status` 和 `validation.passed`，再读 `tasks`、`orders` 与 `blocked` |
| `cable_compare` | `snapshot_id` 与 `alternative` | 同一快照的基线与替代方案摘要，比较 `total_delay_min`、`last_finish_min`、各单延期及阻塞集合 |

例如，先运行 `cable_snapshot` 并保存返回的快照标识，再把以下对象作为 `cable_compare` 的 `alternative` 传入。默认零点为当地 08:00，这一窗口相当于 09:30 至 11:00。

```json
{
  "urgent_order_ids": ["CBL-02"],
  "downtime": [
    {"machine_id": "SHEATH-1", "start_min": 90, "end_min": 180}
  ]
}
```

其他 MCP 客户端可用 `uv run aps-cable-mcp` 启动线缆服务。示例设置自选文件时会先做空情景比较，以免将教学工单编号套用到现场输入。工具的 `ToolAnnotations` 描述只读与幂等意图，底层函数负责实际数据访问。[服务实现](../../src/aps_agent_foundry/mcp_server/cable_mcp.py) · [stdio 客户端](../../examples/04_mcp_client_demo.py)

## 库存和工艺制度怎样一起查

“能否用另一种护套料抢回交期”同时涉及库存、工艺认可和排程。先用业务系统的时间戳核实两种料的计量单位、可用量和到料时点。再查经工艺部门签认的替代料规程，引用适用规格和版本。只有经确认的替代关系才应进入下一版 BOM 和快照，之后重新求解并比较影响。这是现场扩展的工作流，当前样例按已给定的 BOM 进行齐套核算。

## 研究多智能体时从哪里入手

在线缆试点里，可直接用一个职责明确的 Agent 提取约束。若应用需要模型在多个领域工具间做选择，可以研究 manager 通过 `as_tool()` 委派、自己组织最终回复的模式。若下一个 Agent 需要接管后续对话，则研究 handoff。跨公司互操作还要约定身份、权限和返回契约。旧版小时制教学使用 `aps-legacy-mcp` 和独立的团队编排，可用于对照不同设计。[旧版团队定义](../../src/aps_agent_foundry/agents/orchestrator.py) · [旧版工具服务](../../src/aps_agent_foundry/mcp_server/erp_mes_mcp.py)

**选型练习**　为“查看今日缺料，并引用最近修订的替代料审批制度”列出最小工具清单，写清每个数据源、时效、返回字段和批准人。把“试算假设”“实际批准”“回写执行”分别落实到能复核的步骤。
