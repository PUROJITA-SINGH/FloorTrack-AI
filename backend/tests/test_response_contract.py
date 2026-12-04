"""Gate C7: what each operation really returns matches what the API document says.

FastAPI does not check a handler that builds its own JSONResponse (the BLE and
camera endpoints), so every operation's real body is checked here.
"""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi.routing import APIRoute, iter_route_contexts
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from app.main import app
from scripts.seed import seed_database

V1 = "/api/v1"


def _documented_models() -> dict[tuple[str, str], dict[int, Any]]:
    """The success model of every live operation, by status code."""
    models: dict[tuple[str, str], dict[int, Any]] = {}
    for context in iter_route_contexts(app.routes):
        if not isinstance(context.original_route, APIRoute):
            continue
        by_status = {context.status_code or 200: context.response_model}
        by_status.update(
            {
                int(status): extra["model"]
                for status, extra in context.responses.items()
                if "model" in extra
            }
        )
        for method in context.methods:
            models[(method, context.path)] = by_status
    return models


class Checker:
    def __init__(self) -> None:
        self.client = TestClient(app)
        self.models = _documented_models()
        self.seen: set[tuple[str, str]] = set()

    def __call__(
        self,
        method: str,
        template: str,
        *,
        status: int = 200,
        params: dict[str, Any] | None = None,
        body: Any = None,
        **path: str,
    ) -> Any:
        url = V1 + template.format(**path)
        response = self.client.request(method, url, params=params, json=body)
        assert response.status_code == status, (method, url, response.text)

        operation = (method, V1 + template)
        model = self.models[operation].get(status)
        assert model is not None, f"{operation} documents no model for {status}"
        adapter = TypeAdapter(model)
        validated = adapter.validate_json(response.content)
        dumped = adapter.dump_python(validated, mode="json", exclude_unset=True)
        # Compared as text, so that 1 and 1.0 or true and 1 are not "equal".
        assert json.dumps(dumped, sort_keys=True) == json.dumps(
            response.json(), sort_keys=True
        ), operation
        self.seen.add(operation)
        return response.json()


def test_every_operation_returns_its_documented_shape() -> None:
    seed_database()
    call = Checker()
    start = datetime.now(UTC) - timedelta(seconds=60)

    topology = call("GET", "/simulator/topology")
    assets = {asset["code"]: asset for asset in topology["assets"]}
    zones = {zone["name"]: zone["id"] for zone in topology["zones"]}
    cameras = {camera["name"]: camera["id"] for camera in topology["cameras"]}
    gateways = {gateway["name"]: gateway["id"] for gateway in topology["gateways"]}
    first = assets["P-001"]["id"]
    pump_type = None

    def stamp(offset: int) -> str:
        return (start + timedelta(seconds=offset)).isoformat()

    def camera(event_id: str, code: str, zone: str, offset: int) -> dict[str, Any]:
        return {
            "camera_id": cameras["CAM-1"],
            "event_id": event_id,
            "timestamp": stamp(offset),
            "detections": [
                {
                    "asset_identifier": assets[code]["tags"][0],
                    "confidence": 0.9,
                    "zone_id": zones[zone],
                }
            ],
        }

    def ble(
        event_id: str, code: str, readings: dict[str, int], offset: int
    ) -> dict[str, Any]:
        return {
            "tag_id": assets[code]["tags"][0],
            "event_id": event_id,
            "timestamp": stamp(offset),
            "readings": [
                {"gateway_id": gateways[name], "rssi": rssi}
                for name, rssi in readings.items()
            ],
        }

    near_ward_a = {"GW-1": -50, "GW-2": -90, "GW-3": -90}
    near_nurse_station = {"GW-4": -50, "GW-2": -55}
    fuse = {"trigger_fusion": True}

    # Before any evidence: unplaced assets and empty histories.
    call("GET", "/health")
    assert call("GET", "/zones")
    assert call("GET", "/sensors")["sensors"]
    assert call("GET", "/assets")
    call("GET", "/assets/{asset_id}", asset_id=first)
    call("GET", "/assets/{asset_id}/history", asset_id=first)
    call("GET", "/assets/{asset_id}/status-history", asset_id=first)
    call(
        "POST",
        "/sensors/{sensor_id}/heartbeat",
        sensor_id=cameras["CAM-1"],
        body={"timestamp": stamp(0)},
    )

    # Events, with and without fusion, and repeated.
    agreeing = camera("c-agree", "P-002", "Ward A", 1)
    call("POST", "/events/camera", status=201, params=fuse, body=agreeing)
    call("POST", "/events/camera", body=agreeing)
    agreeing_ble = ble("b-agree", "P-002", near_ward_a, 1)
    accepted = call(
        "POST", "/events/ble", status=201, params=fuse, body=agreeing_ble
    )
    assert "status" not in accepted["fusion_results"][0]
    call("POST", "/events/ble", body=agreeing_ble)
    call(
        "POST",
        "/events/camera",
        status=201,
        body=camera("c-plain", "P-003", "Ward A", 2),
    )
    call(
        "POST",
        "/events/ble",
        status=201,
        body=ble("b-plain", "P-003", near_ward_a, 2),
    )

    call(
        "POST",
        "/events/camera",
        status=201,
        body=camera("c-conflict", "P-004", "Ward A", 3),
    )
    conflict = call(
        "POST",
        "/events/ble",
        status=201,
        params=fuse,
        body=ble("b-conflict", "P-004", near_nurse_station, 3),
    )["fusion_results"][0]
    assert conflict["decision_status"] == "sensor_disagreement"
    assert conflict["review_alert_id"]

    silent = call(
        "POST",
        "/events/ble",
        status=201,
        params=fuse,
        body=ble("b-single", "P-008", {"GW-1": -50}, 4),
    )["fusion_results"][0]
    assert silent["status"] == "camera_silent"

    combined = call(
        "POST",
        "/events/ingest-and-fuse",
        body={
            "camera_events": [camera("c-both", "P-005", "Ward A", 5)],
            "ble_events": [ble("b-both", "P-009", {"GW-1": -50}, 5)],
        },
    )
    assert {r.get("status") for r in combined["fusion_results"]} == {
        None,
        "camera_silent",
    }
    run = call("POST", "/fusion/run")
    assert {r["status"] for r in run["results"]} == {"fused", "camera_silent"}

    assert call("GET", "/events/{event_id}", event_id="b-agree")["source"] == "ble"
    evidence = call("GET", "/events/{event_id}", event_id="c-agree")
    assert evidence["source"] == "camera"

    # After fusion: filled-in evidence and movement history.
    assert call("GET", "/assets")
    for code in ("P-002", "P-004", "P-008"):
        call("GET", "/assets/{asset_id}", asset_id=assets[code]["id"])
    movements = call(
        "GET", "/assets/{asset_id}/history", asset_id=assets["P-002"]["id"]
    )
    assert movements[0]["evidence_links"]

    # Confirmations: more usable pumps in Ward A than its PAR needs elsewhere.
    for number, code in enumerate(sorted(assets), start=10):
        zone = "Ward A" if number < 22 else "Storage"
        call(
            "POST",
            "/events/camera",
            status=201,
            params=fuse,
            body=camera(f"c-place-{code}", code, zone, number),
        )
    for code, asset in sorted(assets.items()):
        call(
            "POST",
            "/assets/{asset_id}/operational-status",
            asset_id=asset["id"],
            body={
                "status": "available",
                "source": "user",
                "actor": "unit manager",
                "reason": "checked",
            },
        )
    call(
        "POST",
        "/assets/{asset_id}/operational-status",
        asset_id=assets["P-042"]["id"],
        body={
            "status": "status_unknown",
            "source": "workflow_adapter",
            "adapter_name": "check-adapter",
            "reason": "needs a check",
        },
    )
    call("GET", "/assets/{asset_id}", asset_id=first)
    assert call("GET", "/assets/{asset_id}/status-history", asset_id=first)
    swept = call("POST", "/admin/status-sweep", body={"asset_id": first})
    assert swept["expired_count"] == 1

    inventory = call("GET", "/inventory")
    assert {row["status"] for row in inventory} == {"ok", "deficit"}
    recommendations = call("GET", "/inventory/recommendations")
    assert recommendations
    transfer = recommendations[0]
    draft = call(
        "POST",
        "/inventory/redistributions",
        body={
            "source_zone_id": zones[transfer["source_zone"]],
            "destination_zone_id": zones[transfer["destination_zone"]],
            "asset_id": transfer["asset_id"],
            "created_by": "unit supervisor",
        },
    )
    call(
        "POST",
        "/inventory/redistributions/{draft_id}/confirm",
        draft_id=draft["id"],
        body={"actor": "unit manager"},
    )
    call("GET", "/forecast")

    work_order = call(
        "POST",
        "/cmms/work-orders",
        body={"asset_id": first, "reason": "check", "created_by": "unit manager"},
    )
    call(
        "POST",
        "/cmms/work-orders/{draft_id}/confirm",
        draft_id=work_order["id"],
        body={"actor": "unit manager"},
    )
    call(
        "POST",
        "/webhooks/{channel}",
        channel="slack",
        body={"title": "Operational notice", "message": "Review the inventory."},
    )

    # Alerts: both kinds listed, then each action.
    alerts = call("GET", "/alerts")
    assert any(alert["asset_id"] for alert in alerts)
    assert any(alert["asset_id"] is None for alert in alerts)
    pump_type = alerts[0]["asset_type_id"]
    call("POST", "/alerts/reconcile")
    created = call(
        "POST",
        "/alerts",
        body={
            "alert_type": "operational_notice",
            "zone_id": zones["Ward A"],
            "asset_type_id": pump_type,
            "count": 0,
            "par_count": 0,
            "severity": "low",
            "title": "Operational notice",
            "message": "Review the inventory.",
        },
    )
    call(
        "POST",
        "/alerts/{alert_id}/confirm",
        alert_id=created["id"],
        body={"actor": "unit manager", "channel": "teams"},
    )
    call(
        "POST",
        "/alerts/{alert_id}/acknowledge",
        alert_id=alerts[0]["id"],
        body={"actor": "unit manager"},
    )
    call("POST", "/alerts/{alert_id}/dismiss", alert_id=alerts[-1]["id"])
    assert call("GET", "/alerts", params={"status": "acknowledged"})
    call(
        "POST",
        "/events/demand",
        status=201,
        body={
            "zone_id": zones["Ward A"],
            "asset_type_id": pump_type,
            "demand_count": 2,
            "event_date": start.date().isoformat(),
        },
    )

    assert call.seen == set(call.models)
