# 架构决策记录

[文档中心](../README.md) / 架构决策

这些记录保留了项目选型时的背景、取舍与实现位置。接手修改前，先找出受影响的决策，再阅读对应测试。

| 编号 | 决策 | 修改时重点检查 |
| --- | --- | --- |
| ADR-001 | [语言模型编排，CP-SAT 求解](ADR-001-dual-engine-llm-plus-ortools.md) | 模型是否绕过求解器 |
| ADR-002 | [用工厂快照隔离 ERP 字段](ADR-002-canonical-staging-schema-and-mcp.md) | 上游字段是否进入算法层 |
| ADR-003 | [只读采集与人工批准写回](ADR-003-human-in-the-loop-erp-writeback.md) | 写工具是否触发审批 |
| ADR-004 | [冻结任务、求解状态与版本化发布](ADR-004-plan-lifecycle-freeze-and-idempotent-publish.md) | 重排或重试是否改变已确认任务 |
| ADR-005 | [交付盘与本地试排](ADR-005-cable-reels-and-local-trials.md) | 班次、连续盘长、准备时间和审批证据 |

[系统蓝图](../01-architecture/kingdee-aps-blueprint.md) · [新增或替代决策的维护流程](../EVOLUTION.md)
