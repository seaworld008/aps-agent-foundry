# APS Agent Foundry · 工业排产智能体实战

**车间的 CNC 要停机四小时，一张急单承诺今天交付。计划员把它提到第一位，还来得及吗？**

这个仓库用一间可以在本机重放的样例工厂，带你从这句业务问题走到一张逐工序排产表。你可以看到芯片几点到、哪台机床被占用、哪些订单会延期，也可以让 OpenAI Agents SDK 调用同一套计算工具，向计划员解释取舍。

[运行离线示例](#quickstart) · [研究一次重排](#experiment) · [了解系统架构](#architecture) · [选择学习路径](#library) · [查看源码地图](docs/REPO_MAP.md)

## 为什么从工厂排产学 Agent

制造企业的订单、物料、工艺和现场进度往往分开维护。ERP 里有承诺交期，仓库知道芯片还差多少，设备负责人掌握检修窗口，班组长知道哪些工序已经开工。即便每份记录都正确，把它们放在一起，仍要回答一个共同的问题：**哪张单可以在什么时间占用哪台设备？**

这也是学习 Agent 开发时值得做的一道题。语言模型能理解“优先保这张单”，但交期能否兑现，取决于数据和约束。这里可以分开检验三种能力：模型是否选对工具、求解器是否给出可行计划、计划员是否批准执行。

| 如果你是…… | 从这里开始 | 第一次读完可以做什么 |
| --- | --- | --- |
| 第一次接触 Agent 的开发者 | [SDK 入门教程](docs/02-tutorials/openai-agents-sdk-zero-to-one.md) | 给 Agent 注册一个体检工具，让它解释一张单为何被隔离 |
| 生产计划、工艺或实施顾问 | [现场访谈手册](docs/00-discovery/enterprise-interview-and-scoping-handbook.md) | 用最近一次插单确认排程粒度、数据来源和验收口径 |
| 做算法、集成或技术评审的工程师 | [可复现的重排实验](docs/02-tutorials/rescheduling-lab.md) | 单独改变检修或冻结条件，比较延期、跨度与硬约束 |

<a id="quickstart"></a>

## 先在本机排一次

准备 Python 3.11+ 和 [uv](https://docs.astral.sh/uv/)。已有仓库的读者从 `uv sync --dev` 开始。依赖安装好后，示例可以离线运行，无需模型密钥或金蝶账号。

```bash
git clone https://github.com/seaworld008/aps-agent-foundry.git
cd aps-agent-foundry
uv sync --dev
uv run python examples/01_offline_solver_demo.py
```

**第一次读输出，先找三个地方。** 体检清单里，5 张订单中有 1 张缺工艺路线被隔离。齐套报告里，`MO20261202` 缺 200 枚芯片，要等到第 4 小时。求解结果里，先看每版计划的状态和复核结论，再看每张单的完工与交期。[示例代码](examples/01_offline_solver_demo.py) · [脱敏样例数据](data/sample_factory/)

<a id="experiment"></a>

## 读图：一张急单为什么迟了三小时

![两版机台甘特图。基线第 18 小时完工，组合重排第 26 小时完工，CNC 在第 4 至 8 小时检修。](docs/assets/schedule-comparison.svg)

每行是一台设备，每个色块是一道工序，块内数字是工单号末两位。沿橙色 `02` 从 CNC 读到装配，可以追踪这张急单。两版图来自同一快照的一次求解，具体工序可能有等价的最优排法。[放大 SVG 原图](docs/assets/schedule-comparison.svg) · [查看 CSV 工序与检修明细](docs/assets/schedule-comparison.csv)

| 这一次运行 | 方案 A · 常规基线 | 方案 B · 急单、检修、冻结及加班 |
| --- | ---: | ---: |
| 全车间最后一道工序完工 | 第 18 小时 | 第 26 小时 |
| 急单 02 完工（交期为第 11 小时） | 第 11 小时 | 第 14 小时 |
| 延期订单 / 所有订单合计延期 | 0 张 / 0 小时 | 3 张 / 14 小时 |
| 求解与复核 | `OPTIMAL`，通过 | `OPTIMAL`，通过 |

**已经齐料，为什么还要等？** 这张单需要 300 枚芯片，现货只有 100 枚。到货补足时，CNC 恰好进入检修。下面的工序链给出了方案 B 中这张单迟交的具体原因。

![急单工序流程。芯片第 4 小时齐套，CNC 第 8 小时恢复，依次加工和装配各 3 小时，第 14 小时完工。](docs/assets/rush-order-flow.svg)

把检修、冻结和急单一起打开，可以看到组合影响。想知道**哪个条件足以让急单迟交**，需要一次只改一项。在这个快照上，仅提高优先级，急单仍然按时；仅加入检修，它已经会迟交 3 小时。实验讲义提供完整代码、五组结果和后续问题。[动手复现五组实验](docs/02-tutorials/rescheduling-lab.md)

<a id="architecture"></a>

## 系统架构：谁理解要求，谁计算，谁复核

<p align="center">
  <a href="docs/assets/scheduling-architecture.svg"><img src="docs/assets/scheduling-architecture.svg" alt="架构图。计划员通过 Agent 选择工具，体检与齐套从工厂快照取得可排订单和开工下界，CP-SAT 生成排程，验证器独立复核。"></a>
</p>

这套设计让读者可以从三个层次独立入手。

- **学业务数据。** 金蝶 K/3 Cloud 采集器将生产订单、BOM 和即时库存映射为 `FactorySnapshot`。默认示例从 JSON 构造相同的对象，因此在本机就能逐字段核对。真实交期映射、工艺补充和在途来源在集成指南中逐项列出。[金蝶对接与字段映射](docs/03-integrations/kingdee-erp-mes-and-ortools.md)
- **学运筹建模。** Google OR-Tools CP-SAT 把每道工序表达成机台上的一个时间区间，处理齐套、前后工序、机台互斥、检修和冻结。独立验证器读取输出再次检查硬约束，十个离线回归场景覆盖基线、缺料、不可行、冻结等情形。[求解器](src/aps_agent_foundry/solver/ortools_aps.py) · [校验器](src/aps_agent_foundry/solver/validator.py) · [评测场景](evals/README.md)
- **学工具编排。** 总控 Agent 委派体检、齐套和求解三个专员，应用内可使用函数工具。需要跨进程调用时，MCP 服务提供体检、齐套、求解和方案比较四项只读能力。你可以对照两种客户端如何获得同一类答案。[编排实现](src/aps_agent_foundry/agents/orchestrator.py) · [工具与协议选型](docs/04-ecosystem/mcp-tools-skills-decision-guide.md)

## 从对话走到人工审批

计划员说“试算一下”和“采用这一版”会产生不同的后果。前者可以反复比较草案，后者需要核实工单号、版本和开完工时间。仓库用一个交互示例让你亲自批准或拒绝模型发起的工具请求。

![审批时序图。SDK 在写回工具执行前暂停，计划员批准后工具返回模拟回执，拒绝则结束本次写回请求。](docs/assets/approval-sequence.svg)

示例中的写回工具使用 `needs_approval=True`。批准后生成进程内模拟回执，重复幂等键返回 `SKIPPED_DUPLICATE`。正式发布到 ERP/MES 还需接入授权、源单版本核验、持久化与业务回执对账。[审批交互与运行方法](docs/02-tutorials/openai-agents-sdk-zero-to-one.md) · [发布边界及原因](docs/adr/ADR-004-plan-lifecycle-freeze-and-idempotent-publish.md)

**运行在线示例。** 在仓库根目录复制 `.env.example` 为 `.env`。PowerShell 用 `Copy-Item .env.example .env`，macOS / Linux 用 `cp .env.example .env`。选择账号可用的 `OPENAI_API_KEY` 与 `APS_MODEL`，或填写兼容端点的 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`。示例使用脱敏工厂数据。[配置模板](.env.example)

| 示例 | 运行命令 | 留意什么 |
| --- | --- | --- |
| [02 · 两轮排产对话](examples/02_mini_aps_agent.py) | `uv run python examples/02_mini_aps_agent.py` | 第二轮提出检修后，总控如何借助同一个会话解释变化 |
| [03 · 批准或拒绝写回](examples/03_hitl_approval_flow.py) | `uv run python examples/03_hitl_approval_flow.py` | 终端出现审批提示时，核对模型准备传给工具的参数 |
| [04 · 使用 MCP 客户端](examples/04_mcp_client_demo.py) | `uv run python examples/04_mcp_client_demo.py` | 客户端怎样启动本地服务，并调用两个情景的比较工具 |

<a id="library"></a>

## 按你要回答的问题继续读

| 主题 | 文档 | 读完留下什么 |
| --- | --- | --- |
| 企业试点 | [首访与路线选择](docs/00-discovery/enterprise-interview-and-scoping-handbook.md) · [现场核查表与规则卡](docs/00-discovery/field-checklists.md) | 首访 12 问、30 个业务问题、16 项 IT 核查，以及可填写的规则记录 |
| 架构研究 | [系统蓝图](docs/01-architecture/kingdee-aps-blueprint.md) · [四项架构决策](docs/adr/README.md) | 模块分工、实施阶段、方案状态，以及选型背后的取舍 |
| 动手开发 | [Agents SDK 教程](docs/02-tutorials/openai-agents-sdk-zero-to-one.md) · [单因素重排实验](docs/02-tutorials/rescheduling-lab.md) | 一个能体检订单的 Agent，一份可以复算的对照实验 |
| 数据集成 | [金蝶、MES 与求解模型](docs/03-integrations/kingdee-erp-mes-and-ortools.md) | 字段来源、映射缺口、目标函数与求解状态 |
| 工程评审 | [工具与协议选型](docs/04-ecosystem/mcp-tools-skills-decision-guide.md) · [评测、护栏与追踪](docs/04-ecosystem/evals-guardrails-observability.md) | 工具选择依据、历史回放口径和异常定位方法 |
| 系统学习 | [30 天学习计划与官方资料](docs/05-learning-path/official-resources-and-30day-plan.md) · [跟一张订单读源码](docs/README.md) | 分阶段练习、术语索引，以及从数据到测试的阅读顺序 |
| 接手维护 | [源码与测试地图](docs/REPO_MAP.md) · [扩展手册](docs/EVOLUTION.md) · [贡献指南](CONTRIBUTING.md) | 新增连接器、排产约束或护栏时要改哪些文件、怎样验证 |

[项目维护契约](AGENTS.md) · [持续集成](https://github.com/seaworld008/aps-agent-foundry/actions/workflows/ci.yml) · [变更记录](CHANGELOG.md) · [MIT 许可证](LICENSE)
