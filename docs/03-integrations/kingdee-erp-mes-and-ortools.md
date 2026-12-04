# 从金蝶表单到 OR-Tools 约束

[文档中心](../README.md) / 数据与求解

本章沿一条数据链排查问题：源单据 → `FactorySnapshot` → 齐套报告 → `SchedulePlan`。排查“为什么把这张单排到下午”时，先找输入里的交期、数量、可用料与工艺，再看模型施加了哪些限制。

## 确认产品、账号和取数范围

现有采集器面向金蝶云·星空 K/3 Cloud。苍穹 / 星瀚、星辰需要核实各自的开放接口和授权；老版本 K/3 WISE、KIS 应先向实施方核实可用的查询接口、只读视图或导出方式。已有 APS 的企业可以现场演示一次“传参、试算、取结果”，决定是否复用现有引擎。[现场核查表](../00-discovery/field-checklists.md)

`KingdeeConfig.from_env()` 从进程环境读取 `KINGDEE_SERVER_URL`、`KINGDEE_ACCT_ID`、`KINGDEE_USERNAME`、`KINGDEE_APP_ID`、`KINGDEE_APP_SEC`。如使用仓库根目录的 `.env`，独立调用采集器前先运行 `load_project_env()`。用测试账套的只读应用和用户验证字段及组织范围。[模板](../../.env.example) · [只读采集器](../../src/aps_agent_foundry/connectors/kingdee_k3cloud.py)

| 来源 | 实际使用的字段或输入 | 映射与边界 |
| --- | --- | --- |
| 生产订单 `PRD_MO` | `FBillNo`、物料编码及名称、`FQty`、`FStockInQuaAuxQty`、`FPlanFinishDate`、`FStatus` | 读取审核且状态为 3、4 的订单。目前剩余量至少取 1；交期用行序 `24 + 8 × idx` 小时占位。现场要处理已完工行、单据行主键和真实交期 |
| BOM `ENG_BOM` | 母件、`FTreeEntity_FChildItemId.FNumber`、`FNumerator`、`FDominator` | 审核且启用的单层 BOM。分子/分母折算单耗，需与工艺员确认版本、单位和损耗 |
| 即时库存 `STK_Inventory` | `FMaterialId.FNumber`、`FAvailableQty` | 查询 `FBaseQty > 0` 的行后按物料汇总。仓库范围、锁库与待检口径须核实 |
| 工艺路线（候选表 `ENG_Route`） | `extra_routings` 参数 | 调用方传入 `RoutingStep` 列表，采集器据此生成机台清单 |
| 采购在途（候选表 `PUR_PurchaseOrder`） | `incoming_qty`、`arrival_hour` | 样例 JSON 提供这些值。接入实际采购到货还需实现映射 |

采集器用 `ValidateUserByAppSecret` 登录，复用同一 HTTP 会话。`ExecuteBillQuery` 每页默认 1000 行，按 `StartRow`、`Limit` 翻页，遇到空页或短页结束。当前快照标识为固定字符串 `KINGDEE_LIVE_SNAPSHOT`，试点需要约定可追踪的快照编号。[分页与认证测试](../../tests/test_kingdee_connector.py)

## 对接时先复现一张单

1. 以工单行、物料和设备编码关联 ERP、MES、WMS。建立统一排程零点，把交期和到料换成相对小时。
2. 将现场记录映射为 `ProductionOrder`、`BomItem`、`InventoryItem` 和 `RoutingStep`，再组合成 `FactorySnapshot`。用 `run_data_health_check` 查看 `ERROR` 和 `WARNING`。
3. 对可排订单运行 `run_kitting_analysis`。显式急单按传入顺序先分配，其余按业务优先级、交期分配。现货不足时尝试分配在途；仍不足时记录严重短缺，最早开工时间取快照时域末端。加班可延长求解时域，因此现场需要单独确认严重缺料的阻断策略。

可重复执行的对照实验使用样例和模拟 HTTP 响应。

```bash
uv run pytest -v tests/test_kingdee_connector.py tests/test_data_health_and_kitting.py
```

[快照协议](../../src/aps_agent_foundry/connectors/base.py) · [齐套实现](../../src/aps_agent_foundry/services/kitting.py)

## 求解器计算什么

每道工序绑定工艺指定的机台，耗时取 `ceil(数量 / 每小时产能)`，至少 1 小时。首工序起点受齐套时点约束，后续工序必须等待前序完工。求解器在检修机台上放入固定时间块，对同机全部区间施加 `NoOverlap`。工序可在前一个区间的结束时刻立即开始。

| 条件或目标 | 实现细节 |
| --- | --- |
| 已冻结的任务 | 调用方传入 `FrozenTaskLock`，起止时间固定，指定机台和时长要与工艺一致 |
| 开启加班 | 求解时域延长 12 小时，班次、人员和加班成本需要单独建模 |
| `due_date_first` | 最小化加权延期小时总和加完工跨度。显式急单、基础优先级 ≥ 2、普通单的延期权重依次为 100、30、10 |
| `makespan_first` | 最小化 100 倍完工跨度加加权延期 |
| `stability_first` | 综合 10 倍加权延期、完工跨度与各工序开工时点之和。与上一版的移动订单数另行比较 |

`OPTIMAL` 和 `FEASIBLE` 均有解，前者证明了当前目标下的最优性。`INFEASIBLE` 表明当前模型无可行解，`UNKNOWN` 表明尚无结论，`MODEL_INVALID` 要排查模型或输入（例如冻结时长与工艺冲突）。独立校验返回 `passed` 与 `violations`。[求解器](../../src/aps_agent_foundry/solver/ortools_aps.py) · [独立校验](../../src/aps_agent_foundry/solver/validator.py) · [回归测试](../../tests/test_ortools_solver.py)

## 通过 MCP 共享能力

MCP 服务默认读取样例快照，提供四个只读工具。`aps_get_data_health_report` 输出体检报告，`aps_check_material_kitting` 输出齐套结果，`aps_solve_production_schedule` 生成计划，`aps_compare_two_scenarios` 比较基线和备选方案。其移动订单数统计订单首末时点变化，单独某道中间工序的移动可能不计入。

```bash
uv run aps-mcp --help
uv run aps-mcp --transport stdio
```

第二条命令启动等待客户端输入的服务，终端中可用 Ctrl+C 停止。本地跨进程演示由示例 04 自行启动服务。若部署 HTTP 服务，还需配置网络与访问控制。Agent / MCP 求解工具提供急单、检修、加班和目标选择参数；冻结任务由 Python 求解入口传入。[服务实现](../../src/aps_agent_foundry/mcp_server/erp_mes_mcp.py) · [客户端示例](../../examples/04_mcp_client_demo.py)

## 联调记录示例：同一张单，四次核对

以样例的 `MO20261202` 为参照，以下顺序也适用于测试账套。实际企业数据需要统一单位、快照零点和工单行键，才能放入同一张表。

| 核对位置 | 样例里应看到什么 | 现场出现偏差时先查什么 |
| --- | --- | --- |
| 订单 | `P-202`，300 件，交期第 11 小时 | 下达数还是剩余数、订单头还是单据行、交期取自哪一次变更 |
| BOM 与库存 | 单耗 1 枚芯片，现货 100 枚，在途 500 枚 | BOM 版本、库存单位、可用仓、质检冻结、采购到货的可信度 |
| 物料齐套报告 | 差 200 枚，预计第 4 小时放行 | 在途是否重复计入、其他订单是否先占料、分配顺序是否一致 |
| 工艺与计划 | CNC → 装配，各占 3 小时 | 机台编码、产能的件/小时单位、工序是否可拆分或并行 |

如果工单进入快照却未出现在排产明细中，先查看体检报告的 `blocked_order_ids` 和 `issues`。如果已经排出但比预计更晚，再查齐套下界和机台占用。这样能区分数据映射、资料缺失和资源竞争三种原因。[样例数据](../../data/sample_factory/) · [逐工序实验](../02-tutorials/rescheduling-lab.md)
