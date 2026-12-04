# ADR-002 · 用工厂快照隔离 ERP 字段

[决策索引](README.md) / ADR-002

**已采纳** · 2026-12-04 · SeaWorld / APS Agent Foundry Architecture

## 背景与取舍

金蝶单据字段、仓库编码和 MES 工艺数据使用不同口径。直接在求解器解析厂商字段，会把金蝶版本和定制表单的变化传递到算法层。

## 决策

采集器实现 `ERPConnector`，把外部记录映射为 `FactorySnapshot`。进程内直接调用业务函数；需要跨客户端共享时，以 MCP 服务暴露带 `ToolAnnotations` 的只读工具。

## 影响与实现边界

更换数据源时，业务代码仍能消费同一模型。每个采集器需要验证主键、计量单位、字段语义和快照时间。本地演示从 JSON 构造内存对象；持久化与同步策略由部署方实现。

[连接器协议](../../src/aps_agent_foundry/connectors/base.py) · [模型](../../src/aps_agent_foundry/schemas.py) · [MCP 服务](../../src/aps_agent_foundry/mcp_server/erp_mes_mcp.py)
