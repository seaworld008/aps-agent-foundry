# ADR-002: 采用标准中间语义模型（Canonical Schema）与可选 MCP 适配器层解耦上游 ERP/MES

- **状态**: Accepted（已采纳）
- **日期**: 2026-12-04
- **决策者**: SeaWorld / APS Agent Foundry Architecture

## 背景（Context）
国内制造企业使用的系统高度异构：金蝶内部就有云·星空（`PRD_MO`）、云·苍穹 REST API、云·星辰及老版本 K/3 数据库视图，同时还常混用第三方 MES、WMS 和车间主任本地 Excel 工艺表。

## 备选方案对比（Options Considered）
1. **方案 A（Agent 工具直接耦合原始金蝶字段）**：在工具函数和求解器里直接解析 `FTreeEntity_FChildItemId.FNumber`，对话过程中直接高频实时查金蝶 WebAPI。
   * *缺点*：每次对话反复翻页拖垮生产 ERP；换一套 MES 或用友/SAP 时下游算法与 Agent 代码全部报废重改。
2. **方案 B（`ERPConnector` + 本地中间快照 `FactorySnapshot` + 标准 FastMCP 服务）**：所有异构系统通过 `ERPConnector` 适配器清洗映射为厂商无关的 Pydantic `FactorySnapshot`；当多团队/多 AI 客户端需共用数据时，通过标准 FastMCP Server 暴露带 `ToolAnnotations` 的只读工具。

## 最终决策（Decision）
采纳 **方案 B**。定义统一业务模型于 `src/aps_agent_foundry/schemas.py`，所有采集器实现 `connectors/base.py` 的 `ERPConnector` 协议；在 `mcp_server/erp_mes_mcp.py` 提供标准 MCP 服务实现进程内工具与跨系统服务的平滑演进。

## 后果（Consequences）
- **正面影响**：极大保护客户生产 ERP 数据库压力；新增任何 ERP/MES 适配器不影响下游齐套分析、OR-Tools 求解器与 Agent 编排；支持 OpenAI Agents SDK、Codex、Cursor 等 MCP 客户端无缝复用。
- **约束代价**：需维护一层清晰的字段映射测试（如 `tests/test_kingdee_connector.py`）。
