# APS Agent Foundry · 面向生产制造业的智能排产 Agent

[![制造业 · 高级计划与排程](docs/assets/badges/manufacturing-aps.svg)](#approach)
[![物料 · 齐套核算](docs/assets/badges/material-readiness.svg)](src/aps_agent_foundry/services/kitting.py)
[![计划 · 急单重排](docs/assets/badges/rescheduling.svg)](docs/02-tutorials/rescheduling-lab.md)
[![Agent · 自然语言提取](docs/assets/badges/agent-intent.svg)](docs/02-tutorials/openai-agents-sdk-zero-to-one.md)
[![求解 · OR-Tools CP-SAT](docs/assets/badges/cp-sat.svg)](src/aps_agent_foundry/solver/ortools_aps.py)
[![方案 · 独立校验](docs/assets/badges/validation.svg)](src/aps_agent_foundry/solver/validator.py)

**项目愿景是让生产计划员能用日常语言提出排产要求，拿到经得起车间核对的计划。** 当急单插入、设备停机或物料晚到，计划员要知道哪些任务还能动、哪台设备有空、保住一张单会影响谁的交期。APS Agent Foundry 为这些制造业共性问题提供可运行的参考实现、建模方法和现场试点指南。

[项目方法](#approach) · [代表案例](#cable-case) · [启动工作台](#quickstart) · [系统架构](#architecture) · [学习与现场试点](#library)

<a id="approach"></a>

## 如何把车间要求变成可审阅的计划

| 计划员要回答的问题 | 项目采用的方法 |
| --- | --- |
| 这次重排依据哪一版订单、库存和设备状态？ | 把同一时点的需求、物料、工艺和资源整理为带版本的工厂快照。 |
| “先保这张单”具体要改什么？ | Agent 提取订单、机台和时间窗口，计划员确认后再试算。 |
| 新计划在车间排得下吗？ | OR-Tools CP-SAT 计算工序起止，独立校验器核对物料、机台、顺序与冻结任务。 |
| 这版草案值得采用吗？ | 在同一快照上比较延期、阻塞和移动的工序，把改变的订单交给计划员审阅。 |

把这套方法带到另一个车间，第一步是确认**最小可排单位**。装配车间可能按工单或批次转序；连续加工还要说明一批能否暂停、拆分或跨班。单位、工艺路线和硬约束经现场确认后，才能编写对应的数据映射、求解规则和回归用例。[企业首访与试点定界](docs/00-discovery/enterprise-interview-and-scoping-handbook.md) · [架构决策](docs/adr/README.md) · [扩展工作流](docs/EVOLUTION.md)

<a id="cable-case"></a>

## 代表案例 · 机器人高柔电缆排产实战

**护套线上午要停 90 分钟，一盘 200 米的急单要到 08:45 才齐料。先保这张单，其他订单要等多久？** 当前可运行的工作台用这个案例演示如何从工厂快照、排产规则一路追到逐单交期。

![机器人高柔电缆案例工作台：左侧显示机台甘特图，右侧设置急单与检修，下方逐单比较交期。](docs/assets/cable-workbench.png)

### 为什么用一盘线缆做案例

工业机器人本体用电缆需要适应反复运动。对计划员来说，同一产品族也可能有多种规格，每种规格的芯线用量、线速、可用机台和交付盘长都可能不同。两段短线即使总长度足够，也可能无法交付一盘客户要求的连续长度。

本案例以**某工业线缆制造企业**为背景，选取从已备绝缘线芯开始的生产段，覆盖成缆、护套挤出、成品检验与收盘。公开样例中的订单、线速、设备、库存和交期均为模拟值。客户订单、机台实测产能、班次和历史人工计划应在企业本机导入。首轮试点要回答的是计划员能否更快拿出可审阅的草案，以及这份草案将交期风险转移到了哪张单。[试点规则卡与取数清单](docs/00-discovery/field-checklists.md) · [影子运行与验收记录](docs/04-ecosystem/evals-guardrails-observability.md)

<a id="quickstart"></a>

### 在本机开始一次排产早会

准备 Python 3.11+ 和 [uv](https://docs.astral.sh/uv/)。在仓库根目录执行：

```bash
uv sync --dev
uv run aps-workbench
```

打开 [本地试排工作台](http://127.0.0.1:8765/)。首次启动默认读入样例。安装依赖后，表单试排、甘特图和导出均可离线使用。

1. **看基线。** 样例有四张工单，三个设备工位。`CBL-04` 的线芯缺口为 900 米，点开阻塞清单可以追到材料。其余三单共五盘，排出十五道盘工序。
2. **改一个条件。** 选择护套线 `SHEATH-1`，输入相对零点的第 90 至 180 分钟（09:30–11:00），先只试算检修，再勾选急单 `CBL-02` 重新试算。核对冻结的 `CBL-01` 第一盘首工序。
3. **带走结果。** 点击甘特图色块查看工单、盘号和机台，分别导出工序、交期差异、库存或阻塞清单。下载 Excel 模板或 CSV ZIP，替换资料并导回同一个页面，即可试自己的班次。[计划员图文操作手册](docs/02-tutorials/planner-workbench.md)

<a id="experiment"></a>

### 同一天检修，急单提权有什么用

![同一快照的成缆、护套和检验机台排程，按工单和盘号标注。](docs/assets/schedule-comparison.svg)

下面是当前模拟快照经 CP-SAT 求解并通过独立校验的一次结果。延期按**订单最后一盘的完工时刻**与承诺交期比较；阻塞单单独计数。

| 场景 | 可排 / 阻塞 | 急单 CBL-02 完工 | 急单延期 | 全部可排订单合计延期 |
| --- | --- | --- | ---: | ---: |
| 正常班次 | 3 / 1 | 11:10 | 0 分钟 | 53 分钟 |
| 护套线检修 | 3 / 1 | 14:55 | 205 分钟 | 433 分钟 |
| 相同检修，优先 CBL-02 | 3 / 1 | 13:55 | 145 分钟 | 435 分钟 |

**这个取舍值得让人来拍板。** 在相同检修窗口下，优先 02 单让它提前 60 分钟，却让 01 单多迟 62 分钟。两版都满足建模范围内的硬约束。是否接受这笔交换，要由计划员根据承诺和客户影响决定。截图与结果表反映教学工厂的试算，现场提效需要用实际编排工时和执行记录衡量。[放大矢量甘特图](docs/assets/schedule-comparison.svg) · [逐盘 CSV](docs/assets/schedule-comparison.csv) · [四组对照实验与代码](docs/02-tutorials/rescheduling-lab.md)

<p align="center">
  <a href="docs/assets/rush-order-flow.svg"><img src="docs/assets/rush-order-flow.svg" alt="200 米急单从线芯齐套、成缆、护套挤出到检验收盘的工序与停机条件"></a>
</p>

<a id="architecture"></a>

### 案例架构 · 谁理解要求，谁计算，谁复核

<p align="center">
  <a href="docs/assets/scheduling-architecture.svg"><img src="docs/assets/scheduling-architecture.svg" alt="计划员在本地选择快照，确认急单和停机条件，CP-SAT 计算后由独立验证器复核"></a>
</p>

| 层次 | 在线缆案例中如何实现 | 从哪里开始读 |
| --- | --- | --- |
| 快照与业务语义 | 七张表统一排程零点、米数、物料单位、机台班次和冻结盘工序；导入时指出问题表和行 | [字段映射与金蝶只读接入](docs/03-integrations/kingdee-erp-mes-and-ortools.md) |
| 约束求解 | 每盘连续加工，准备占机，工序按顺序，物料、班次、检修、机台资格和冻结同时生效 | [系统蓝图](docs/01-architecture/kingdee-aps-blueprint.md) · [求解与校验代码地图](docs/REPO_MAP.md) |
| 自然语言与工具 | 在线模型提取可编辑条件；确认后本地求解；跨进程使用绑定到同一快照的只读 MCP 工具 | [Agents SDK 教程](docs/02-tutorials/openai-agents-sdk-zero-to-one.md) · [MCP 选型与调用](docs/04-ecosystem/mcp-tools-skills-decision-guide.md) |
| 人工审阅与签收 | 网页出草案与 CSV，SDK 示例在模拟签收前展示参数并暂停，批准或拒绝后恢复 | [签收演示](examples/03_hitl_approval_flow.py) · [发布边界](docs/adr/ADR-004-plan-lifecycle-freeze-and-idempotent-publish.md) |

<p align="center">
  <a href="docs/assets/approval-sequence.svg"><img src="docs/assets/approval-sequence.svg" alt="计划员核对版本，SDK 暂停并等待批准，工具返回模拟签收回执"></a>
</p>

### 四个案例运行入口

| 运行命令 | 需要模型 | 能观察什么 |
| --- | --- | --- |
| `uv run python examples/01_offline_solver_demo.py` | 否 | 同一快照的逐单延期、阻塞物料、版本和复核 |
| `uv run python examples/02_mini_aps_agent.py` | 是 | 自然语言提取、人工确认、调用本地求解与结果解释 |
| `uv run python examples/03_hitl_approval_flow.py` | 是 | `needs_approval=True` 的中断、恢复与模拟回执 |
| `uv run python examples/04_mcp_client_demo.py` | 否 | 真正的 stdio 子进程、工具发现与两版方案比较 |

需要在线模型时，从 [.env.example](.env.example) 复制本地配置。填写账号可用的 `OPENAI_API_KEY` 和 `APS_MODEL`，或兼容端点的 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`。独立进程可用 `APS_CABLE_INPUT` 指向同一份本地 Excel 或 ZIP，并按快照 ID 对账。

<a id="library"></a>

## 按角色继续阅读

| 读者 | 阅读与实践 | 交付物 |
| --- | --- | --- |
| 企业负责人、计划员 | [企业首访](docs/00-discovery/enterprise-interview-and-scoping-handbook.md) → [工作台操作](docs/02-tutorials/planner-workbench.md) → [试点验收](docs/04-ecosystem/evals-guardrails-observability.md) | 首期车间与产品族、两版计划差异、十次试排记录 |
| 工艺、质量、物控与 IT | [现场核查与规则卡](docs/00-discovery/field-checklists.md) → [数据导入](docs/03-integrations/kingdee-erp-mes-and-ortools.md) | 可排的工单行、可信线速、物料单位、冻结与班次边界 |
| 新手开发者 | [跟一盘线缆读源码](docs/README.md) → [SDK 入门](docs/02-tutorials/openai-agents-sdk-zero-to-one.md) → [30 天学习路线](docs/05-learning-path/official-resources-and-30day-plan.md) | 可运行的本地原型和一份对照实验 |
| 算法与平台工程师 | [架构决策](docs/adr/README.md) → [实验讲义](docs/02-tutorials/rescheduling-lab.md) → [场景断言](evals/README.md) | 可扩展的约束、独立反例测试和同版本复现 |

[仓库地图](docs/REPO_MAP.md) · [维护工作流](docs/EVOLUTION.md) · [贡献指南](CONTRIBUTING.md) · [变更记录](CHANGELOG.md) · [MIT 许可证](LICENSE)
