# ADR-001 · 语言模型编排，CP-SAT 求解

[决策索引](README.md) / ADR-001

**已采纳** · 2026-12-04 · SeaWorld / APS Agent Foundry Architecture

## 背景与取舍

一句“优先排急单”同时涉及语义理解和设备占用。只用语言模型生成时间表，很难验证工序依赖；只用固定参数表单，又增加了计划员表达异常与比较方案的成本。

## 决策

由 Agent 将业务意图转为结构化工具调用，由 OR-Tools CP-SAT 计算起止时刻，再由独立验证器检查硬约束。计划员可以从自然语言摘要追到工序明细。

## 影响与实现边界

验证的范围取决于已建模的规则。新增约束需要同时维护数据模型、求解器、独立校验和回归场景。限时内可能只返回可行解，或尚未得出结论。

[求解器](../../src/aps_agent_foundry/solver/ortools_aps.py) · [验证器](../../src/aps_agent_foundry/solver/validator.py) · [求解测试](../../tests/test_ortools_solver.py)
