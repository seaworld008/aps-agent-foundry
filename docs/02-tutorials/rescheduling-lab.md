# 实验：检修时优先保哪张线缆订单

[文档中心](../README.md) / 重排实验

08:00，计划员拿到四张未交订单。护套线预计 09:30–11:00 停机，销售要优先保住 11:30 到期的 `CBL-02`。先用固定快照改变一个条件，再比较两者叠加后的结果。以下工单和设备定额均为模拟数据。

## 可重复的四组试算

在仓库根目录执行 `uv sync --dev`。将以下代码保存为临时 Python 文件，用 `uv run python 文件名.py` 运行。数据库、模型凭据与浏览器都不是运行依赖。

```python
from aps_agent_foundry.schemas import CableScenario
from aps_agent_foundry.connectors.cable_files import load_cable_sample
from aps_agent_foundry.services.cable_run import plan_summary, training_scenario
from aps_agent_foundry.solver.ortools_aps import solve_cable_schedule

snapshot = load_cable_sample()
combined = training_scenario()
cases = {
    "基线": CableScenario(),
    "仅提权": CableScenario(urgent_order_ids=combined.urgent_order_ids),
    "仅检修": CableScenario(downtime=combined.downtime),
    "检修并提权": combined,
}
for label, scenario in cases.items():
    plan = solve_cable_schedule(snapshot, scenario)
    result = plan_summary(plan)
    print(label, plan.solver_status, plan.validation.passed,
          result["late_orders"], result["total_delay_min"])
    print([(row.order_id, row.finish_min, row.delay_min) for row in plan.orders])
    print([(row.order_id, row.material_code, row.shortage_qty) for row in plan.blocked])
```

| 情景 | CBL-02 延期 | CBL-01 延期 | CBL-03 延期 | 合计延期 |
| --- | ---: | ---: | ---: | ---: |
| 基线 | 0 分钟 | 53 分钟 | 0 分钟 | 53 分钟 |
| 仅提权 | 0 分钟 | 53 分钟 | 0 分钟 | 53 分钟 |
| 仅检修 | 205 分钟 | 113 分钟 | 115 分钟 | 433 分钟 |
| 检修并提权 | 145 分钟 | 175 分钟 | 115 分钟 | 435 分钟 |

四版均有三张工单进入排程。`CBL-04` 缺 900 单位的 `CORE-C`，单列在阻塞表，未参与延期合计。汇报延期时应同时给出阻塞单数，否则容易把漏排误认为改善。

## 顺着一盘成品追溯

`CBL-02` 订购 200 米，要求一盘交付。每米需要 6 米线芯。现货 600 米，加上 08:45 确认到货的 600 米才足够。成缆完成后才能上护套线，护套机的准备和连续挤出合计需要 62 分钟。这个样例设定各机台 12:00–12:30 停班。

```mermaid
flowchart TD
    order["CBL-02：一盘 200 米，11:30 到期"] --> supply["08:45 线芯到齐"]
    supply --> twist["成缆：准备与连续加工"]
    twist --> sheath["护套挤出：需要连续 62 分钟"]
    stop["09:30–11:00 护套线检修"] --> sheath
    shift["12:00–12:30 停班"] --> sheath
    sheath --> qc["成品检验与收盘"]
    qc --> due["比较完工与承诺时刻"]
```

对比“仅检修”和“检修并提权”，02 单少延期 60 分钟，01 单多延期 62 分钟。计划员可以据此与销售协商，或另建一个经确认的班次方案。这个差值只描述当前输入下两版可行计划的取舍。[工序 CSV](../assets/schedule-comparison.csv) · [机台甘特图](../assets/schedule-comparison.svg)

## 在网页上验证几个边界

1. 将整天的 `SHEATH-1` 设为不可用。查看状态与诊断，核对之前通过复核的草案仍可查看。
2. 从模板中移除 `CORE-B` 的确认到料，重新导入。02 单应进入缺料清单。再延长机台班次，缺料原因依然存在。
3. 将一张订单改成 450 米、每盘 200 米。整盘交付规则下应列出阻塞原因。现实中若客户接受尾盘，需先记录放行规则并扩展模型与测试。
4. 保持 `CBL-01` 第一盘首工序冻结。比较两版时核对机台、起止时刻与班次，之后再看订单层摘要。[工作台操作](planner-workbench.md) · [回归场景](../../evals/README.md)
