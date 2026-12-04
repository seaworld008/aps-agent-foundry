# APS Agent Foundry

**用一间样例工厂，学习如何开发和验证工业排产智能体。**

早会刚排好计划，CNC 机床临时要停四小时。一张急单还要等芯片到货，另一张已开工的订单不能动。哪些订单会延期？这个仓库让你在本机重放这次重排，从每张订单追到每道工序，再让智能体用自然语言解释结果。

[文档中心](docs/README.md) · [源码地图](docs/REPO_MAP.md) · [评测场景](evals/README.md) · [贡献指南](CONTRIBUTING.md)

![同一快照的两版机台甘特图。基线 18 小时完工，重排 26 小时完工。CNC 在第 4 至 8 小时停机。](docs/assets/schedule-comparison.svg)

[查看 SVG 矢量原图](docs/assets/schedule-comparison.svg) · [查看 CSV 工序与检修明细](docs/assets/schedule-comparison.csv)

## 跑出第一份排产表

准备 Python 3.11+ 和 [uv](https://docs.astral.sh/uv/)。在新目录克隆仓库后执行以下命令。如果已经打开本仓库，从 `uv sync --dev` 开始即可。

```bash
git clone https://github.com/seaworld008/aps-agent-foundry.git
cd aps-agent-foundry
uv sync --dev
uv run python examples/01_offline_solver_demo.py
```

安装依赖后，这个示例可以离线运行，无需模型密钥或金蝶账号。样例有 5 张订单，`MO20261205` 缺工艺路线，被体检程序隔离。其余 4 张进入求解器。上图取自一次通过独立复核的运行，同一目标可能有多组最优排程。

| 观察什么 | 基线方案 A | 重排方案 B |
| --- | ---: | ---: |
| 全部工序完成 | 第 18 小时 | 第 26 小时 |
| 延期订单 | 0 张 | 3 张 |
| 急单 `MO20261202` 的完工时间（交期 11 h） | 第 11 小时 | 第 14 小时 |

**为什么急单提权后仍然迟交？** 它最早在第 4 小时齐料，此时 CNC 刚好开始检修。机床第 8 小时恢复，订单还要经过 CNC 和装配各 3 小时。优先级可以改变排队顺序，物料和设备约束仍然生效。[运行脚本](examples/01_offline_solver_demo.py) · [订单与工艺数据](data/sample_factory/)

## 按目的开始

| 我想做什么 | 从这里开始 | 可以带走什么 |
| --- | --- | --- |
| 学写第一个排产 Agent | [SDK 教程](docs/02-tutorials/openai-agents-sdk-zero-to-one.md) | 从 Python 工具走到两轮排产对话 |
| 研究求解和校验 | [系统蓝图](docs/01-architecture/kingdee-aps-blueprint.md) → [求解与集成](docs/03-integrations/kingdee-erp-mes-and-ortools.md) | 把一个业务条件追到字段、约束和测试 |
| 准备企业首访 | [现场访谈手册](docs/00-discovery/enterprise-interview-and-scoping-handbook.md) | 确定排程粒度、路线、证据和试点边界 |
| 系统学习或接手维护 | [30 天学习计划](docs/05-learning-path/official-resources-and-30day-plan.md) · [维护手册](docs/EVOLUTION.md) | 分阶段练习、交付物和代码入口 |

## 代码如何分工

OpenAI Agents SDK 负责理解请求、调用工具和解释结果。订单、库存和工艺通过 `FactorySnapshot` 进入齐套核算。Google OR-Tools CP-SAT 计算工序起止时间，独立验证器检查物料、工序顺序、设备和冻结约束。[核心模块地图](docs/REPO_MAP.md)

模型示例与 MCP 服务默认读取脱敏 JSON。仓库另有金蝶 K/3 Cloud 只读分页采集器。写回示例在人工审批后生成进程内的模拟回执，真实账套的字段映射、授权与发布对账需要现场联调。[集成指南](docs/03-integrations/kingdee-erp-mes-and-ortools.md) · [审批示例](examples/03_hitl_approval_flow.py)

## 运行智能体示例

在仓库根目录复制 `.env.example` 为 `.env`（PowerShell 用 `Copy-Item .env.example .env`，macOS / Linux 用 `cp .env.example .env`）。填写 `OPENAI_API_KEY` 和账号可用的 `APS_MODEL`，或配置兼容端点的 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`。[配置说明](docs/02-tutorials/openai-agents-sdk-zero-to-one.md)

| 入口 | 运行命令 | 观察点 |
| --- | --- | --- |
| [两轮对话](examples/02_mini_aps_agent.py) | `uv run python examples/02_mini_aps_agent.py` | 同一会话先排基线，再提出检修和急单 |
| [人工审批](examples/03_hitl_approval_flow.py) | `uv run python examples/03_hitl_approval_flow.py` | 请求写回时查看工具参数，选择批准或拒绝 |
| [MCP 客户端](examples/04_mcp_client_demo.py) | `uv run python examples/04_mcp_client_demo.py` | 客户端启动本地 stdio 服务，调用情景比较工具 |

[MIT 许可证](LICENSE) · [变更记录](CHANGELOG.md) · [持续集成](https://github.com/seaworld008/aps-agent-foundry/actions/workflows/ci.yml)
