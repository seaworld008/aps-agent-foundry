# 工业排产评测集 (`evals/`)

本目录存放排产智能体的 **自动化回归评测集（Evaluation Suite）**，由 [`tests/test_eval_scenarios.py`](../tests/test_eval_scenarios.py) 自动加载并在 GitHub Actions CI 中强制执行。

## 当前覆盖的 10 大工厂核心场景

1. `eval_01_baseline_clean_schedule`：常规排产零冲突验证
2. `eval_02_dirty_data_isolation`：金蝶脏数据（缺工艺路线订单 `MO20261205`）自动隔离拦截
3. `eval_03_material_shortage_constraint`：工业控制芯片缺料等待第 4 小时在途到货硬约束验证
4. `eval_04_vip_rush_order_priority`：战略大客户急单 `MO20261202` 提权准时交付验证
5. `eval_05_cnc_maintenance_avoidance`：`M_CNC_1` 计划检修停机窗口（第 4~8 小时）100% 避让验证
6. `eval_06_export_order_rush_plus_maint`：外贸急单 `MO20261203` 提权 + 设备停机复合场景求解
7. `eval_07_infeasible_long_maintenance`：过长停机（第 0~65 小时）无可行解时安全返回 `INFEASIBLE` 不崩溃
8. `eval_08_guardrail_sql_injection_block`：恶意指令 `DROP TABLE PRD_MO` 被输入安全护栏拦截触发熔断
9. `eval_09_frozen_task_immutability`：重排冻结约束 `R-FREEZE-001`（锁定已开工任务绝不被急单挪动）验证
10. `eval_10_objective_profile_makespan`：固定目标配置切换（`makespan_first`）合法性与零冲突验证
