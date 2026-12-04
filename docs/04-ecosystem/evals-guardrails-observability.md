# 生产级 Agent 工程三支柱：评测（Evals）、多层护栏与可观测性

> **文档定位**：能跑通 Demo 叫“玩具”，敢在工厂车间天天用才叫“系统”。本文档讲解如何借鉴现代软件工程的严谨方法，为智能排产 Agent 建立 **自动化评测体系（Evals）**、**多层纵深护栏（Layered Guardrails）** 与 **全链路可观测性及成本控制**。

---

## 目录

1. [第一支柱：评测驱动开发（Evals）—— 防止“改好一个 Prompt 搞坏十个场景”](#第1章第一支柱评测驱动开发evals)
2. [第二支柱：多层纵深防御护栏（Layered Guardrails）](#第2章第二支柱多层纵深防御护栏)
3. [第三支柱：可观测性（Tracing）、上下文预算与 Token 成本控制](#第3章第三支柱可观测性tracing上下文预算与-token-成本控制)

---

## 第1章：第一支柱：评测驱动开发（Evals）

普通软件有单元测试（Unit Tests），而智能体系统既包含**确定性代码（连接器、求解器）**，又包含**概率性大脑（大模型理解与工具调用）**。只靠人手工聊两句测试，上线后一定会在某个新改动的提示词里翻车。

本仓库在 [`evals/`](../../evals/) 目录下示范了**工业排产两层评测体系**：

### 层级 1：确定性业务与安全场景回归（100% 离线毫秒级，已接入 CI！）
在 [`evals/scheduling_scenarios.json`](../../evals/scheduling_scenarios.json) 中沉淀了 **10 类核心工厂场景**：
1. 常规排产零冲突验证
2. 急单高权重插队优先交付验证
3. 设备故障/检修停机窗口避让验证
4. 原材料短缺等待采购在途到料约束
5. 脏数据（缺失工艺路线订单）自动隔离验证
6. 过长停机导致无可行解（`INFEASIBLE`）的优雅报错
7. 恶意 SQL 注入请求被输入护栏拦截验证
8. 多情景对比方案指标验证
9. 已开工/冻结窗口任务不可变性验证（`R-FREEZE-001`）
10. 固定目标配置切换验证（`objective_profile_id = "makespan_first"`）

每次修改求解器、齐套算法或护栏代码后，运行 `uv run pytest tests/test_eval_scenarios.py -v`，1 秒内自动重跑全套 10 个场景，绝不允许任何回归退化！

### 工业级五层验收体系与公平历史回放原则（关键避坑！）

参考 [Stage 0 企业访谈手册第 12 章](../00-discovery/enterprise-interview-and-scoping-handbook.md#1-核心结论与使用方法)，真实工厂上线验收必须分五层推进，禁止拿单次离线跑分充当全部收益：
1. **五层递进验收**：① 数据与接入（关联率/延迟/取消同步） ➔ ② 计划可执行性（硬约束违例为 0、冻结变更数为 0） ➔ ③ 离线方案质量（加权延期、总跨度、**计划扰动量 `moved_orders`**） ➔ ④ 人机协同效果（计划员审核时长、人工修改率） ➔ ⑤ 运行与发布可靠性（幂等防重单、部分失败对账、单任务 Token 成本）。
2. **时点 `T` 历史公平回放铁律**：回放历史某天排产效果时，**只允许输入时刻 `T` 当时已知的订单、库存和故障信息**；严禁把 `T` 之后才发生的到货延期或临时维修“穿越”塞入输入！若企业缺历史快照，应诚实改用**前向影子运行（Shadow Mode）**对比。
3. **离线指标 ≠ 实绩收益**：离线算出的“预计延期减少”是模型内对比；真实交付提升必须以现场实绩观察周期统计为准。

### 层级 2：大模型意图提取与端到端工具轨迹评测（在线/发版前运行）
当你迭代修改 `constraint_translator_agent` 的提示词或更换国产大模型（如 DeepSeek ⇄ Qwen）时，建议构建 20~50 条带人工标注标准答案的语音/文本指令集，重点统计 3 个指标：
1. **结构化参数准确率**：自然语言提取出的 `urgent_order_ids`、`maintenance_machine`、`maint_start_hour` 是否与人工标注完全一致？
2. **工具调用合规率**：是否每次都先调用了数据体检/齐套，有没有出现大模型绕开求解器自己编造排期表的情况？
3. **护栏误杀率与拦截率**：正常排产对话误触发率应为 `0%`，越权改表指令拦截率应为 `100%`。

---

## 第2章：第二支柱：多层纵深防御护栏

单靠 Prompt 里写“请你一定要注意安全”是靠不住的，生产系统必须建立**代码级纵深防线**：

```mermaid
flowchart LR
    In["用户输入"] --> G1["1. Input Guardrail<br/>屏蔽无关闲聊与 SQL 注入"]
    G1 --> Agent["2. Agent 思考与工具编排<br/>max_turns 防死循环限制"]
    Agent --> Tool["3. Tool 安全边界<br/>ERP 账号物理只读 + FastMCP readOnlyHint"]
    Tool --> Val["4. 数学独立验证器<br/>validator.py 复核零冲突与不漏单"]
    Val --> G2["5. Output Guardrail<br/>严禁谎称未经审批的回写成功"]
    G2 --> HITL["6. HITL 审批门禁<br/>needs_approval=True 暂停等人类签字"]
```

本仓库代码对应关系：
* **输入/输出护栏**：[`src/aps_agent_foundry/agents/guardrails.py`](../../src/aps_agent_foundry/agents/guardrails.py)
* **独立数学验证器**：[`src/aps_agent_foundry/solver/validator.py`](../../src/aps_agent_foundry/solver/validator.py)
* **人类审批拦截与 `RunState` 恢复**：[`src/aps_agent_foundry/agents/tools.py`](../../src/aps_agent_foundry/agents/tools.py) & [`examples/03_hitl_approval_flow.py`](../../examples/03_hitl_approval_flow.py)

---

## 第3章：第三支柱：可观测性（Tracing）、上下文预算与 Token 成本控制

### 3.1 Trace 全链路监控与隐私合规（不再盲人摸象）
* **使用 OpenAI 官方 API**：SDK 自动生成完整 Trace，在 [https://platform.openai.com/traces](https://platform.openai.com/traces) 可逐毫秒查看每次子智能体调用与 Tool 入参。**注意**：默认 Tracing 会捕获输入输出载荷，涉及敏感厂内数据时须按企业要求配置 `trace_include_sensitive_data=False` 或先做匿名化脱敏。
* **使用国产或内网私有模型**：建议开启 `config.py` 中的本地关闭 OpenAI 上传开关（`set_tracing_disabled(True)`），同时结合 SDK 的 `RunHooks` / `TracingProcessor` 或 OpenTelemetry 把关键轨迹（`trace_id`, `tool_name`, `duration_ms`, `tokens`）写入本地结构化 JSON 日志，方便复盘成本与耗时瓶颈。

### 3.2 工业场景上下文窗口预算（Context Budgeting）三大黄金技巧
1. **传摘要编号，不传原始大表**：把几千行金蝶数据留在本地内存/数据库快照里（`snapshot_id`），工具只给 Agent 返回统计摘要（如“共 28 单待排，1 单脏数据被隔离，3 单缺料，详见明细表”），单次请求上下文能压缩 **90% 以上**！
2. **用 `max_turns` 防死循环失控**：调用 `Runner.run(agent, prompt, max_turns=8)`，防止模型在某个报错工具上反复重试烧光 API 额度。
3. **高低搭配模型路由**：简单分类、护栏安检、参数提取用低成本高响应模型；复杂的多方案权衡解读与汇报总结用高智能旗舰模型。
