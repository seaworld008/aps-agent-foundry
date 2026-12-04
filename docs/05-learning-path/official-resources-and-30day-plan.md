# 官方必读文档清单、术语扫盲词典与 30 天学习成长路线图

> **文档定位**：网上的 AI 教程良莠不齐，很多自媒体文章还在用两年前早已废弃的老接口误导新手。本文档只为你精选 **100% 一手、最新、权威的官方文档**（特别是 **OpenAI 官方简体中文文档**与 **MCP 官方规范**），并配上了**“大白话黑话词典”**与**“30 天零基础打卡计划”**，直接对应本仓库的可运行代码！

---

## 目录

1. [先扫盲：20 个智能体与排产高频“黑话”大白话翻译词典](#第1章先扫盲20-个智能体与排产高频黑话大白话翻译词典)
2. [第一梯队必读：不写代码也能建立顶级认知的官方战略指南](#第2章第一梯队必读不写代码也能建立顶级认知的官方战略指南)
3. [第二梯队必读：OpenAI Agents SDK 官方中文文档逐章导读地图](#第3章第二梯队必读openai-agents-sdk-官方中文文档逐章导读地图)
4. [第三梯队必读：金蝶 ERP 开放平台、MCP 协议与 Google OR-Tools 官方教程](#第4章第三梯队必读金蝶-erp-开放平台mcp-协议与-google-or-tools-官方教程)
5. [零基础 30 天（4 周）循序渐进学习与仓库实战打卡表](#第5章零基础-30-天4-周循序渐进学习与仓库实战打卡表)

---

## 第1章：先扫盲：20 个智能体与排产高频“黑话”大白话翻译词典

### A. AI 智能体核心词（12 个）

| 常见术语 | 一句话大白话解释 | 在排产项目里的具体例子 |
| :--- | :--- | :--- |
| **LLM（大语言模型）** | 智能体的大脑（如 GPT 系列、DeepSeek、Qwen） | 负责听懂老板说的“王总急单周五前出货” |
| **Prompt / Instructions（提示词/指令）** | 你写给数字员工的《岗位操作规程 SOP》 | “每次排产前必须先查物料齐套，严禁自己心算时间” |
| **Token（词元）** | 大模型计费和阅读长度的单位（约 1 个汉字 ≈ 1~1.5 个 Token） | 一次排产对话消耗 5000 Tokens，成本不到两毛钱 |
| **Context Window（上下文窗口）** | 大模型一次能记住的短期工作台大小 | 不要把几万行库存直接塞满工作台，先在数据库算好摘要再给它 |
| **Hallucination（幻觉）** | 大模型一本正经地胡说八道或算错数 | 大模型自己编造“1号机下午同时做两张单”——所以我们用求解器杜绝它 |
| **Tool / Function Calling（工具/函数调用）** | 大模型主动摁按钮调用你写的 Python 程序 | 大模型决定调用 `inspect_erp_data_health()` 去体检数据 |
| **Structured Outputs（结构化输出）** | 强迫大模型严格按固定表格/JSON 字段填空输出 | 把一段语音转成 `SchedulingConstraints` JSON 对象 |
| **Handoff（任务交接）** | 像医院分诊台一样把对话控制权转交给另一位专家 | 入口机器人发现是排产问题，转交给“排产科长 Agent” |
| **Agents as Tools（智能体作为工具）** | 主管把专业下属当工具使唤，下属干完活交回给主管汇总 | 总控科长先后调用“齐套检查员”和“排产推演员” |
| **Guardrails（安全护栏）** | 进门安检员（输入护栏）+ 出门质检员（输出护栏） | 输出前自动拦截 SQL 注入或未授权回写声明 |
| **HITL（Human-in-the-Loop，人在回路）** | 关键动作自动暂停，等人类点击“批准”才继续往下走 | 回写修改金蝶 ERP 生产单日期前，弹窗等计划员确认 |
| **MCP（模型上下文协议）** | 连接 AI 与外部软件（ERP/MES/数据库）的“USB Type-C 万能插头标准” | 把排产工具打包成标准 FastMCP 服务（见 [`erp_mes_mcp.py`](../../src/aps_agent_foundry/mcp_server/erp_mes_mcp.py)） |

### B. 生产制造与排产核心词（8 个）

| 常见术语 | 一句话大白话解释 | 为什么要采集它？ |
| :--- | :--- | :--- |
| **ERP（企业资源计划，如金蝶）** | 管订单、管账、管BOM配方、管大仓库存的“企业大管家” | 告诉排产系统**“要做什么、做多少、配方是什么、仓库有多少料”** |
| **MES（制造执行系统）** | 盯车间现场每台机器开关机、工人扫码报工到哪一步的“车间监工” | 告诉排产系统**“1000件已经做完600件了，只剩400件要排”** |
| **APS（高级计划与排程）** | 综合考虑产能、物料、工序约束算最优排期表的系统 | 我们要做的就是 **“AI 智能体新一代敏捷 APS”** |
| **MO（Manufacturing Order，生产订单）** | 金蝶里的生产任务单（金蝶云星空表名 `PRD_MO`） | 排产的最核心输入对象 |
| **BOM（Bill of Materials，物料清单）** | 做一台成品需要哪几个零件、各要几个的“做菜菜谱” | 没有 BOM 就没法算原料够不够用 |
| **物料齐套（Kitting）** | 这张订单所需的所有子件原料是不是都到齐了 | 差一颗螺丝都不能上产线，齐套时间决定了**最早可开工时间** |
| **换模 / 换型时间（Setup / Changeover）** | 机器从生产黑色外壳换成白色外壳中间洗机器、换模具的时间 | 排产如果把同颜色订单连着排，能帮工厂省下大量停机换模时间！ |
| **CP-SAT / OR-Tools（约束规划求解器）** | 谷歌免费开源的工业级数学排产计算引擎 | 我们方案里的“算力左脑”，保证排出来的表 100% 零冲突 |

---

## 第2章：第一梯队必读：不写代码也能建立顶级认知的官方战略指南

### 1. OpenAI 官方白皮书：《A Practical Guide to Building Agents》（构建智能体实战指南）
* **官方直达链接**：https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf
* **难度**：⭐（34 页官方精华 PDF） | **建议耗时**：40 分钟
* **重点看什么**：何时该用 Agent vs 普通程序、单智能体演进到多智能体（Manager vs Decentralized）时机、以及多层防御护栏（Layered Guardrails）。

### 2. OpenAI Platform 官方开发者总览与最新模型指南
* **Agents 总览**：https://platform.openai.com/docs/guides/agents
* **最新模型接入指导（`latest-model` & `GPT-6.2 Sol`）**：
  * https://developers.openai.com/api/docs/guides/latest-model
  * https://developers.openai.com/api/docs/models/gpt-6.2-sol
* **重点看什么**：搞清楚底层 `Responses API`（GPT-6.2 系列工具调用须通过 Responses API，Agents SDK 默认即基于此）与上层多智能体、护栏、追踪之间的上下游关系。

---

## 第3章：第二梯队必读：OpenAI Agents SDK 官方中文文档逐章导读地图

> 🌟 **OpenAI Agents SDK 官方简体中文文档总入口**：  
> **https://openai.github.io/openai-agents-python/zh/**

| 阅读顺序 | 官方文档章节与直达链接 | 难度 | 耗时 | 本仓库对应源码/示例位置 |
| :--- | :--- | :--- | :--- | :--- |
| **第 1 站** | **快速开始 (Quickstart)**<br/>https://openai.github.io/openai-agents-python/zh/quickstart/ | ⭐ | 15分钟 | [示例 01 / 02](../../examples/) |
| **第 2 站** | **智能体 (Agents)**<br/>https://openai.github.io/openai-agents-python/zh/agents/ | ⭐ | 25分钟 | [`schemas.py` (`SchedulingConstraints`)](../../src/aps_agent_foundry/schemas.py) |
| **第 3 站** | **工具 (Tools)**<br/>https://openai.github.io/openai-agents-python/zh/tools/ | ⭐⭐ | 30分钟 | [`agents/tools.py`](../../src/aps_agent_foundry/agents/tools.py) |
| **第 4 站** | **运行智能体 (Running agents)**<br/>https://openai.github.io/openai-agents-python/zh/running_agents/ | ⭐⭐ | 20分钟 | [`examples/02_mini_aps_agent.py`](../../examples/02_mini_aps_agent.py) |
| **第 5 站** | **会话记忆 (Sessions)**<br/>https://openai.github.io/openai-agents-python/zh/sessions/ | ⭐ | 15分钟 | `SQLiteSession` 用法 |
| **第 6 站** | **多智能体 (Multi-agent) & 交接 (Handoffs)**<br/>• https://openai.github.io/openai-agents-python/zh/multi_agent/<br/>• https://openai.github.io/openai-agents-python/zh/handoffs/ | ⭐⭐ | 30分钟 | [`agents/orchestrator.py`](../../src/aps_agent_foundry/agents/orchestrator.py) |
| **第 7 站** | **人在回路审批 (Human-in-the-loop)**<br/>https://openai.github.io/openai-agents-python/zh/human_in_the_loop/ | ⭐⭐⭐ | 30分钟 | [`examples/03_hitl_approval_flow.py`](../../examples/03_hitl_approval_flow.py) |
| **第 8 站** | **安全护栏 (Guardrails)**<br/>https://openai.github.io/openai-agents-python/zh/guardrails/ | ⭐⭐ | 20分钟 | [`agents/guardrails.py`](../../src/aps_agent_foundry/agents/guardrails.py) |
| **第 9 站** | **追踪调试 (Tracing)**<br/>https://openai.github.io/openai-agents-python/zh/tracing/ | ⭐ | 15分钟 | [护栏与可观测性指南](../04-ecosystem/evals-guardrails-observability.md) |
| **第 10 站** | **模型配置 (Models — 接入非 OpenAI 模型)**<br/>https://openai.github.io/openai-agents-python/zh/models/ | ⭐⭐ | 20分钟 | [`config.py`](../../src/aps_agent_foundry/config.py) |
| **第 11 站** | **MCP 协议集成 (Model Context Protocol)**<br/>https://openai.github.io/openai-agents-python/zh/mcp/ | ⭐⭐⭐ | 25分钟 | [`erp_mes_mcp.py`](../../src/aps_agent_foundry/mcp_server/erp_mes_mcp.py) & [`examples/04_mcp_client_demo.py`](../../examples/04_mcp_client_demo.py) |

### 官方 GitHub 代码宝藏库
* **源码与示例总仓**：https://github.com/openai/openai-agents-python/tree/main/examples

---

## 第4章：第三梯队必读：金蝶 ERP 开放平台、MCP 协议与 Google OR-Tools 官方教程

1. **Google OR-Tools 官方车间排产教程**：
   * Job Shop 排产模型：https://developers.google.com/optimization/scheduling/job_shop
   * CP-SAT 求解器与 5 态语义定义：https://developers.google.com/optimization/cp/cp_solver
   * Employee Scheduling 班次排班：https://developers.google.com/optimization/scheduling/employee_scheduling
2. **金蝶开放平台与产品文档**：
   * 金蝶云·星空 OpenAPI 官方入口：https://openapi.open.kingdee.com/
   * 金蝶云·星空“启动 APS 排程”官方手册：https://help.open.kingdee.com/dokuwiki/doku.php?id=%E5%90%AF%E5%8A%A8aps%E6%8E%92%E7%A8%8B
   * 金蝶云·苍穹 / 星瀚开发者门户：https://dev.kingdee.com/sub/index/open/api/home
   * 金蝶云·星辰开放平台：https://open.jdy.com/
3. **MCP（Model Context Protocol）官方规范与 Python SDK**：
   * 协议架构文档：https://modelcontextprotocol.io/introduction
   * 官方 Python SDK (`FastMCP`)：https://github.com/modelcontextprotocol/python-sdk
4. **Pydantic 官方文档**：https://docs.pydantic.dev/latest/

---

## 第5章：零基础 30 天（4 周）循序渐进学习与仓库实战打卡表

### 🗓️ 第 1 周：完成首访定界 + 建立正确认知 + 跑通离线引擎与迷你 Agent
* **阅读**：本仓库 [Stage 0 企业需求访谈手册](../00-discovery/enterprise-interview-and-scoping-handbook.md)（重点做完 12 个 P0 首访问题与 A/B/C/D 路线评估）+ `01` 号蓝图 + `02` 号实战教程 + OpenAI 白皮书《A Practical Guide to Building Agents》。
* **动手打卡**：
  * 执行 `uv sync --dev`
  * 跑通 `uv run python examples/01_offline_solver_demo.py`（零 API Key）
  * 配置 `.env` 后跑通 `uv run python examples/02_mini_aps_agent.py`

### 🗓️ 第 2 周：攻克真实工厂数据建模、MCP 协议与生态选型
* **阅读**：本仓库 `03` 号集成指南第 4 章 + `04` 号生态选型指南（搞清 MCP vs Function Tool vs Skills vs RAG）。
* **动手打卡**：
  * 跑通 `uv run python examples/04_mcp_client_demo.py`，体会 `MCPServerStdio` 如何自动发现 FastMCP 工具。
  * 复制 [`data/sample_factory/`](../../data/sample_factory/) 的 JSON 格式，填入你所在工厂脱敏后的 20 张真实订单试排！

### 🗓️ 第 3 周：只读打通金蝶 ERP 接口 + 掌握护栏与评测
* **阅读**：本仓库 `03` 号集成指南第 1~3 章 + `05` 号 Evals 与护栏指南。
* **动手打卡**：
  * 使用测试账套跑通 [`KingdeeK3CloudCollector`](../../src/aps_agent_foundry/connectors/kingdee_k3cloud.py)。
  * 跑通 `uv run python examples/03_hitl_approval_flow.py` 理解审批锁机制。
  * 在 [`evals/scheduling_scenarios.json`](../../evals/scheduling_scenarios.json) 新增 2 个你们厂自己的排产测试场景并跑通 `uv run pytest -v`。

### 🗓️ 第 4 周：套上甘特图前端 + 让 Coding Agent 帮你持续扩展仓库（MVP 交付！）
* **动手打卡**：
  * 用 Streamlit 或 FastAPI + React 套上甘特图看板，结合飞书/钉钉汇报预警。
  * 尝试用 Codex / Claude Code 打开本仓库，让它遵循 [`AGENTS.md`](../../AGENTS.md) 帮你自动新增一个“换模清洗时间”或“用友 U8 连接器”PR，并用 `uv run python scripts/verify_repo.py` 自动验收！
