# 小白零基础入门 OpenAI Agents SDK 实战教程（工厂智能排产版）

> **阅读对象**：对智能体（Agent）开发还不熟悉、哪怕只有一点点基础 Python 概念（甚至只会看代码注释）的朋友。  
> **学习目标**：拒绝枯燥的“查天气 Demo”，全程用**金蝶 ERP 订单查询、物料齐套检查、车间排产与人工审批**的真实业务例子，带你把 OpenAI Agents SDK 的 **6 块核心乐高积木**彻底拼通！  
> **配套可运行脚本**：本仓库 [`examples/`](../../examples/) 目录下已为你准备好 4 个一步步递进的可运行程序，推荐边看教程边跑！

---

## 目录

1. [准备工作：5 分钟搭好开发环境（含国产模型兼容配法）](#第1节准备工作5-分钟搭好开发环境)
2. [积木一：`Agent` 与 `Runner` —— 招入第一位“数字计划员”](#第2节积木一agent-与-runner--招入第一位数字计划员)
3. [积木二：`@function_tool` —— 给智能体装上“查金蝶订单”的双手](#第3节积木二function_tool--给智能体装上查金蝶订单的双手)
4. [积木三：`output_type` 结构化输出 —— 把老板口头急单变成严谨排产参数](#第4节积木三output_type-结构化输出--把老板口头急单变成严谨排产参数)
5. [积木四：多智能体协同（`as_tool` vs `handoffs`）—— 组建专业排产班子](#第5节积木四多智能体协同as_tool-vs-handoffs--组建专业排产班子)
6. [积木五：`Guardrails` 与 `needs_approval` —— 锁死生产安全红线与人工审批](#第6节积木五guardrails-与-needs_approval--锁死生产安全红线与人工审批)
7. [积木六：`SQLiteSession` 与 `Tracing` —— 多轮追问记忆与后台抓虫神器](#第7节积木六sqlitesession-与-tracing--多轮追问记忆与后台抓虫神器)
8. [动手实战：运行本仓库的 4 个渐进式 Demo](#第8节动手实战运行本仓库的-4-个渐进式-demo)

---

## 第1节：准备工作：5 分钟搭好开发环境

### 1.1 一键安装本项目环境（推荐使用 `uv`）

请确保电脑安装了 Python 3.11+ 和 [`uv`](https://docs.astral.sh/uv/)（现代 Python 极速包管理器，几秒装完所有依赖）：

```powershell
# 在仓库根目录执行，会自动创建 .venv 并安装 openai-agents, ortools, mcp, pydantic 等全部依赖
uv sync --dev
```

*(如果你习惯传统 `pip`，也可以创建虚拟环境后运行 `pip install -e ".[dev]"`。)*

### 1.2 配置大模型 API Key（两种方式任选）

复制仓库里的配置模板：
```powershell
copy .env.example .env   # Mac/Linux 用: cp .env.example .env
```

#### 方式 A：直接使用 OpenAI 官方 API（最省心，自动开启官方 Tracing 调试面板）
在 `.env` 里填写：
```env
OPENAI_API_KEY=sk-你的OpenAI密钥
APS_MODEL=gpt-4o-mini
```

#### 方式 B：使用国内兼容模型（DeepSeek / 通义千问百炼 / 豆包 / 工厂内网模型）
很多制造企业希望数据不出境或国内直连。本仓库 [`src/aps_agent_foundry/config.py`](../../src/aps_agent_foundry/config.py) 已经帮你封装好了 `OpenAIChatCompletionsModel` 适配器！你只需要在 `.env` 里填写：

```env
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_API_KEY=你的API密钥
LLM_MODEL=deepseek-chat
```

底层等价的 SDK 写法如下（非常简洁）：

```python
import os
from openai import AsyncOpenAI
from agents import Agent, OpenAIChatCompletionsModel, set_tracing_disabled

# 不使用 OpenAI 官方 Key 时，关闭向 OpenAI 后台上传 Trace 日志
set_tracing_disabled(True)

custom_client = AsyncOpenAI(
    base_url=os.environ.get("LLM_BASE_URL", "https://api.deepseek.com/v1"),
    api_key=os.environ.get("LLM_API_KEY", ""),
)

custom_model = OpenAIChatCompletionsModel(
    model=os.environ.get("LLM_MODEL", "deepseek-chat"),
    openai_client=custom_client,
)
```

---

## 第2节：积木一：`Agent` 与 `Runner` —— 招入第一位“数字计划员”

* **生活比喻**：
  * `Agent` 就是你写的**《岗位招聘与操作说明书》**（规定名字、职责）。
  * `Runner` 就是**“上班打卡启动器”**，把一项具体任务交给这位员工去办，直到办完把结果交回给你。

```python
import asyncio
from agents import Agent, Runner

pmc_assistant = Agent(
    name="PMC生产计划助理",
    instructions=(
        "你是一位拥有10年制造业经验的PMC生产计划专家。"
        "回答问题要条理清晰、贴合工厂实际，优先关注交期风险、物料齐套和设备瓶颈。"
    ),
)

async def main():
    result = await Runner.run(
        pmc_assistant,
        "注塑车间今天突然坏了一台160吨注塑机，手头有3张急单，我该按什么顺序排查影响？"
    )
    print(result.final_output)

if __name__ == "__main__":
    asyncio.run(main())
```

---

## 第3节：积木二：`@function_tool` —— 给智能体装上“查金蝶订单”的双手

* **核心魔法**：在 OpenAI Agents SDK 里，你只要写一个带**类型标注（比如 `bill_no: str`）**和**中文文档注释（`"""..."""`）**的普通 Python 函数，然后在函数上面加一行 `@function_tool`。
* SDK 会自动生成工具参数说明书交给大模型，大模型需要查数据时就会**自己决定调用这个函数**！

```python
import json
from agents import Agent, Runner, function_tool

MOCK_KINGDEE_ORDERS = {
    "MO20261201": {"product": "伺服电机-A型", "qty": 500, "due_date": "2026-12-06", "customer": "王总-华南机械"},
    "MO20261202": {"product": "减速机外壳-B型", "qty": 1200, "due_date": "2026-12-10", "customer": "常规备库"},
}

@function_tool
def query_kingdee_mo(bill_no: str) -> str:
    """根据金蝶生产订单编号（如 MO20261201）查询订单产品、数量、交期和客户信息。"""
    order = MOCK_KINGDEE_ORDERS.get(bill_no.upper())
    if not order:
        return json.dumps({"error": f"未在金蝶ERP中找到单号 {bill_no}"}, ensure_ascii=False)
    return json.dumps(order, ensure_ascii=False)

agent = Agent(
    name="金蝶订单查询专员",
    instructions="遇到具体订单号时，必须先调用 query_kingdee_mo 查询真实数据，严禁瞎编。",
    tools=[query_kingdee_mo],
)
```

> 📦 **看仓库源码**：本仓库把所有工具统一封装在 [`src/aps_agent_foundry/agents/tools.py`](../../src/aps_agent_foundry/agents/tools.py) 中。

---

## 第4节：积木三：`output_type` 结构化输出 —— 把老板口头急单变成严谨排产参数

排产求解器（OR-Tools）只认识严谨的 JSON，不认识口头话。指定 `output_type=SchedulingConstraints` 后，大模型 100% 稳定返回强类型的 Pydantic 对象（对应本仓库 [`schemas.py`](../../src/aps_agent_foundry/schemas.py)）：

```python
from pydantic import BaseModel, Field
from agents import Agent

class SchedulingConstraints(BaseModel):
    urgent_order_ids: list[str] = Field(default_factory=list, description="需要提权的紧急订单号")
    maintenance_machine: str = Field(default="", description="停机检修设备编号")
    maint_start_hour: int = Field(default=0, ge=0, description="检修开始小时")
    maint_end_hour: int = Field(default=0, ge=0, description="检修结束小时")
    allow_overtime: bool = Field(default=False, description="是否允许加班排产")

constraint_translator = Agent(
    name="排产规则翻译官",
    instructions="将计划员的自然语言排产要求精准提取为结构化排产参数。",
    output_type=SchedulingConstraints,
)
```

---

## 第5节：积木四：多智能体协同（`as_tool` vs `handoffs`）—— 组建专业排产班子

| 协作模式 | SDK 写法 | 形象比喻 | 最适合排产项目的哪个环节？ |
| :--- | :--- | :--- | :--- |
| **主管派活模式<br/>（Manager / Agents as Tools）** | `sub_agent.as_tool(...)` | **项目经理派活给下属**：科长先后喊体检员、齐套员、求解员干活，最后**统一由科长向老板汇报**。 | **🌟 排产主架构首选！** 流程可控，全局上下文不丢失。 |
| **客服转接模式<br/>（Handoffs 任务交接）** | `handoffs=[agent_a, agent_b]` | **医院分诊台挂号**：分诊护士听需求后把控制权完全交给专科医生。 | 适合入口分流（如飞书总机器人区分“查考勤”与“排生产”）。 |

仓库真实源码见 [`src/aps_agent_foundry/agents/orchestrator.py`](../../src/aps_agent_foundry/agents/orchestrator.py)，里面用 `as_tool(...)` 把 **数据体检员**、**物料齐套专员** 和 **OR-Tools 排产专员** 挂在了 **排产总控科长 Agent** 下面。

---

## 第6节：积木五：`Guardrails` 与 `needs_approval` —— 锁死生产安全红线与人工审批

### 6.1 `needs_approval=True`：回写金蝶前强制暂停等人类签字！

给敏感工具加上 `@function_tool(needs_approval=True)` 后，AI 试图调用它会立即触发中断（`result.interruptions`），把现场保存进 `RunState`，只有人类审批同意才真正执行！

```python
from agents import Agent, RunState, Runner, function_tool

@function_tool(needs_approval=True)
def write_schedule_back_to_kingdee(mo_bill_no: str, plan_start_hour: int, plan_end_hour: int) -> str:
    """将确认后的排程计划开工/完工时间回写更新到金蝶生产订单（必须先获人工批准）。"""
    return f"已批准回写金蝶订单 {mo_bill_no}: 第 {plan_start_hour}h ~ 第 {plan_end_hour}h"
```

> ▶️ **立刻亲手体验**：运行 `uv run python examples/03_hitl_approval_flow.py`，亲眼看程序如何中途停下来问你“输入 `y` 批准还是 `n` 拒绝”！

### 6.2 `@input_guardrail` & `@output_guardrail`：进门安检 + 出门质检

仓库 [`src/aps_agent_foundry/agents/guardrails.py`](../../src/aps_agent_foundry/agents/guardrails.py) 演示了：
* **输入护栏**：拦截 `DROP TABLE`、`DELETE FROM` 等明显破坏性 SQL 注入企图；
* **输出护栏**：在最终答复前复核是否遵守了“先验证、不编造回写成功”红线。

---

## 第7节：积木六：`SQLiteSession` 与 `Tracing` —— 多轮追问记忆与后台抓虫神器

* **多轮追问记忆**：传入 `session = SQLiteSession("planner_01", "pmc_memory.db")`，计划员就能连续追问 *“如果周末加班 4 小时再排一版对比看看”*，完全不用自己手写聊天历史列表！
* **全链路追踪 Tracing**：使用 OpenAI 官方 Key 时，SDK 自动将每一次模型思考、工具入参/出参耗时记录到 [https://platform.openai.com/traces](https://platform.openai.com/traces) 供可视化排错。

---

## 第8节：动手实战：运行本仓库的 4 个渐进式 Demo

按照从易到难的顺序运行这 4 个脚本，你就彻底入门了：

1. **零 API Key 离线体验核心双引擎计算**（[`examples/01_offline_solver_demo.py`](../../examples/01_offline_solver_demo.py)）：
   ```bash
   uv run python examples/01_offline_solver_demo.py
   ```
2. **多智能体协同 + 多轮记忆对话**（[`examples/02_mini_aps_agent.py`](../../examples/02_mini_aps_agent.py)）：
   ```bash
   uv run python examples/02_mini_aps_agent.py
   ```
3. **回写金蝶前强制人工审批中断与恢复**（[`examples/03_hitl_approval_flow.py`](../../examples/03_hitl_approval_flow.py)）：
   ```bash
   uv run python examples/03_hitl_approval_flow.py
   ```
4. **用标准 MCP 协议（`MCPServerStdio`）连接车间 MCP 服务**（[`examples/04_mcp_client_demo.py`](../../examples/04_mcp_client_demo.py)）：
   ```bash
   uv run python examples/04_mcp_client_demo.py
   ```

---

> **下一步建议**：跑通 Demo 后，继续看第 3 篇工程落地指南 👉 [03-金蝶 ERP、MES 采集与 OR-Tools 求解指南](../03-integrations/kingdee-erp-mes-and-ortools.md)！
