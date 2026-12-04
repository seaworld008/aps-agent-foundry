# 如何扩展和维护这个仓库

[文档中心](README.md) / 维护工作流

先从[源码地图](REPO_MAP.md)定位负责模块和测试，再查[决策记录](adr/README.md)了解约束来源。以下流程按变更类型使用。

## 接入新的 ERP 或 MES

1. 核对工单行、物料、设备、计量单位和排程零点，收集脱敏的成功与异常响应。
2. 小时级 ERP 映射实现 `ERPConnector.load_snapshot()`，在适配器内映射外部字段。注入 HTTP 会话或客户端，使认证失败、分页和空结果可离线测试。
3. 把快照交给现有体检及求解入口。若新来源需要额外字段，先明确对既有样例和调用方的影响，再更新模型。
4. 在集成文档说明支持的字段、权限、样本边界和验证方法，补全仓库地图。[连接器协议](../src/aps_agent_foundry/connectors/base.py) · [现有测试](../tests/test_kingdee_connector.py)

## 增加约束或护栏

1. 用一条规则卡写清适用对象、时间单位、例外和确认人。[现场规则卡](00-discovery/field-checklists.md#rules)
2. 先写确定性回归场景和测试。求解约束至少覆盖一个正例和一个边界冲突例，护栏要同时检查正常输入和应拦截的输入。
3. 求解参数进入 `SchedulingConstraints`；数学约束进入求解器，同时在独立校验器中实现可复核的检查。护栏规则放在对应工具或输入输出边界。
4. 对需要模型或 MCP 客户端传入的新字段，检查函数工具和 MCP 入口是否暴露了参数。[评测方法](../evals/README.md) · [源码地图](REPO_MAP.md)

## 升级 SDK 或修改工具

在分支上更新依赖声明和锁文件，复查工具参数、`needs_approval`、`RunState`、护栏和 `MCPServerStdio` 的调用。先运行离线注册与审批标记测试，再在选定环境验证真实客户端交互。同步调整 SDK 教程、选型指南和变更记录。

## 修改文档与决策

教程提供可执行的命令与观察点，集成说明对应具体字段和测试，架构决策记录背景、备选方案与取舍。修改架构边界时新增编号连续的 ADR，链接被替代的决策。新增或更名文件时更新[仓库地图](REPO_MAP.md)，并检查原入口能否找到新位置。

提交前运行[贡献指南](../CONTRIBUTING.md)列出的四项检查。

## 线缆工作台的变更验收

工单、盘长、班次和冻结字段同时影响七表导入、网页、MCP 和独立校验。先按[现场规则卡](00-discovery/field-checklists.md)确定单位和时间基准，补上[评测场景](../evals/README.md)与反例，再重跑 Excel / CSV 导入和试排。工艺或样例调整后，用 `uv run --with matplotlib python scripts/export_cable_figures.py` 重新生成首页甘特图与 CSV，核对[实验讲义](02-tutorials/rescheduling-lab.md)的数字。
