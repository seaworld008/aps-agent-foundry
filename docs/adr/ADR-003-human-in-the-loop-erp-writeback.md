# ADR-003: ERP 查询物理只读隔离与回写操作强制人工审批（HITL `needs_approval=True`）

- **状态**: Accepted（已采纳）
- **日期**: 2026-12-04
- **决策者**: SeaWorld / APS Agent Foundry Architecture

## 背景（Context）
智能排产最终可能需要把确认后的计划开工/完工时间回写到金蝶 ERP 生产订单或下发 MES 派工单。若大模型误理解一句话或出现幻觉直接修改线上 ERP 单据，会直接引发车间停工待料、采购错单等严重生产事故。

## 最终决策（Decision）
实施 **“物理只读隔离 + 运行时强审批中断”** 双重安全策略：
1. 日常采集账号（如金蝶 `aps_reader`）仅授予只读查询权限；绝对禁止通过直连底层数据库执行 SQL `INSERT/UPDATE/DELETE` 修改金蝶单据。
2. 所有写回动作必须封装在独立工具中，并显式启用 OpenAI Agents SDK 原生人工审批锁：`@function_tool(needs_approval=True)`。
3. 当 Agent 触发写回工具时，SDK 自动通过 `result.interruptions` 挂起运行并导出 `RunState`，必须由人类 PMC 计划员确认批准（`state.approve(...)`）后才允许恢复执行。

## 后果（Consequences）
- **正面影响**：在工程机制上彻底消除 AI 未经授权篡改线上生产数据的风险，满足制造业审计与风控合规要求。
- **约束代价**：调用写回功能的前端/服务端必须实现 `RunState` 挂起与审批恢复交互流程（参考 `examples/03_hitl_approval_flow.py`）。
