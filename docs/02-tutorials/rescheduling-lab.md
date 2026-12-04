# 重排实验：把急单、检修和冻结拆开看

[文档中心](../README.md) / 排产实验

首页展示了两版排程。方案 B 同时改变好几个条件，仅看两张图无法知道延期是怎么产生的。本实验使用同一份脱敏快照，分别只改急单、只改检修、只改冻结，最后复现组合情景。依赖安装好后，全程可以离线运行。

## 先读懂一张单

订单 `MO20261202` 要生产 300 件驱动模组，交期为排程零点后的第 11 小时。BOM 规定每件使用一枚芯片。仓库有现货 100 枚，在途 500 枚，预计第 4 小时到达。工艺指定 CNC 加工、装配测试各一道，产能均为每小时 100 件。[订单](../../data/sample_factory/orders.json) · [物料](../../data/sample_factory/bom_and_inventory.json) · [工艺](../../data/sample_factory/machines_and_routing.json)

```mermaid
flowchart LR
    mat["第 4 小时：芯片齐套"] --> gate["CNC 可以开始加工"]
    cnc["第 8 小时：检修结束"] --> gate
    gate --> cut["CNC 加工 3 小时"]
    cut --> assembly["装配 3 小时"]
    assembly --> late["第 14 小时完工"]
    classDef input fill:#e8f1f4,stroke:#547988,color:#183847
    classDef work fill:#d7efea,stroke:#368378,color:#153e39
    classDef result fill:#fbeddc,stroke:#ac7741,color:#573817
    class mat,cnc input
    class gate,cut,assembly work
    class late result
```

图中数字取自组合情景的一次求解。横轴是相对排产零点的小时数，设备占用区间采用左闭右开表示。检修 `[4, 8)` 的机床可以从第 8 小时起承接下一道工序。复核时同时看该单的 CNC 和装配记录。[CSV 工序明细](../assets/schedule-comparison.csv)

## 在同一快照上运行五种情景

在仓库根目录执行 `uv sync --dev`。将下面的代码保存为临时 Python 文件，然后用 `uv run python 文件名.py` 运行。所有情景共用快照和体检结果，每次改变显式优先级后都重新做齐套分配。

```python
from aps_agent_foundry.connectors.sample_factory import SampleFactoryConnector
from aps_agent_foundry.schemas import FrozenTaskLock, SchedulingConstraints
from aps_agent_foundry.services.data_health import run_data_health_check
from aps_agent_foundry.services.kitting import run_kitting_analysis
from aps_agent_foundry.solver.ortools_aps import solve_schedule

snapshot = SampleFactoryConnector().load_snapshot()
orders = run_data_health_check(snapshot).schedulable_order_ids
rush = {"urgent_order_ids": ["MO20261202"]}
maintenance = {"maintenance_machine": "M_CNC_1", "maint_start_hour": 4, "maint_end_hour": 8}
lock = FrozenTaskLock(order_id="MO20261204", step_seq=1, machine_id="M_CNC_1",
                      locked_start_hour=0, locked_end_hour=2)
cases = {
    "基线": {},
    "仅急单": rush,
    "仅检修": maintenance,
    "仅冻结": {"frozen_tasks": [lock]},
    "组合重排": {**rush, **maintenance, "frozen_tasks": [lock], "allow_overtime": True},
}
for label, parameters in cases.items():
    constraints = SchedulingConstraints(**parameters)
    kitting = run_kitting_analysis(snapshot, orders, constraints.urgent_order_ids)
    plan = solve_schedule(snapshot, kitting, constraints, orders)
    if not plan.validation.passed:
        print(label, plan.solver_status, plan.validation.violations)
        continue
    urgent = next(o for o in plan.order_summaries if o.order_id == "MO20261202")
    print(label, plan.solver_status, plan.validation.passed, plan.makespan_hours,
          plan.total_delayed_orders, plan.total_delay_hours, urgent.delay_hours)
```

## 一次运行的记录

五次均返回 `OPTIMAL` 并通过独立验证。每行与基线比较，组合行还启用了加班窗口。

| 情景 | 最后完工（h） | 延期单数 | 合计延期（h） | 02 单延期（h） |
| --- | ---: | ---: | ---: | ---: |
| 基线 | 18 | 0 | 0 | 0 |
| 仅提高 02 单优先级 | 18 | 0 | 0 | 0 |
| 仅 CNC 检修 | 24 | 3 | 11 | 3 |
| 仅冻结 04 单首工序 | 20 | 2 | 4 | 0 |
| 急单、检修、冻结及加班 | 26 | 3 | 14 | 3 |

基线中的 02 单已经按期，单独提权没有改善这些指标。仅检修就足以让它迟交 3 小时。冻结会约束其他工单对 CNC 的竞争，即使 02 单仍按期，车间总延期也会增加。合计延期是逐单延期小时之和，与最后一道工序何时结束分别统计。

## 如何继续研究

1. 只修改维护窗口的结束时刻，记录急单延期、全车间延期和总跨度。固定版号、目标配置和快照，保留每次实验参数。
2. 保持同一组硬约束，仅切换 `due_date_first`、`makespan_first`。在结果相同时对照实际目标函数，解释两个目标是否恰好选择了相同指标。
3. 将检修窗口改为 `[0, 65)` 并关闭加班，对照场景 07 检查 `solver_status`。无可行解时不要把默认的零跨度或零延期计入“改善”。

[目标函数和状态说明](../03-integrations/kingdee-erp-mes-and-ortools.md) · [独立校验与评测](../04-ecosystem/evals-guardrails-observability.md) · [场景断言](../../tests/test_eval_scenarios.py)
