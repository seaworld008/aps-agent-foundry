"""Exercise the operator HTTP boundary with bundled samples and no model key."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from http.server import ThreadingHTTPServer

import pytest
import requests

from aps_agent_foundry.webapp import PlannerHandler


@pytest.fixture
def workbench(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.setenv("APS_CABLE_INPUT", "")
    with ThreadingHTTPServer(("127.0.0.1", 0), PlannerHandler) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            worker.join(timeout=5)


def test_operator_import_and_comparison(workbench: str) -> None:
    client = requests.Session()
    client.trust_env = False
    with client:
        default = client.get(workbench + "/api/default", timeout=10).json()
        for fmt in ("xlsx", "zip"):
            template = client.get(workbench + "/api/template." + fmt, timeout=10)
            template.raise_for_status()
            uploaded = client.post(
                workbench + "/api/import?format=" + fmt,
                data=template.content,
                headers={"Content-Type": "application/octet-stream"},
                timeout=10,
            )
            uploaded.raise_for_status()
            assert uploaded.json() == default

        results = []
        for scenario in (
            {},
            {
                "urgent_order_ids": ["CBL-02"],
                "downtime": [{"machine_id": "SHEATH-1", "start_min": 90, "end_min": 180}],
            },
        ):
            reply = client.post(
                workbench + "/api/solve",
                json={"snapshot": default, "scenario": scenario},
                timeout=15,
            )
            reply.raise_for_status()
            plan = reply.json()
            assert plan["snapshot_id"] == default["snapshot_id"]
            assert plan["validation"]["passed"] and plan["tasks"]
            results.append(plan["plan_version"])
        assert results[0] != results[1]


def test_operator_diagnostics_and_model_consent(workbench: str) -> None:
    client = requests.Session()
    client.trust_env = False
    with client:
        response = client.post(
            workbench + "/api/import?format=xlsx",
            data=b"incomplete upload",
            headers={"Content-Type": "application/octet-stream"},
            timeout=5,
        )
        assert response.status_code == 422 and response.json()["error"]
        snapshot = client.get(workbench + "/api/default", timeout=10).json()
        response = client.post(
            workbench + "/api/translate",
            json={"snapshot": snapshot, "note": "优先 CBL-02", "consent": False},
            timeout=5,
        )
        assert response.status_code == 422
        assert "确认" in response.json()["error"]
