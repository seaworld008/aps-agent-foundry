# Agent 开发生态全景与热门工具选型指南：MCP、Tools、Skills、RAG、沙箱与多智能体到底怎么选？

> **文档定位**：现在的 AI Agent 生态每周都在冒出新名词——**Function Calling、MCP、Agent Skills、Code Sandbox、RAG、A2A、Handoffs**……新手极易看晕，老手也容易“拿着锤子看什么都像钉子”（比如硬把 ERP 实时库存塞进向量数据库做 RAG，或者为一个简单查单函数去搭一套 MCP 服务）。  
> 本文档用制造工厂的真实业务场景做坐标，一次讲透 **6 大主流 Agent 扩展机制的适用边界与黄金选型法则**。

---

## 目录

1. [一张决策树看懂：遇到新需求到底用哪一种机制？](#第1章一张决策树看懂遇到新需求到底用哪一种机制)
2. [六大热门 Agent 生态能力全景对比表](#第2章六大热门-agent-生态能力全景对比表)
3. [深度拆解一：进程内 `@function_tool` vs 跨系统 `MCP` 协议](#第3章深度拆解一进程内-function_tool-vs-跨系统-mcp-协议)
4. [深度拆解二：为什么千万别把金蝶实时库存塞进 `RAG` 向量库？](#第4章深度拆解二为什么千万别把金蝶实时库存塞进-rag-向量库)
5. [深度拆解三：火热的 `Agent Skills (SKILL.md)` 是什么？它和 MCP 冲突吗？](#第5章深度拆解三火热的-agent-skills-skillmd-是什么它和-mcp-冲突吗)
6. [深度拆解四：什么时候上多智能体（Manager / Handoffs / A2A），什么时候保持单智能体？](#第6章深度拆解四什么时候上多智能体什么时候保持单智能体)

---

## 第1章：一张决策树看懂：遇到新需求到底用哪一种机制？

```mermaid
flowchart TD
    Start["🤔 我想让 Agent 获得一项新能力或新数据"] --> Q1{"1. 是非结构化文档知识吗？<br/>（如设备维修手册、ISO质量规范）"}
    Q1 -->|"是"| UseRAG["📚 使用 RAG（向量/混合检索）<br/>如 FileSearchTool / 企业知识库"]
    Q1 -->|"否（是实时业务数据/接口/算法）"| Q2{"2. 需要让多个不同 AI 客户端共用<br/>或跨团队/跨语言独立部署吗？"}
    Q2 -->|"否（同一 Python 后端独享）"| UseFunc["🔧 直接写 @function_tool 函数<br/>开发最快、延时最低、强类型校验"]
    Q2 -->|"是（需接入 Cursor/Claude/多Agent）"| UseMCP["🔌 封装标准 MCP Server<br/>（本地用 stdio，内网跨机用 Streamable HTTP）"]
    
    Start2["🤔 我想固化一套团队专属工作流 SOP<br/>让编程/运维智能体照着做"] --> UseSkill["📘 编写 Agent Skill (SKILL.md)<br/>按需渐进加载规程 + 验证脚本"]
    
    Start3["🤔 需求是临时写一段数据分析脚本<br/>画图表或算未知格式的 Excel"] --> UseSandbox["📦 启用 Code Interpreter / Sandbox<br/>隔离沙箱内动态写 Python 执行"]
```

---

## 第2章：六大热门 Agent 生态能力全景对比表

| 技术/生态名词 | 一句话本质 | 工厂排产里的**最佳适用场景** | 典型**反模式（千万别这样用！）** | 本仓库示例 |
| :--- | :--- | :--- | :--- | :--- |
| **1. `@function_tool`<br/>（原生函数工具）** | 同一进程内的 Python 函数按钮 | 调本服务的 OR-Tools 求解器、查本地中间快照库、带 `needs_approval=True` 的审批写回 | 把 50 个全公司不相关的工具全塞给同一个 Agent | [`agents/tools.py`](../../src/aps_agent_foundry/agents/tools.py) |
| **2. `MCP` 协议<br/>（Model Context Protocol）** | AI 工具界的 **USB Type-C 标准接口** | 金蝶微服务、车间 MES 团队独立维护的设备状态服务、让多个客户端（Web/Cursor/Claude）复用同一套车间工具 | 只有 1 个开发、2 个本地纯内存函数，硬拆成 5 个 MCP 微服务增加运维复杂度 | [`mcp_server/erp_mes_mcp.py`](../../src/aps_agent_foundry/mcp_server/erp_mes_mcp.py) & [`examples/04_mcp_client_demo.py`](../../examples/04_mcp_client_demo.py) |
| **3. `Agent Skills`<br/>（`SKILL.md` 技能包）** | 可按需加载的**“SOP 操作手册 + 脚本包”** | 教编程/运维 Agent 如何升级金蝶字段映射、如何按厂规审查排产变更 PR、跨仓库复用开发规范 | 用来代替确定性后端 API 接口（Skill 教的是“怎么做事”，不是跑在线请求的微服务） | 本仓库 [`AGENTS.md`](../../AGENTS.md) & [`docs/EVOLUTION.md`](../EVOLUTION.md) |
| **4. `RAG`<br/>（检索增强生成）** | 从海量文本里搜相关段落喂给模型 | 查询《注塑机换模安全操作规程》、历史《客户投诉处理案例库》、金蝶二开文档 | **❌ 把实时变动且需精确计算的“库存余量、BOM 用量、订单交期”塞进向量库检索！**（必产生算术幻觉和过期脏数据） | 适合配合 `FileSearchTool` 做工艺知识库辅助 |
| **5. `Sandbox / Code Interpreter`** | 安全隔离的临时代码运行沙盒 | 计划员临时甩来一份格式不规则的供应商交货异常表，让 Agent 临时写 Pandas 统计透视并画 PNG 图表 | 让沙箱每次从头即兴手写复杂的 OR-Tools 排产约束（不稳定且不可审计） | 可通过 OpenAI `CodeInterpreterTool` 扩展 |
| **6. `Multi-Agent & A2A`** | 多智能体分工协作与跨系统代理通信 | **Manager (`as_tool`)** 协调“体检 → 齐套 → 求解”；**A2A** 用于未来企业跨公司供应链系统对话 | 明明 1 个 Agent + 3 个工具就能搞定，非要拆出 8 个 Agent 互相发消息浪费 10 倍延迟和 Token | [`agents/orchestrator.py`](../../src/aps_agent_foundry/agents/orchestrator.py) |

---

## 第3章：深度拆解一：进程内 `@function_tool` vs 跨系统 `MCP` 协议

很多新人纠结：“有了 MCP 以后，我是不是要把所有 `@function_tool` 都删掉改成 MCP？”

**答案：绝对不是！它们是“同城快递”与“跨省标准集装箱”的关系，完全互补：**

1. **什么时候用 `@function_tool`？**
   * 逻辑和当前排产后端紧密耦合（如调用本机内存里的 `solve_schedule()`、或需要直接绑定 OpenAI Agents SDK 原生的 `needs_approval=True` 审批回调）。
   * 追求最低调用延时（零网络序列化开销）。
2. **什么时候用 `MCP`（`FastMCP`）？**
   * **跨团队边界**：金蝶接口由 ERP 组维护、MES 接口由设备物联网组维护、排产 Agent 由 AI 组维护。各自暴露符合 MCP 标准的端点，谁升级都不互相扯皮！
   * **一次开发，多处挂载**：你写好的 `erp_mes_mcp.py` 不仅能被本仓库的 OpenAI Agents SDK (`MCPServerStdio` / `MCPServerStreamableHttp`) 调用，也能**直接插进工程师电脑的 Codex / Claude Code / Cursor 里**，边写代码边直接问 AI：*“帮我查下测试库里 `MO20261202` 现在齐套了没？”*
3. **MCP 传输协议二选一**：
   * **`stdio`（标准输入输出）**：适合本地桌面调试、随主进程拉起关闭的子进程工具（见本仓库 [`examples/04_mcp_client_demo.py`](../../examples/04_mcp_client_demo.py)）。
   * **`Streamable HTTP`**：适合部署在工厂内网独立服务器上的生产级远程 MCP 服务（无状态 JSON 或流式推送，支持多实例水平扩展，对应 `MCPServerStreamableHttp`）。
4. **MCP 工具安全注解（`ToolAnnotations`）最佳实践**：
   * 为每个 MCP 工具显式标注 `readOnlyHint`、`destructiveHint`、`idempotentHint`（参见 [`erp_mes_mcp.py`](../../src/aps_agent_foundry/mcp_server/erp_mes_mcp.py)），让任何客户端一眼看清哪些工具可以放心自动查、哪些必须人类点头！

---

## 第4章：深度拆解二：为什么千万别把金蝶实时库存塞进 `RAG` 向量库？

这是制造业 AI 项目里最常见的**致命设计错误**：

* **错误做法**：把金蝶每天导出的 `PRD_MO` 订单表、`STK_Inventory` 库存表切片成文本块，灌进 Milvus / Chroma 向量数据库做 RAG，然后问模型“哪些订单缺芯片？”
* **必踩惨剧**：
  1. 向量检索是**语义模糊匹配**，找出来 Top-5 文本块可能会漏掉第 6 个仓库的库存，算出来的“总可用量”是错的！
  2. 库存每分钟都在领料出库、采购入库，切片重建向量索引根本追不上实时变化。
* **正确做法（Structured Query + RAG 黄金分工）**：
  * **数值、状态、求和、关联过滤（ERP/MES/WMS）** ➔ 100% 走 **确定性 API / SQL / MCP 工具** 精确查询核算（如本仓库的 `run_kitting_analysis()`）。
  * **非结构化文本、制度、故障经验文档** ➔ 走 **RAG**（例如：“注塑模具换型后首件不良率高有哪些排查步骤？”）。

---

## 第5章：深度拆解三：火热的 `Agent Skills (SKILL.md)` 是什么？它和 MCP 冲突吗？

**完全不冲突！一句话秒懂区别：**
* **MCP 给 Agent 的是“手和工具”**（给你一把连接金蝶 API 的扳手）。
* **Skill 给 Agent 的是“老师傅传下来的《岗位作业指导书》”**（告诉 Agent 拿到这把扳手后，应该先拧哪颗螺丝、哪一步必须跑哪个检查命令、出错怎么回滚）。

而且 Skill 的设计精髓是 **渐进式披露（Progressive Disclosure）**：启动时只读几行标题和触发条件，只有真正干某类活时才去读几百行的详细清单，从而保护大模型宝贵的上下文注意力！
本仓库根目录的 [`AGENTS.md`](../../AGENTS.md) + [`docs/EVOLUTION.md`](../EVOLUTION.md) 正是运用了同一套“Agent-First 上下文工程”理念。

---

## 第6章：深度拆解四：什么时候上多智能体，什么时候保持单智能体？

参考 OpenAI 官方指南《A Practical Guide to Building Agents》的演进阶梯，切忌一上来搞“七八个 Agent 大乱斗”：

1. **第一阶（Single Agent + Tools）**：工具少于 8 个、流程简单时，1 个 Agent + 几个 `@function_tool` 跑得最快、最省钱、最稳。
2. **第二阶（Deterministic Pipeline 代码串联）**：如果业务步骤是 100% 固定的（拉数据 ➔ 体检 ➔ 齐套 ➔ 求解），直接用普通 Python `async` 函数按顺序调用，**根本不需要大模型在中间决定下一步调用谁**——像本仓库 [`examples/01_offline_solver_demo.py`](../../examples/01_offline_solver_demo.py) 一样零 Token 极速跑完！
3. **第三阶（Manager Pattern，`Agent.as_tool`）**：当用户需要用自然语言灵活组合分析步骤、做多方案比选时，启用 **1 个总控科长 + 3 个专家子 Agent**（见 [`agents/orchestrator.py`](../../src/aps_agent_foundry/agents/orchestrator.py)）。
4. **第四阶（Handoffs / A2A）**：当扩展到跨部门（销售客服机器人 ➔ 转交生产排产 Agent）或跨企业供应链协同时再引入。
