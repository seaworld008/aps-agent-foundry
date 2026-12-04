# 排产回归场景

[文档中心](../docs/README.md) / 离线评测

场景固定在同一套脱敏工厂数据上。每条记录给出输入与预期，pytest 按 `id` 单独报告结果。先跑一条，再对照它真正检查的断言。

```bash
uv run pytest -v tests/test_eval_scenarios.py -k eval_09
uv run pytest -v tests/test_eval_scenarios.py
```

| 场景 | 主要变化 | 核对结果 |
| --- | --- | --- |
| 01 基线 | 默认约束 | 最优解、至少 4 单、独立复核通过 |
| 02 体检 | 加载样例订单 | 隔离 `MO20261205`，4 张可排 |
| 03 缺料 | 芯片第 4 小时到货 | `MO20261202` 开工时点 ≥ 4 |
| 04 急单 | 提高 `MO20261202` 优先级 | 该单延期 0 小时 |
| 05 检修 | CNC 在 `[4, 8)` 停机 | 得到最优解并通过独立复核 |
| 06 复合情景 | 外贸单提权、装配线 `[6, 8)` 停机、允许加班 | 得到最优解并通过独立复核 |
| 07 不可行 | CNC 在 `[0, 65)` 停机 | `INFEASIBLE`，复核结果为假 |
| 08 输入护栏 | 输入包含破坏性 SQL 指令 | 护栏触发 |
| 09 冻结 | 急单提权，工单 04 的首道工序固定 | 仍由 `M_CNC_1` 在 `[0, 2)` 加工 |
| 10 目标切换 | `makespan_first` | 最优解、至少 4 单、独立复核通过 |

## 编写可被执行的预期

`kind` 选择 `solver`、`data_health` 或 `input_guardrail`。求解场景用 `constraints` 构造 `SchedulingConstraints`，用 `expected` 检查状态、复核标记，还可指定订单最早开工、最大延期或某道冻结工序的机台与时段。添加新的 `expected` 字段时，要在测试中读取并断言该字段。

例如场景 03 检查的是开工下界。第 4 小时齐料后，机床可能还被其他工序占用，因此精确断言“恰好第 4 小时开工”会排除其他有效计划。[场景 JSON](scheduling_scenarios.json) · [测试执行器](../tests/test_eval_scenarios.py) · [在线评测与历史回放](../docs/04-ecosystem/evals-guardrails-observability.md)
