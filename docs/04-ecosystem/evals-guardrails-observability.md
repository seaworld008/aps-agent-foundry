# 怎样验证和追踪一次排产

[文档中心](../README.md) / 评测与运行

一条看起来合理的回复可能引用了错误的工单，也可能准确描述了一份迟交方案。先核实输入与计算，再沿调用轨迹核对模型说了什么。

## 每个判断需要什么证据

| 问题 | 检查对象 | 仓库入口 |
| --- | --- | --- |
| 源单能否参与排产 | 缺工艺、未知机台是否隔离；缺 BOM 是否警告 | [体检与齐套测试](../../tests/test_data_health_and_kitting.py) |
| 候选计划是否满足已建模的要求 | 求解状态、工序顺序、物料时点、停机及冻结约束 | [求解与独立校验测试](../../tests/test_ortools_solver.py) |
| 场景改动带来了什么 | 固定快照后比较延期、完工跨度和移动订单 | [10 个离线场景](../../evals/README.md) |
| 模型有没有理解指令 | 对照标注的单号、机台、时段及预期工具调用 | [规则翻译器和总控](../../src/aps_agent_foundry/agents/orchestrator.py) |
| 业务是否接受方案 | 记录计划员改动、批准版本、实际交付与失败回执 | [企业试点访谈](../00-discovery/enterprise-interview-and-scoping-handbook.md) |

前三项有离线检查。研究在线行为时，可另选 20–50 条经计划员标注的常规、歧义、异常指令，固定快照和模型配置，分别记录字段准确率、必需工具调用率、护栏误拦与漏拦。真实业务收益需要在约定周期内用实际执行数据核算。

## 复现实验

```bash
uv run pytest -v tests/test_eval_scenarios.py
uv run pytest -v tests/test_ortools_solver.py
```

优先阅读场景 07 与 09。长检修的输入预期得到 `INFEASIBLE`，测试通过表示系统正确识别了不可行性。冻结场景则要求一个具体工序仍在指定机台和时段执行。[场景输入](../../evals/scheduling_scenarios.json) · [测试断言](../../tests/test_eval_scenarios.py)

进行历史回放时，双方都只使用时点 T 当时已知的订单、库存和检修安排。找不到可还原的历史快照时，改为前向影子运行：保留人工派工，记录同一时点的候选计划和后续实绩。比较急单效果时还要列出被挤占的普通订单。

## 护栏、复核与审批各检查什么

- **输入与输出**　输入护栏用正则匹配一组危险 SQL 形式。输出护栏匹配这些形式及 `app_sec=` 片段。权限校验、全面的敏感字段识别、对自然语言发布声明的核验都需要应用层另行设计。[护栏实现](../../src/aps_agent_foundry/agents/guardrails.py)
- **计划复核**　求解后读取 `validation.violations`。收到 `UNKNOWN` 时，应保留“尚无结论”的状态。若返回可行解，仍需逐项核对已建模的规则。[校验器](../../src/aps_agent_foundry/solver/validator.py)
- **发布**　写回工具触发 SDK 审批，批准后生成模拟回执。同一进程内重复提交相同幂等键会得到 `SKIPPED_DUPLICATE`。生产环境还需持久化、权限校验与并发控制。[审批示例](../../examples/03_hitl_approval_flow.py) · [发布测试](../../tests/test_agent_wiring_and_hitl.py)

## 追踪一次异常回复

例如模型回复“所有急单都按期”，先找它使用的快照，再找求解工具的 `order_summaries`，最后核对回复是否忽略了 `delay_hours`。排查记录至少包含快照、方案版本、工具名、耗时、求解状态、校验结果和错误发生的步骤。

SDK tracing 可帮助查看调用顺序。对敏感输入输出，应按环境配置采集范围；本仓库使用自定义端点且缺少 OpenAI 密钥时，会关闭 OpenAI tracing。工具本身会返回计划明细，因此试点还要确认哪些字段允许进入模型上下文。[模型配置](../../src/aps_agent_foundry/config.py) · [SDK 追踪文档](https://openai.github.io/openai-agents-python/zh/tracing/)

统计成本时分别计量模型输入/输出 token、工具耗时与 CP-SAT 求解时间。可以用 `max_turns` 限制单次运行轮数，大快照留在业务系统中，按需返回摘要和可复查的标识。
