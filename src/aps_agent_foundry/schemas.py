"""Canonical vendor-agnostic Pydantic v2 schemas for industrial scheduling."""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator


class ProductionOrder(BaseModel):
    """Standardized manufacturing order normalized from ERP (e.g., Kingdee PRD_MO)."""

    order_id: str = Field(description="生产订单号，如 MO20261201")
    customer: str = Field(default="常规备库", description="客户名称或订单类型")
    product_code: str = Field(description="成品物料编码，如 P-101")
    product_name: str = Field(default="", description="成品名称")
    qty: int = Field(gt=0, description="待排剩余计划生产数量")
    due_hour: int = Field(description="距离排产零点的承诺交期小时数")
    priority: int = Field(default=1, ge=1, description="基础业务优先级（越大越重要）")
    status: str = Field(default="released", description="订单状态：released/started")


class BomItem(BaseModel):
    """Single-level BOM child requirement per 1 finished unit."""

    product_code: str
    material_code: str
    material_name: str = ""
    qty_per_unit: float = Field(gt=0)


class InventoryItem(BaseModel):
    """Warehouse stock + incoming purchase order availability."""

    material_code: str
    material_name: str = ""
    on_hand: float = Field(ge=0, description="当前即时可用库存")
    incoming_qty: float = Field(default=0.0, ge=0, description="已确认在途采购数量")
    arrival_hour: int = Field(default=0, ge=0, description="预计采购到料小时数")


class RoutingStep(BaseModel):
    """Manufacturing routing step mapped to machine capacity."""

    product_code: str
    step_seq: int = Field(ge=1)
    process_name: str
    machine_id: str
    units_per_hour: float = Field(gt=0)


class FactorySnapshot(BaseModel):
    """Point-in-time staging snapshot isolating solver/agents from live ERP databases."""

    snapshot_id: str
    source_system: str
    horizon_hours: int = Field(default=72, gt=0)
    machines: list[str]
    orders: list[ProductionOrder]
    bom: list[BomItem]
    inventory: list[InventoryItem]
    routings: list[RoutingStep]


class DataHealthIssue(BaseModel):
    """Single anomaly detected during pre-scheduling ERP master-data audit."""

    order_id: str
    severity: Literal["ERROR", "WARNING"]
    code: str
    message: str


class DataHealthReport(BaseModel):
    """Result of auditing an ERP snapshot before running material kitting or scheduling."""

    snapshot_id: str
    total_orders: int
    schedulable_order_ids: list[str]
    blocked_order_ids: list[str]
    issues: list[DataHealthIssue]


class OrderKittingResult(BaseModel):
    """Material readiness result for one manufacturing order."""

    order_id: str
    product_code: str
    is_kitted_now: bool
    earliest_start_hour: int | None = Field(ge=0)
    supply_status: Literal["ON_HAND", "INCOMING", "BLOCKED"] = "ON_HAND"
    shortage_details: list[str] = Field(default_factory=list)


class KittingReport(BaseModel):
    """Material kitting allocation report across schedulable orders."""

    snapshot_id: str
    results: list[OrderKittingResult]

    def get_earliest_start(self, order_id: str) -> int:
        for item in self.results:
            if item.order_id == order_id:
                if item.earliest_start_hour is None:
                    raise ValueError(f"工单 {order_id} 物料供应不足")
                return item.earliest_start_hour
        raise ValueError(f"工单 {order_id} 缺少齐套记录")


class FrozenTaskLock(BaseModel):
    """Frozen task lock (`R-FREEZE-001`) preventing rescheduling from moving started/frozen work."""

    order_id: str = Field(description="已开工或处于冻结期内的生产订单编号")
    step_seq: int = Field(ge=1, description="被锁定的工序号")
    machine_id: str = Field(description="锁定的设备编号")
    locked_start_hour: int = Field(ge=0, description="锁定开工小时")
    locked_end_hour: int = Field(gt=0, description="锁定完工小时")


class SchedulingConstraints(BaseModel):
    """Structured constraints extracted by LLM or passed directly into OR-Tools solver."""

    urgent_order_ids: list[str] = Field(
        default_factory=list,
        description="需要赋予10倍高额延期惩罚权重的紧急订单编号列表，如 ['MO20261202']",
    )
    maintenance_machine: str = Field(
        default="",
        description="停机检修或故障不可用的机台编号（如 'M_CNC_1'），无停机留空字符串",
    )
    maint_start_hour: int = Field(
        default=0,
        ge=0,
        description="机台停机检修开始小时（相对当前排产零点）",
    )
    maint_end_hour: int = Field(
        default=0,
        ge=0,
        description="机台停机检修结束小时（必须大于 maint_start_hour 才生效）",
    )
    allow_overtime: bool = Field(
        default=False,
        description="是否允许通过加班延长排程时间窗口（开启后可适当降低非急单延误风险）",
    )
    objective_profile_id: Literal["due_date_first", "makespan_first", "stability_first"] = Field(
        default="due_date_first",
        description="经业务确认的固定优化目标配置编号（禁止模型临时自定义任意权重）",
    )
    frozen_tasks: list[FrozenTaskLock] = Field(
        default_factory=list,
        description="重排冻结任务锁列表（R-FREEZE-001）：已开工或冻结期内工序严禁变动",
    )
    planner_note: str = Field(
        default="",
        description="计划员自然语言指令摘要说明",
    )


class ScheduledTask(BaseModel):
    """Single scheduled operation block on a machine timeline."""

    order_id: str
    step_seq: int
    process_name: str
    machine_id: str
    start_hour: int
    end_hour: int
    duration_hours: int


class OrderScheduleSummary(BaseModel):
    """Order-level finish time and delivery delay metrics."""

    order_id: str
    customer: str
    product_code: str
    due_hour: int
    earliest_start_hour: int
    scheduled_start_hour: int
    scheduled_finish_hour: int
    delay_hours: int
    is_urgent: bool


class ScheduleValidationResult(BaseModel):
    """Result from independent deterministic mathematical verifier."""

    passed: bool
    violations: list[str] = Field(default_factory=list)


class SchedulePlan(BaseModel):
    """Complete solver output, lifecycle state, and independent validation status."""

    snapshot_id: str
    plan_version: str = "v1"
    objective_profile_id: str = "due_date_first"
    lifecycle_state: Literal["DRAFT", "APPROVED", "PUBLISHED", "STALE", "PARTIAL_FAILURE"] = "DRAFT"
    solver_status: Literal["OPTIMAL", "FEASIBLE", "INFEASIBLE", "UNKNOWN", "MODEL_INVALID"]
    makespan_hours: int = 0
    total_delayed_orders: int = 0
    total_delay_hours: int = 0
    blocked_order_ids: list[str] = Field(default_factory=list)
    order_summaries: list[OrderScheduleSummary] = Field(default_factory=list)
    gantt_tasks: list[ScheduledTask] = Field(default_factory=list)
    validation: ScheduleValidationResult = Field(
        default_factory=lambda: ScheduleValidationResult(passed=False, violations=["Not validated"])
    )
    message: str = ""


class PublishReceipt(BaseModel):
    """Idempotent publish receipt recording approved ERP write-back results."""

    idempotency_key: str
    snapshot_id: str
    plan_version: str
    order_id: str
    deduplicated: bool = False
    status: Literal["SUCCESS", "SKIPPED_DUPLICATE", "FAILED"]
    note: str = ""


# Minute-based cable contracts. Order and delivery reel lengths are measured in metres.
Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Minute = Annotated[int, Field(ge=0)]
PositiveInt = Annotated[int, Field(gt=0)]
SolverStatus = Literal["OPTIMAL", "FEASIBLE", "INFEASIBLE", "UNKNOWN", "MODEL_INVALID"]


class CableRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class CableOrder(CableRecord):
    order_id: Code
    product_code: Code
    quantity_m: PositiveInt
    reel_m: PositiveInt
    due_min: int
    priority: PositiveInt = 1


class CableBomItem(CableRecord):
    product_code: Code
    material_code: Code
    unit: Code = "单位"
    qty_per_m: float = Field(gt=0)


class CableInventory(CableRecord):
    material_code: Code
    unit: Code = "单位"
    on_hand: float = Field(ge=0)
    incoming_qty: float = Field(default=0, ge=0)
    arrival_min: Minute = 0


class CableRouting(CableRecord):
    product_code: Code
    step_seq: PositiveInt
    process_name: Code
    machine_id: Code
    speed_m_per_min: float = Field(gt=0)
    setup_min: Minute = 0


class MachineWindow(CableRecord):
    machine_id: Code
    start_min: Minute
    end_min: PositiveInt

    @model_validator(mode="after")
    def positive_interval(self) -> Self:
        if self.end_min <= self.start_min:
            raise ValueError("结束分钟必须大于开始分钟")
        return self


class CableFreeze(MachineWindow):
    order_id: Code
    reel_no: PositiveInt
    step_seq: PositiveInt


class CableSnapshot(CableRecord):
    snapshot_id: Code
    origin: AwareDatetime
    orders: list[CableOrder] = Field(min_length=1)
    bom: list[CableBomItem]
    inventory: list[CableInventory]
    routings: list[CableRouting]
    shifts: list[MachineWindow] = Field(min_length=1)
    frozen_tasks: list[CableFreeze] = Field(default_factory=list)

    @model_validator(mode="after")
    def unique_keys(self) -> Self:
        for table, keys in (
            ("订单", [row.order_id for row in self.orders]),
            ("库存", [row.material_code for row in self.inventory]),
            ("BOM", [(row.product_code, row.material_code) for row in self.bom]),
            ("工艺", [(row.product_code, row.step_seq, row.machine_id) for row in self.routings]),
            ("冻结", [(row.order_id, row.reel_no, row.step_seq) for row in self.frozen_tasks]),
        ):
            if len(keys) != len(set(keys)):
                raise ValueError(f"{table}存在重复主键")
        units = {row.material_code: row.unit for row in self.inventory}
        for row in self.bom:
            if units.setdefault(row.material_code, row.unit) != row.unit:
                raise ValueError(f"物料 {row.material_code} 的单位不一致")
        return self


class CableScenario(CableRecord):
    urgent_order_ids: list[Code] = Field(default_factory=list)
    downtime: list[MachineWindow] = Field(default_factory=list)


class CableTask(CableFreeze):
    product_code: Code
    process_name: Code
    length_m: PositiveInt
    run_start_min: Minute


class CableOrderResult(CableRecord):
    order_id: Code
    due_min: int
    finish_min: Minute
    delay_min: Minute


class CableBlock(CableRecord):
    order_id: Code
    reason: str
    material_code: str = ""
    shortage_qty: float = 0


class CablePlan(CableRecord):
    snapshot_id: Code
    plan_version: Code
    scenario: CableScenario
    solver_status: SolverStatus
    validation: ScheduleValidationResult
    tasks: list[CableTask] = Field(default_factory=list)
    orders: list[CableOrderResult] = Field(default_factory=list)
    blocked: list[CableBlock] = Field(default_factory=list)
    message: str
