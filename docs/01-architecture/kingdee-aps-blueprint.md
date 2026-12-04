# 从生产订单到机台排程

[文档中心](../README.md) / 系统架构

计划员提出“优先保这张单”时，系统需要知道三个事实：订单何时齐料、它要走哪些工序、对应机台何时可用。模型可以帮助计划员表达取舍，起止时间由求解器计算。先看本地示例的数据流，再判断企业试点需要补哪些接口。

## 一次重排经过哪些模块

```mermaid
flowchart TB
    orders["订单 · 库存 · 工艺"] --> snap["工厂快照"]
    ask["计划员提出要求"] --> agent["Agent 选择工具"]
    snap --> checks["体检与物料齐套"]
    agent -->|调用| checks
    agent -->|急单与检修条件| solve["CP-SAT 计算工序排程"]
    checks -->|可排订单与开工下界| solve
    solve --> audit["独立校验"]
    audit -->|状态与工序明细| report["计划员查看草案与延期"]
    classDef data fill:#e8f1f4,stroke:#547988,color:#183847
    classDef compute fill:#d7efea,stroke:#368378,color:#153e39
    classDef human fill:#fbeddc,stroke:#ac7741,color:#573817
    class orders,snap data
    class checks,solve,audit compute
    class ask,report human
```

离线示例由 Python 顺序调用这些模块。对话示例由总控 Agent 调用体检、齐套和求解三个专员，再向计划员汇报。求解工具内部会重新读取样例并执行体检、齐套和校验。团队中还有一个可单独使用的规则翻译 Agent。[离线调用顺序](../../examples/01_offline_solver_demo.py) · [Agent 编排](../../src/aps_agent_foundry/agents/orchestrator.py) · [工具实现](../../src/aps_agent_foundry/agents/tools.py)

## 先把现场的五类数据对齐

| 计划员关心什么 | 建议核实的来源 | 参考模型怎样表达 |
| --- | --- | --- |
| 哪些单还要做、何时交 | ERP 工单行、订单变更、入库或报工实绩 | `ProductionOrder.qty`、`due_hour`、`priority` |
| 每道工序在哪里做、做多久 | 工艺路线、工艺员维护的定额或 MES | `RoutingStep` 指定机台、顺序、每小时产量 |
| 原料最早几点齐套 | BOM、WMS 可用量、采购确认到货时间 | `BomItem` 表达单耗，`InventoryItem` 表达现货及一批在途 |
| 哪段时间能上机 | 设备台账、检修单、班次日历 | 样例支持一段机台检修窗口，加班开关延长求解时域 |
| 哪些安排已经不能动 | MES 报工、已下发计划和冻结窗口 | 调用方把确认的工序作为 `FrozenTaskLock` 传给求解器 |

现场应约定排程零点、时间单位和快照有效期。对比两种方案时固定输入快照，只改需要研究的条件；同时改了多项就只能解释组合情景的效果。生产接入还需处理工单行标识、批量变更和跨系统采集时差。[字段定义](../../src/aps_agent_foundry/schemas.py) · [访谈核查表](../00-discovery/field-checklists.md)

## 同一张计划上的三个判断

| 判断 | 依据 | 应怎样读 |
| --- | --- | --- |
| 求解器找到了什么 | `solver_status` | `FEASIBLE` 表示找到可行解，`OPTIMAL` 表示对当前模型及目标证明了最优 |
| 排出的工序能否通过复核 | `validation.passed`、`violations` | 检查建模范围内的工序、齐套、机台占用、停机和冻结，延期仍需看订单汇总 |
| 现场能否按这版派工 | `snapshot_id`、`plan_version`、审批、业务回执 | 核对所批版本、现场数据新鲜度和下发结果 |

求解器生成 `DRAFT`。模型还定义了 `APPROVED`、`PUBLISHED`、`STALE` 和 `PARTIAL_FAILURE`。审批演示将中断交给计划员，并在批准后调用模拟工具。现场发布流程还要保存版本和批准身份，在提交前校验源单版本，逐项记录业务结果，部分失败时按回执对账。[方案与发布决策](../adr/ADR-004-plan-lifecycle-freeze-and-idempotent-publish.md)

## 一个计划版本如何接受检查

以示例 01 的重排为例，先按 `snapshot_id` 找到输入，再按 `plan_version` 找到草案。看单张订单时用 `order_summaries` 比较承诺和预计完工；研究设备占用时要展开 `gantt_tasks`。两张表的粒度不同：一张订单里可以有多道工序。

| 计划员的问题 | 对照字段 | 在样例中如何判断 |
| --- | --- | --- |
| 可以把 02 单更早交给装配吗？ | `step_seq`、`machine_id`、`end_hour` | 装配必须等上一步 CNC 完工，同一时间还要有可用装配线 |
| 为什么 04 单固定在第 0–2 小时？ | `frozen_tasks` 的订单、工序与锁定区间 | 示例显式传入该锁。现场需用已下发计划和报工生成锁定范围 |
| 哪一版可以发给班组？ | `validation`、审批记录、版本新鲜度 | 样例可以证明已建模的约束通过复核；正式下发还需要发布服务记录审批与回执 |

从入口逐步验证这三个判断，可对照[单因素重排实验](../02-tutorials/rescheduling-lab.md)。想知道为什么把验证器放在求解器之外，阅读[双引擎决策](../adr/ADR-001-dual-engine-llm-plus-ortools.md)。

## 从参考代码到车间试点

下面的 12 周是讨论排期的模板。先用一次真实插单或停机事件定范围，再与工厂共同确定每阶段的验收条件。

| 阶段 | 工作 | 退出条件 |
| --- | --- | --- |
| 第 1–2 周 · 离线回放 | 选一个车间，计划员给出历史输入、人工基线和例外规则 | 同一工单能跨数据源关联，计划员能逐项核对结果 |
| 第 3–5 周 · 只读对接 | IT 与实施顾问核实版本、测试账套、字段单位、工艺定额 | 取数可重复，缺项有处理人，能还原试算输入 |
| 第 6–8 周 · 影子运行 | 计划员并行比较人工方案与候选方案，记录延期和人工修改原因 | 双方确认硬约束、目标顺序、允许解冻的例外及可接受耗时 |
| 第 9–12 周 · 受控发布试点 | 按授权范围接入审批、持久化回执、冲突检测与失败对账 | 能追踪到单据行，演练重复提交、部分失败和人工接管 |

计划员负责业务基线与验收，工艺和物控人员确认工时与齐套，IT 核实字段和权限，开发人员实现适配与约束。估算成本时分别记录实施工时、厂商授权、每次重排的模型与求解消耗、后续维护。[访谈与预算口径](../00-discovery/enterprise-interview-and-scoping-handbook.md) · [评测与影子运行](../04-ecosystem/evals-guardrails-observability.md)
