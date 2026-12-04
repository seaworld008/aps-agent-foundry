"""Tests for pre-scheduling ERP data health check and material kitting services."""

from __future__ import annotations

from aps_agent_foundry.connectors.sample_factory import SampleFactoryConnector
from aps_agent_foundry.services.data_health import run_data_health_check
from aps_agent_foundry.services.kitting import run_kitting_analysis


def test_data_health_isolates_missing_routing_order() -> None:
    snapshot = SampleFactoryConnector().load_snapshot()
    report = run_data_health_check(snapshot)

    assert report.total_orders == 5
    assert report.blocked_order_ids == ["MO20261205"]
    assert set(report.schedulable_order_ids) == {
        "MO20261201",
        "MO20261202",
        "MO20261203",
        "MO20261204",
    }
    error_codes = {issue.code for issue in report.issues}
    assert "MISSING_ROUTING" in error_codes


def test_kitting_computes_incoming_po_delay_for_chip_shortage() -> None:
    snapshot = SampleFactoryConnector().load_snapshot()
    health = run_data_health_check(snapshot)
    kitting = run_kitting_analysis(snapshot, schedulable_order_ids=health.schedulable_order_ids)

    by_id = {item.order_id: item for item in kitting.results}
    assert by_id["MO20261201"].is_kitted_now is True
    assert by_id["MO20261201"].earliest_start_hour == 0
    assert by_id["MO20261202"].is_kitted_now is False
    assert by_id["MO20261202"].earliest_start_hour == 4
    assert by_id["MO20261203"].is_kitted_now is True
    assert by_id["MO20261204"].is_kitted_now is True
