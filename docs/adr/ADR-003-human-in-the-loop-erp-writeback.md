# ADR-003 · 只读采集与人工批准写回

[决策索引](README.md) / ADR-003

**已采纳** · 2026-12-04 · SeaWorld / APS Agent Foundry Architecture

## 背景与取舍

生成草案和修改车间实际执行的单据具有不同后果。若把两者合并成一次模型请求，计划员无法在状态改变前核实订单、版本和起止时间。

## 决策

采集账号只授予查询权限，避免直接修改 ERP 数据表。任何 ERP/MES 写回工具必须使用 `needs_approval=True`。SDK 返回中断请求，调用方展示参数，由计划员批准或拒绝，再恢复 `RunState`。

## 影响与实现边界

审批界面需保存并恢复运行状态。当前命令行示例演示这次交互，批准后生成模拟回执。真实发布还需要确认批准人的权限、版本有效性及 ERP 业务回执。

[受控工具](../../src/aps_agent_foundry/agents/tools.py) · [审批交互](../../examples/03_hitl_approval_flow.py) · [工具契约测试](../../tests/test_agent_wiring_and_hitl.py)
