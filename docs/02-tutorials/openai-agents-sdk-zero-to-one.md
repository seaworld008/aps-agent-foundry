# 开发实践：让 Agent 理解线缆重排要求

[文档中心](../README.md) / Agents SDK 教程

输入一句“优先 CBL-02，SHEATH-1 当日 09:30 到 11:00 检修”，屏幕应先显示可编辑的工单、机台和时段。只有计划员确认后才生成新草案。把这三个动作分开，才能区分是模型听错、源数据缺项，还是设备确实排不下。

## 1. 先跑通计算入口

```bash
uv sync --dev
uv run python examples/01_offline_solver_demo.py
uv run aps-workbench
```

离线脚本会列出快照 ID、方案版本、可排与缺料工单、逐单延期。网页使用相同的 `solve_cable_schedule`。选择自己的本地工作簿或 CSV ZIP 时，可在 PowerShell 设置 `$env:APS_CABLE_INPUT = 'D:\pilot\shift.xlsx'` 后启动任一入口。网页在当前标签页再次导入文件后，其他进程若要复现，请指定同一个文件并核对快照 ID。[数据契约](../../src/aps_agent_foundry/schemas.py) · [求解入口](../../src/aps_agent_foundry/solver/ortools_aps.py)

## 2. 从口头要求提取待确认的约束

需要在线模型时，复制 `.env.example` 为 `.env`。配置 `OPENAI_API_KEY` 与账号可用的 `APS_MODEL`，或设置兼容端点的 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`。结构化提取要求模型支持相应的结构化输出。命令行运行 `uv run python examples/02_mini_aps_agent.py`。

`Agent(output_type=ExtractedRequest)` 输出优先工单、检修机台及本地时钟。程序将指令中出现的已知订单和设备替换为别名，映射只留在本地。传给模型的是这段文本，输入时请省略客户身份与商业信息。SDK tracing 在这次运行中关闭。只有能映射回本快照的对象，才可进入待确认条件。未给具体时段时用表单补齐。[解析实现与断言](../../src/aps_agent_foundry/agents/cable_agent.py) · [离线契约测试](../../tests/test_cable_agent.py)

| 计划员输入 | 检查点 | 正确的后续操作 |
| --- | --- | --- |
| “优先 CBL-02” | 订单在当前快照，优先列表中只有这张单 | 对比普通单是否受到影响 |
| “SHEATH-1 当日 09:30 到 11:00 检修” | 样例零点 08:00，对应相对分钟 90 至 180 | 核对开始与结束再试算 |
| “下午检修一下，先保大客户” | 机台、工单或时段缺少明确信息 | 补充完整编号和时间，或用本地表单 |

## 3. 用实际工具结果解释变化

在命令行示例中，确认条件后由 CP-SAT 试算。模型从“优先单延期增加”“工单阻塞”等类别中选择应先读的证据，工单、时点与延期数直接取自本地结果。解释请求失败时显示本地差异。网页表单直接展示可核对的工序变化和交期表。

点击求解后回看 `CablePlan`。从 `orders` 中读预计完工和延期，从 `tasks` 中按工单、盘号和工序查到具体机台，从 `blocked` 中查到材料缺口。比较不同快照上的结果时，要先确定是输入数据改变还是重排规则改变。[四组对照实验](rescheduling-lab.md)

## 4. 体验一次需要人工批准的工具调用

运行 `uv run python examples/03_hitl_approval_flow.py`。程序为一份已经复核且包含工序的本地草案生成签收工具，工具绑定完整版本号。SDK 返回 `interruptions` 后，终端展示参数。输入 `y` 批准，其他输入拒绝；通过 `to_state()` 和 `Runner.run` 恢复执行。

```mermaid
sequenceDiagram
    participant P as 计划员
    participant A as Agent 与 SDK
    participant T as 模拟签收工具
    P->>A: 请求签收某个草案版本
    A-->>P: 暂停，展示版本和工具参数
    alt 批准
        P->>A: approve 后恢复
        A->>T: 核对草案版本
        T-->>A: 首次签收或同轮去重回执
        A-->>P: 汇报模拟结果
    else 拒绝
        P->>A: reject 后恢复
        A-->>P: 结束本次签收请求
    end
```

这里的签收只在当前工具实例内生效。真实下发需要企业身份、持久回执、源单版本复核与逐行对账。[发布决策](../adr/ADR-004-plan-lifecycle-freeze-and-idempotent-publish.md)

## 5. 从另一个进程复现

运行 `uv run python examples/04_mcp_client_demo.py`，即可用标准 MCP stdio 客户端列出工具、取得当前快照 ID 并比较两版结果。这个实验可以离线运行；先记下快照 ID，再核对终端与本地工作台的版本和逐单延期。[MCP 源码](../../src/aps_agent_foundry/mcp_server/cable_mcp.py) · [选型指南](../04-ecosystem/mcp-tools-skills-decision-guide.md)
