# 金蝶 ERP 与制造系统（MES/WMS）数据采集及排产引擎对接指南

> **文档定位**：这是一份面向**系统集成与后端开发环节**的工程落地手册。解决两个最硬核的工程问题：
> 1. **“数据怎么稳稳地拿出来？”** —— 金蝶各版本 ERP + MES + 车间 Excel 的采集架构、核心表单字典与 MCP 标准化封装。
> 2. **“排产表怎么算得又快又准？”** —— 开源工业级运筹优化引擎 **Google OR-Tools (CP-SAT)** 的建模实现与独立数学验证。

---

## 目录

1. [第一步：先摸清工厂用的是哪一款“金蝶 ERP”？](#第1章第一步先摸清工厂用的是哪一款金蝶-erp)
2. [金蝶云·星空（K/3 Cloud）排产核心表单字典与 Python 采集代码](#第2章金蝶云星空k3-cloud排产核心表单字典与-python-采集代码)
3. [如何同时接入 MES、WMS 与车间 Excel？（标准中间库 + MCP 万能插头）](#第3章如何同时接入-meswms-与车间-excel标准中间库--mcp-万能插头)
4. [排产算法左脑实战：Google OR-Tools 建模与独立零冲突验证器](#第4章排产算法左脑实战google-or-tools-建模与独立零冲突验证器)

---

## 第1章：第一步：先摸清工厂用的是哪一款“金蝶 ERP”？

启动项目第一天，先确认客户使用的是金蝶哪一条产品线，对照下表选定技术路线：

| 金蝶产品名称 | 常见客户群体 | 官方推荐采集方式 | 对接难度与关键注意事项 |
| :--- | :--- | :--- | :--- |
| **金蝶云·星空<br/>（K/3 Cloud）** | **中型及成长型制造企业主力军（占比最高！）** | **官方 WebAPI**（`ExecuteBillQuery` 通用单据查询接口 / 官方 Python SDK） | ⭐⭐（最成熟）后台自带【WebAPI 在线测试工具】，可直接勾选字段生成 JSON 请求报文！ |
| **金蝶云·苍穹 / 星瀚<br/>（Cosmic）** | 大型集团型制造企业 | **RESTful OpenAPI**（基于 OAuth 2.0 Token 鉴权，开放平台 `open.kingdee.com`） | ⭐⭐（现代化标准 REST 接口，文档规范，支持事件订阅 Webhook） |
| **金蝶云·星辰** | 小微加工厂、工贸一体企业 | **金蝶星辰开放平台 API**（`open.jdy.com`） | ⭐⭐（星辰版侧重进销存与简单组装，往往缺少详细工序路线，需配合车间 Excel 补齐工艺工时） |
| **老版 K/3 WISE 或<br/>金蝶 KIS 旗舰版/专业版** | 信息化上线较早的传统工厂（本地机房 SQL Server 部署） | 优先查是否有 WebAPI 插件；若无 API，采用 **SQL Server 只读数据库视图（Read-Only View）** 采集 | ⭐⭐⭐ **铁律警告**：绝不允许用 SQL 直接往金蝶表里写数据！无写入 API 时排完产导出标准导入模板供计划员导入。 |

---

## 第2章：金蝶云·星空（K/3 Cloud）排产核心表单字典与 Python 采集代码

### 2.1 金蝶管理员后台 3 分钟配置（向客户 IT 索取这 5 个参数）

请客户企业的金蝶系统管理员登录金蝶云星空客户端：
1. 新增一个专用角色与集成用户（如 `aps_reader`），**仅勾选生产管理、供应链模块的“查看/查询”权限**。
2. 依次点击：`系统管理` ➔ `系统管理` ➔ `第三方系统登录授权` ➔ 新增应用。
3. 拿到以下 5 个连接要素填入本仓库的 `.env`（参考 [`.env.example`](../../.env.example)）：
   * `KINGDEE_SERVER_URL`、`KINGDEE_ACCT_ID`、`KINGDEE_USERNAME`、`KINGDEE_APP_ID`、`KINGDEE_APP_SEC`

> 💡 **查字段神技**：让管理员登录金蝶进入 **【基础管理 -> WebAPI（在线测试）】**，左侧搜“生产订单”，点开【单据查询】面板，所有定制字段（通常以 `F_xxx` 开头）的真实英文标识一目了然！

### 2.2 智能排产必采的 5 张核心金蝶表单字典

| 业务单据 | 金蝶标准 `FormId` | 推荐采集的核心字段（`FieldKeys`） | 推荐过滤条件（`FilterString`） |
| :--- | :--- | :--- | :--- |
| **1. 生产订单** | `PRD_MO` | `FBillNo`, `FTreeEntity_FSeq`, `FMaterialId.FNumber`, `FMaterialId.FName`, `FQty`, `FStockInQuaAuxQty`, `FPlanStartDate`, `FPlanFinishDate`, `FStatus` | `FDocumentStatus = 'C' AND FStatus IN ('3','4')` <br/>*（已审核且处于“下达”或“开工”的活跃订单）* |
| **2. 物料清单 (BOM)** | `ENG_BOM` | `FNumber`, `FMaterialId.FNumber`, `FTreeEntity_FChildItemId.FNumber`, `FNumerator`, `FDominator`, `FScrapRate` | `FDocumentStatus = 'C' AND FForbidStatus = 'A'` <br/>*（已审核且未禁用）* |
| **3. 工艺路线** | `ENG_Route` | `FMaterialId.FNumber`, `FOperNumber`, `FProcessId.FName`, `FWorkCenterId.FNumber`, `FStdMachTime`, `FPrepareTime` | `FDocumentStatus = 'C'` <br/>*（未启用时改从 MES 或补充 Excel 读取）* |
| **4. 即时库存** | `STK_Inventory` | `FMaterialId.FNumber`, `FStockId.FNumber`, `FBaseQty`, `FAvailableQty` | `FBaseQty > 0` <br/>*（注意剔除不良品仓、呆滞仓编码）* |
| **5. 采购订单 (在途)** | `PUR_PurchaseOrder` | `FBillNo`, `FMaterialId.FNumber`, `FRemainStockInQty`, `FDeliveryDate` | `FDocumentStatus = 'C' AND FCloseStatus = 'A' AND FRemainStockInQty > 0` |

### 2.3 带自动分页与 Session 注入的金蝶 Python 采集器

本仓库已经将该采集器封装为标准模块 👉 [`src/aps_agent_foundry/connectors/kingdee_k3cloud.py`](../../src/aps_agent_foundry/connectors/kingdee_k3cloud.py)，并配有完整 Mock 单元测试 👉 [`tests/test_kingdee_connector.py`](../../tests/test_kingdee_connector.py)。核心设计要点：
1. **自动循环翻页**：金蝶 `ExecuteBillQuery` 单次最多返回约 2000 行，封装内用 `StartRow` + `Limit` 自动循环拉全量。
2. **依赖注入方便测试**：允许传入自定义 `requests.Session`，在 CI 或开发机不连真实金蝶内网时也能 100% 测通翻页与错误解析逻辑。
3. **统一输出标准模型**：所有外部连接器都实现 [`connectors/base.py`](../../src/aps_agent_foundry/connectors/base.py) 的 `ERPConnector` 协议，把金蝶字段清洗转换为与厂商无关的 [`FactorySnapshot`](../../src/aps_agent_foundry/schemas.py)。

---

## 第3章：如何同时接入 MES、WMS 与车间 Excel？（标准中间库 + MCP 万能插头）

### 3.1 标准中间排产模型（Canonical Schema）解耦设计

千万不要把金蝶的 `FTreeEntity_FChildItemId` 写死进排产算法！本仓库在 [`schemas.py`](../../src/aps_agent_foundry/schemas.py) 定义了完全与上游 ERP 无关的标准语义对象：
* `ProductionOrder`（待排生产工单）
* `BomItem`（产品子件用量）
* `InventoryItem`（当前库存与采购预计到货时间）
* `RoutingStep`（标准工序、可用机台与耗时）

这样未来客户从“金蝶”扩展到“金蝶 + 海康 WMS + 某国产 MES + 车间主任 Excel”，只需要写一个适配器往这套标准结构里汇合即可，下游齐套核算、求解器和全部 Agent 代码 **0 修改直接复用**（见 [ADR-002](../adr/ADR-002-canonical-staging-schema-and-mcp.md)）。

### 3.2 用 MCP SDK v2 (`MCPServer`) 把排产能力封装成 AI 时代的“USB Type-C 万能插头”

本仓库内置了一个开箱即用的标准 **MCP Server**（采用官方 `mcp >= 2.0` 的 `MCPServer`，即原 v1 `FastMCP` 的官方演进接口）👉 [`src/aps_agent_foundry/mcp_server/erp_mes_mcp.py`](../../src/aps_agent_foundry/mcp_server/erp_mes_mcp.py)，暴露了 4 个标准只读工具（全部标注了 `ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True)`）：

1. `aps_get_data_health_report` —— 排产前脏数据体检
2. `aps_check_material_kitting` —— 物料齐套与在途到货核算
3. `aps_solve_production_schedule` —— 调用 Google OR-Tools 生成零冲突排产方案并附带独立数学校验结果
4. `aps_compare_two_scenarios` —— 一键对比“常规排产” vs “急单加权/机台检修”两套方案指标

#### 本地调试与启动方式：
```bash
# 1. 作为 stdio 服务被 OpenAI Agents SDK / Cursor / Claude Desktop 直接拉起（见 examples/04_mcp_client_demo.py）
uv run python -m aps_agent_foundry.mcp_server.erp_mes_mcp

# 2. 作为内网微服务通过 Streamable HTTP 对外提供接口
uv run python -m aps_agent_foundry.mcp_server.erp_mes_mcp --transport streamable-http
```

想深入搞清楚“什么时候直接写 `@function_tool`，什么时候才需要搭 MCP Server？”，请务必阅读下一篇专题指南 👉 [04-Agent 生态工具与协议选型指南](../04-ecosystem/mcp-tools-skills-decision-guide.md)。

---

## 第4章：排产算法左脑实战：Google OR-Tools 建模与独立零冲突验证器

### 4.1 核心约束设计（[`solver/ortools_aps.py`](../../src/aps_agent_foundry/solver/ortools_aps.py)）

本仓库直接提供生产级可复用、且带全套测试验证的 Google OR-Tools `CP-SAT` 排产函数 `solve_schedule(...)`，内置 **4 道硬约束 + 加权优化目标**：
1. **物料齐套硬约束**：首道工序 `start >= earliest_start_hour`（原料不到绝不瞎排）。
2. **工序先后硬约束**：同一订单后道工序必须等前道完工（`step[i].start >= step[i-1].end`）。
3. **机台检修固定占位块**：使用 `model.new_fixed_size_interval_var(...)` 在指定设备的停机区间锁死一块不可抢占时间。
4. **设备零重叠硬约束**：对每台设备调用 `model.add_no_overlap(intervals)`，100% 杜绝同机撞车。
5. **加权交期最小化目标**：急单延误惩罚权重 `100` vs 普通单 `10`，再辅以全局完工时间（Makespan）最小化。

### 4.2 绝不能省的最后一道锁：独立数学验证器（[`solver/validator.py`](../../src/aps_agent_foundry/solver/validator.py)）

好的工程实践永远不盲信“我写的求解器肯定没错”。我们在求解器之外单独写了一个纯确定性验证函数 `validate_schedule_plan(...)`，在每次求解完成后、以及每次测试运行中独立验算 5 件事：
* 同机台任意两道工序是否时间区间重叠？
* 是否有任务侵占了检修停机时间窗？
* 是否有后道工序抢在前道工序结束前开工？
* 是否有订单早于物料齐套时间开工？
* 是否有应排订单在结果中“神秘失踪”？

你可以直接运行单元测试亲眼验证这套双保险机制 👉 `uv run pytest tests/test_ortools_solver.py -v`！

---

> **下一步建议**：继续阅读 👉 [04-Agent 生态工具、MCP、Skills 与 RAG 选型决策指南](../04-ecosystem/mcp-tools-skills-decision-guide.md) 或 [06-官方必读文档清单与 30 天成长路线图](../05-learning-path/official-resources-and-30day-plan.md)。
