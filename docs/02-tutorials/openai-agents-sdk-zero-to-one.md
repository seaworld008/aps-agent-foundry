# 用 OpenAI Agents SDK 完成一次排产对话

[文档中心](../README.md) / 开发教程

你将用同一个会话提出两次请求：先排出早会基线，再加入 CNC 检修和急单。想先看这两类计划的形状，可以从[离线排产示例](../../examples/01_offline_solver_demo.py)开始。

## 准备环境

在仓库根目录执行 `uv sync --dev`。在线对话还需要能调用工具的模型。在 PowerShell 中运行以下命令创建本地配置，macOS / Linux 使用 `cp .env.example .env`。

```powershell
Copy-Item .env.example .env
```

| 接入方式 | 在 `.env` 中填写 | 代码行为 |
| --- | --- | --- |
| OpenAI API | `OPENAI_API_KEY`，将 `APS_MODEL` 设为账号可用的模型 | `build_model()` 返回模型名交给 Agents SDK |
| 兼容 Chat Completions 的端点 | `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL` | 地址和自定义密钥同时存在时优先使用该端点；缺少 OpenAI 密钥时关闭 OpenAI tracing |

先确认所选模型支持示例需要的工具调用；单独运行规则翻译还需要结构化输出。环境变量优先于本地 `.env`。[配置模板](../../.env.example) · [加载逻辑](../../src/aps_agent_foundry/config.py)

## 1. 用 Agent 定义职责，用 Runner 发起请求

`Agent` 保存指令、模型和工具列表，`Runner.run` 执行一轮请求并返回结果。在示例 02 中找到以下调用关系，然后运行它。

```bash
uv run python examples/02_mini_aps_agent.py
```

第一轮要求体检、查齐套、排基线。第二轮明确机台 `M_CNC_1`、区间 `[4, 8)` 和工单 `MO20261202`。对照脚本中两次 `Runner.run` 的 `session` 参数，看第二轮如何获得前一轮的上下文。[示例 02](../../examples/02_mini_aps_agent.py)

## 2. 给模型一个可调用的 Python 函数

`@function_tool` 从函数签名和说明生成工具定义。例如 `inspect_erp_data_health` 没有入参，加载样例、运行体检后返回 JSON；`analyze_material_kitting` 接受优先工单列表。若要解释 `MO20261205` 为什么被隔离，可先在离线环境执行相同的业务函数。

```python
from aps_agent_foundry.connectors.sample_factory import SampleFactoryConnector
from aps_agent_foundry.services.data_health import run_data_health_check

snapshot = SampleFactoryConnector().load_snapshot()
report = run_data_health_check(snapshot)
print(report.blocked_order_ids)  # ['MO20261205']
```

缺工艺路线会阻止该单参与求解；单独缺 BOM 会产生警告。读工具输出时应同时看 `severity`、`code` 与订单号。[体检规则](../../src/aps_agent_foundry/services/data_health.py) · [函数工具](../../src/aps_agent_foundry/agents/tools.py)

**动手组装一个只会体检的 Agent。** 在仓库根目录运行 `uv run python`，将下面的代码粘贴到交互环境。前一段直接执行 Python 函数，这一段把现成的体检工具注册给模型，再让模型向计划员解释原因。这次调用需要前面配置的模型账号。

```python
from agents import Agent, Runner
from aps_agent_foundry.agents.tools import inspect_erp_data_health
from aps_agent_foundry.config import build_model

auditor = Agent(
    name="订单体检",
    instructions="调用体检工具，列出被隔离的订单号和导致隔离的错误。",
    model=build_model(),
    tools=[inspect_erp_data_health],
)
result = Runner.run_sync(auditor, "哪些订单缺少工艺路线？")
print(result.final_output)
```

对照前一段代码输出的订单号。如果回复把缺 BOM 的警告也当成隔离原因，回看工具返回的两条 issue，分别对照其严重级别。

## 3. 把自然语言变成结构化条件

团队工厂创建的 `constraint_translator` 声明 `output_type=SchedulingConstraints`。它可以单独运行，检查模型有没有把“第 4 到第 8 小时”提取到正确字段。下面是可以离线构造的目标对象。

```python
from aps_agent_foundry.schemas import SchedulingConstraints

request = SchedulingConstraints(
    urgent_order_ids=["MO20261202"],
    maintenance_machine="M_CNC_1",
    maint_start_hour=4,
    maint_end_hour=8,
)
print(request.model_dump(exclude_defaults=True))
```

类型校验检查字段和值域。订单是否存在、机台是否在当前快照、提取出的区间是否符合原话，还需对照业务数据。[约束模型](../../src/aps_agent_foundry/schemas.py)

## 4. 让总控调用三个专员

`create_aps_agent_team()` 用 `as_tool()` 把体检、齐套和求解三个专员暴露给总控。求解专员调用 `solve_and_audit_schedule`，最终由总控组织回复。规则翻译器是另一个独立成员。若希望另一位 Agent 接管后续对话，可以研究 SDK 的 handoff 模式。[团队定义与委派工具](../../src/aps_agent_foundry/agents/orchestrator.py)

## 5. 查看一次人工审批

```bash
uv run python examples/03_hitl_approval_flow.py
```

```mermaid
sequenceDiagram
    participant P as 计划员
    participant A as Agent 与 SDK
    participant T as 模拟写回工具
    P->>A: 请求更新订单
    A-->>P: 暂停，展示工具与参数
    alt 批准本次调用
        P->>A: approve 后恢复
        A->>T: 提交订单、版本和幂等键
        T-->>A: 首次成功或重复键回执
        A-->>P: 汇报模拟结果
    else 拒绝本次调用
        P->>A: reject 后恢复
        A-->>P: 告知本次请求被拒绝
    end
```

写回工具设置了 `needs_approval=True`。模型请求调用它时，脚本显示工具名和参数。输入 `y` 批准，其他输入拒绝。`result.to_state()` 保留中断状态，程序调用 `state.approve` 或 `state.reject` 后恢复运行。如果模型本轮没有请求写回，脚本会直接打印回复。

批准路径调用的是模拟写回函数。观察 `snapshot_id`、`plan_version` 和 `idempotency_key` 如何出现在回执中。进程重启后回执缓存会清空。[示例 03](../../examples/03_hitl_approval_flow.py) · [回执实现](../../src/aps_agent_foundry/agents/tools.py)

## 6. 区分会话、追踪与跨进程工具

| 想观察的现象 | 入口 | 检查方法 |
| --- | --- | --- |
| 同一计划员连续追问 | `SQLiteSession` | 示例 02 在两轮之间复用同一个 session；需要跨进程持久化时应显式配置数据库路径 |
| 工具选择和调用耗时 | SDK tracing | 在允许记录的数据范围内检查运行轨迹。[排查指南](../04-ecosystem/evals-guardrails-observability.md) |
| 从另一个进程调用排产工具 | `MCPServerStdio` | 运行 `uv run python examples/04_mcp_client_demo.py`，观察场景比较请求。[示例 04](../../examples/04_mcp_client_demo.py) |

**练习**　用同一个快照分别解释“芯片最早第 4 小时到”和“急单只要第 4 小时就能开工”。在[求解器](../../src/aps_agent_foundry/solver/ortools_aps.py)找到物料下界和机台互斥两处约束，再回到[首页的甘特图](../../README.md)核对自己的解释。
