# 🏭 APS Agent Foundry (`aps-agent-foundry`)

**Agent-First Industrial Scheduling (APS) Reference Repository & Zero-to-One Learning Foundry**  
**金蝶 ERP + 生产制造系统（MES/WMS）× OpenAI Agents SDK × MCP × Google OR-Tools 智能排产全栈实战与模范仓库**

[![CI](https://github.com/seaworld008/aps-agent-foundry/actions/workflows/ci.yml/badge.svg)](https://github.com/seaworld008/aps-agent-foundry/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg)](pyproject.toml)
[![OpenAI Agents SDK](https://img.shields.io/badge/OpenAI-Agents%20SDK-412991.svg)](https://openai.github.io/openai-agents-python/zh/)
[![MCP Ready](https://img.shields.io/badge/MCP-MCPServer%20v2-00A67E.svg)](src/aps_agent_foundry/mcp_server/erp_mes_mcp.py)

---

> **这是一个怎样的仓库？**
> 1. **给零基础转入 AI Agent 开发的朋友**：提供从“大白话科普 → 6 块乐高代码积木 → MCP/Tools/Skills/RAG 选型全景 → 30 天打卡地图”的完整学习路径，无需昂贵培训，照着读、照着跑就能上手。
> 2. **给准备在制造业落地的技术团队**：不玩虚无缥缈的聊天玩具，直接交付一套 **“大模型右脑编排 + 运筹求解器左脑计算 + 金蝶 K/3 Cloud 只读采集 + FastMCP 标准服务 + 人工审批锁（HITL）”** 的生产级可运行参考实现。
> 3. **为人机共驾（Agent-First）持续演进设计**：仓库内置 `AGENTS.md`、架构决策记录（ADRs）、`docs/REPO_MAP.md`、`evals/` 回归评测集与 `scripts/verify_repo.py` 自动化校验门禁——未来无论是人类工程师还是 AI Coding Agent 接手扩展，都能零幻觉、不破坏红线地持续迭代。

---

## 🧠 核心架构一图看懂：绝不让大模型“心算”排产表！

工业智能排产最核心的一条铁律：**大语言模型擅长听懂人话、查账体检、翻译规则和写诊断报告；严密不撞车的生产排期表，必须交给确定性运筹求解器（Google OR-Tools）计算！**

```mermaid
flowchart LR
    User["👨‍💼 PMC 计划员 / 生产主管<br/>自然语言指令与人工审批"] --> GuardIn["🛡️ Input Guardrail<br/>权限与注入拦截"]
    GuardIn --> Sup["🧠 右脑：OpenAI Agents SDK 总控科长<br/>（意图理解 · 数据体检 · 规则翻译 · 方案解释）"]

    subgraph Connectors["🏭 异构生产数据源（适配器解耦 + MCP）"]
        KD["金蝶 ERP (K/3 Cloud)<br/>PRD_MO / ENG_BOM / STK_Inventory"]
        MES["MES / WMS / 车间 Excel<br/>报工进度 · 设备故障 · 换模日历"]
    end

    Sup <-->|"只读采集与快照体检"| Connectors
    Sup -->|"结构化 SchedulingConstraints JSON"| Solver["🧮 左脑：Google OR-Tools CP-SAT<br/>（毫秒级 100% 零冲突排产引擎）"]
    Solver -->|"SchedulePlan + 独立数学复核"| Sup
    Sup -->|"🔒 needs_approval=True 挂起审批"| HITL["✍️ 人类计划员点击批准<br/>才可安全回写金蝶"]
```

---

## ⚡ 1 分钟极速体验（双轨起步，零 API Key 也能跑！）

首先安装 [`uv`](https://docs.astral.sh/uv/) 并同步项目依赖：

```bash
git clone https://github.com/seaworld008/aps-agent-foundry.git
cd aps-agent-foundry
uv sync --dev
```

### 轨道 A：零 API Key 立即跑通排产核心引擎（100% 离线免费！）
还没申请 OpenAI 或国产大模型 Key？直接运行 1 号示例，亲眼体验**工厂脏数据体检 ➔ 物料齐套核算 ➔ OR-Tools 多工序排产 ➔ 突发急单插单 + CNC 故障检修重排对比 ➔ 数学零冲突校验**：

```bash
uv run python examples/01_offline_solver_demo.py
```

### 轨道 B：体验完整的 OpenAI Agents SDK + MCP + 人工审批闭环
复制环境变量模板并填入 OpenAI Key（**或填写 DeepSeek / 通义千问等兼容接口地址**）：

```bash
cp .env.example .env   # Windows PowerShell 用: copy .env.example .env
```

然后按顺序体验 3 个渐进式 Agent 实战脚本：
1. **智能体双引擎对话 + 多轮记忆**：`uv run python examples/02_mini_aps_agent.py`
2. **回写金蝶前强制暂停等人工审批（HITL）**：`uv run python examples/03_hitl_approval_flow.py`
3. **Agent 通过标准 `MCPServerStdio` 协议连接车间 MCP 服务**：`uv run python examples/04_mcp_client_demo.py`

---

## 📚 从零基础学习到工业级落地的完整阅读导航

| 阶段 | 文档 / 模块入口 | 面向读者 | 核心解决什么问题 |
| :--- | :--- | :--- | :--- |
| **第 0 站：现场访谈与定界** | [00-企业需求访谈与实施路线决策手册](docs/00-discovery/enterprise-interview-and-scoping-handbook.md) | **首访必带！** 业务、PMC、IT、实施顾问 | **12 个 P0 首访问题 + 30 个生产细则 + 16 项 IT 核查 + A/B/C/D 四路线决策 + 规则卡模板** |
| **第 1 站：全局蓝图** | [01-金蝶ERP智能排产Agent总体规划与架构方案](docs/01-architecture/kingdee-aps-blueprint.md) | 创始人、PMC 主管、架构师 | 大白话讲透 Agent、双引擎架构、排产五要素、9 态方案生命周期与安全防线 |
| **第 2 站：SDK 入门** | [02-小白零基础入门 OpenAI Agents SDK 实战教程](docs/02-tutorials/openai-agents-sdk-zero-to-one.md) | 零基础 / 转型开发者 | 6 块乐高积木拆解（`Agent`、`@function_tool`、`output_type`、`as_tool`、`needs_approval`、`SQLiteSession`）+ 国产模型配法 |
| **第 3 站：系统对接** | [03-金蝶 ERP、MES 采集与 OR-Tools 求解指南](docs/03-integrations/kingdee-erp-mes-and-ortools.md) | 后端、ERP/MES 实施工程师 | 金蝶全产品线对比、K/3 Cloud 5 张核心表单字段字典、分页采集器、MCP 封装、OR-Tools 多工序建模 |
| **第 4 站：技术选型** | [04-Agent 生态全景：MCP / Tools / Skills / RAG 适用边界](docs/04-ecosystem/mcp-tools-skills-decision-guide.md) | 技术负责人、架构师 | 彻底分清何时用 `@function_tool`、何时建 `MCP`、何时写 `Skill`、何时用 `RAG`（为什么不能把实时库存塞进向量库！） |
| **第 5 站：生产工程化** | [05-生产级 Agent 三支柱：Evals、Guardrails 与可观测性](docs/04-ecosystem/evals-guardrails-observability.md) | 工程团队、QA | 评测驱动开发、多层安全护栏、Tracing 抓虫、上下文预算与 Token 成本控制 |
| **第 6 站：学习地图** | [06-官方必读文档清单、黑话词典与 30 天打卡计划](docs/05-learning-path/official-resources-and-30day-plan.md) | 所有学习者 | 20 个术语大白话词典 + OpenAI 官方中文文档逐章精读表 + 30 天拿原型打卡计划 |

---

## 🗂️ 仓库工程结构速览

```text
aps-agent-foundry/
├── AGENTS.md                        # 🤖 AI Coding Agent 优先维护宪章（严格 <= 200 行）
├── CLAUDE.md                        # Thin shim pointing to AGENTS.md
├── pyproject.toml                   # 现代 uv / hatchling 工程配置与 Ruff/Pytest 规范
├── data/sample_factory/             # 脱敏工厂沙盘数据（含 1 条故意制造的缺工艺脏数据用于体检演示）
├── docs/
│   ├── REPO_MAP.md                  # 🗺️ 全仓活地图（模块索引与边界定义）
│   ├── EVOLUTION.md                 # ♻️ Agent 持续维护与演进作业手册
│   ├── adr/                         # 📐 架构决策记录（ADR-001 ~ ADR-004）
│   └── 00-discovery/ .. 05-learning-path/
├── src/aps_agent_foundry/
│   ├── schemas.py                   # Pydantic v2 统一工业排产语义模型（Canonical Schema）
│   ├── config.py                    # OpenAI 官方 & 国产兼容模型（DeepSeek/Qwen）统一配置工厂
│   ├── connectors/                  # 数据采集层（ERPConnector 抽象 + 示例工厂 + 金蝶云星空分页采集）
│   ├── services/                    # 排产前数据体检（data_health）与物料齐套核算（kitting）
│   ├── solver/                      # Google OR-Tools CP-SAT 求解引擎 + 独立数学零冲突验证器
│   ├── mcp_server/                  # 标准 FastMCP 服务（支持 stdio / streamable-http）
│   └── agents/                      # OpenAI Agents SDK 多智能体编排、HITL 工具与输入/输出护栏
├── examples/                        # 4 个由浅入深可直接运行的实战脚本
├── evals/                           # 8 大工厂真实场景回归评测集（scheduling_scenarios.json）
├── tests/                           # 单元测试、契约校验与评测自动化测试套件
└── scripts/verify_repo.py           # 🛡️ Agent-First 仓库体检门禁（查文档死链、编译、防膨胀）
```

---

## 🤖 为什么说这是“为 Agent 优先维护与持续进化而设计”的仓库？

如果你打算让 **Codex / Claude Code / Antigravity / Cursor** 帮你自动往这个仓库里加“用友 U8 连接器”、“换模时间矩阵约束”或“最新 OpenAI Agents SDK 特性”，本仓库已经铺好了完整轨道：

1. **三层防幻觉上下文体系**：`AGENTS.md`（精简红线与命令）➔ `docs/REPO_MAP.md`（1 跳精准定位模块）➔ `docs/EVOLUTION.md` & `docs/adr/`（清晰解释“为什么这么设计”）。
2. **不依赖外部 Key 的 100% 确定性门禁**：每次改动后运行下面 4 条命令即可毫秒~秒级验明正身（并已接入 GitHub Actions CI 自动拦截坏提交）：
   ```bash
   uv run ruff check .
   uv run pytest -v
   uv run python scripts/verify_repo.py
   uv run python examples/01_offline_solver_demo.py
   ```
3. **内置 Agent 专属 Issue 模板**：在 GitHub 上使用 [Agent-First Evolution Task](.github/ISSUE_TEMPLATE/agent_evolution_task.md) 模板派单给编码智能体，直接附带边界与验收标准。

---

## 🌐 精选官方权威入口

* **OpenAI Agents SDK 官方简体中文文档**：https://openai.github.io/openai-agents-python/zh/
* **OpenAI 官方实战白皮书（PDF）**：https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf
* **Model Context Protocol (MCP) 官方文档**：https://modelcontextprotocol.io/introduction
* **Google OR-Tools 官方车间排产教程**：https://developers.google.com/optimization/scheduling/job_shop
* **金蝶开放平台文档中心**：https://open.kingdee.com/

---

## 📄 开源协议与贡献

本项目采用 [MIT License](LICENSE) 开源。欢迎通过 [CONTRIBUTING.md](CONTRIBUTING.md) 提交连接器扩展、排产约束优化或学习笔记改进！
