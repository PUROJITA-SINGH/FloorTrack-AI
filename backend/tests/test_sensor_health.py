"""Gate C2: sensor health keeps liveness and detection coverage separate."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import Camera
from scripts.seed import seed_database


@pytest.fixture
def client() -> TestClient:
    seed_database()
    return TestClient(app)


def _sensors(client: TestClient) -> dict[str, dict[str, Any]]:
    response = client.get("/api/v1/sensors")
    assert response.status_code == 200
    return {sensor["name"]: sensor for sensor in response.json()["sensors"]}


def _topology(client: TestClient, collection: str, key: str, value: str) -> dict:
    entries = client.get("/api/v1/simulator/topology").json()[collection]
    return next(entry for entry in entries if entry[key] == value)


def _heartbeat(client: TestClient, sensor_id: str, age_seconds: float) -> dict:
    timestamp = datetime.now(UTC) - timedelta(seconds=age_seconds)
    response = client.post(
        f"/api/v1/sensors/{sensor_id}/heartbeat",
        json={"timestamp": timestamp.isoformat()},
    )
    assert response.status_code == 200
    return response.json()


def _post_ble(client: TestClient, gateway_ids: list[str], when: datetime) -> int:
    tag = _topology(client, "assets", "code", "P-001")["tags"][0]
    return client.post(
        "/api/v1/events/ble",
        json={
            "tag_id": tag,
            "event_id": f"sensor-health-{uuid4()}",
            "timestamp": when.isoformat(),
            "readings": [{"gateway_id": g, "rssi": -50} for g in gateway_ids],
        },
    ).status_code


def _when(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _asset_state(client: TestClient) -> list[dict[str, Any]]:
    """Everything stored about the assets; `freshness` is an age, so it ticks."""
    return [
        {key: value for key, value in asset.items() if key != "freshness"}
        for asset in client.get("/api/v1/assets").json()
    ]


def test_lists_every_device_with_separate_fields(client: TestClient) -> None:
    sensors = _sensors(client)

    assert sum(s["type"] == "camera" for s in sensors.values()) == 3
    assert sum(s["type"] == "gateway" for s in sensors.values()) == 4
    for sensor in sensors.values():
        assert sensor["heartbeat_status"] == "offline"  # no heartbeat yet
        assert sensor["last_heartbeat_at"] is None
        assert sensor["last_detection_at"] is None
        assert sensor["heartbeat_timeout_s"] == 60


def test_fresh_detections_with_stale_heartbeat_report_offline_and_change_no_asset(
    client: TestClient,
) -> None:
    asset = _topology(client, "assets", "code", "P-001")
    camera = _topology(client, "cameras", "name", "CAM-1")
    zone = _topology(client, "zones", "name", "Ward A")
    response = client.post(
        "/api/v1/events/camera",
        json={
            "camera_id": camera["id"],
            "event_id": f"sensor-health-{uuid4()}",
            "timestamp": datetime.now(UTC).isoformat(),
            "detections": [
                {
                    "asset_identifier": asset["tags"][0],
                    "confidence": 0.9,
                    "zone_id": zone["id"],
                }
            ],
        },
    )
    assert response.status_code == 201
    before = _asset_state(client)

    for age, expected in ((90, "degraded"), (600, "offline")):
        with SessionLocal() as session:
            session.get(Camera, camera["id"]).last_heartbeat_at = None
            session.commit()
        _heartbeat(client, camera["id"], age)

        health = _sensors(client)["CAM-1"]
        assert health["heartbeat_status"] == expected
        age_of_detection = datetime.now(UTC) - _when(health["last_detection_at"])
        assert age_of_detection < timedelta(seconds=30)
        assert _asset_state(client) == before


def test_status_is_recomputed_when_heartbeats_stop(client: TestClient) -> None:
    camera = _topology(client, "cameras", "name", "CAM-1")
    assert _heartbeat(client, camera["id"], 0)["status"] == "active"
    assert _sensors(client)["CAM-1"]["heartbeat_status"] == "active"
    # A healthy idle device is active without ever detecting anything.
    assert _sensors(client)["CAM-1"]["last_detection_at"] is None

    with SessionLocal() as session:
        stored = session.get(Camera, camera["id"])
        stored.last_heartbeat_at = datetime.now(UTC) - timedelta(minutes=10)
        assert stored.status == "active"  # the stored value is now out of date
        session.commit()

    assert _sensors(client)["CAM-1"]["heartbeat_status"] == "offline"


def test_delayed_heartbeat_does_not_move_liveness_backwards(
    client: TestClient,
) -> None:
    camera = _topology(client, "cameras", "name", "CAM-1")
    recent = _heartbeat(client, camera["id"], 1)

    delayed = _heartbeat(client, camera["id"], 600)

    assert delayed["status"] == "active"
    # Compare instants: the offset follows the database session time zone.
    assert _when(delayed["last_heartbeat_at"]) == _when(recent["last_heartbeat_at"])


def test_ble_batches_update_gateway_detection_but_not_liveness(
    client: TestClient,
) -> None:
    first = _topology(client, "gateways", "name", "GW-1")["id"]
    second = _topology(client, "gateways", "name", "GW-2")["id"]
    now = datetime.now(UTC)

    assert _post_ble(client, [first, second], now) == 201
    assert _post_ble(client, [first], now - timedelta(minutes=5)) == 201

    sensors = _sensors(client)
    for name in ("GW-1", "GW-2"):
        assert _when(sensors[name]["last_detection_at"]) == now
        assert sensors[name]["last_heartbeat_at"] is None
        assert sensors[name]["heartbeat_status"] == "offline"
    assert sensors["GW-3"]["last_detection_at"] is None


def test_rejected_ble_batch_records_no_detection(client: TestClient) -> None:
    gateway = _topology(client, "gateways", "name", "GW-1")["id"]

    assert _post_ble(client, [gateway, str(uuid4())], datetime.now(UTC)) == 422

    assert _sensors(client)["GW-1"]["last_detection_at"] is None


@pytest.mark.parametrize(
    ("path", "method"),
    [
        ("/api/v1/health", "get"),
        ("/api/v1/sensors", "get"),
        ("/api/v1/sensors/{sensor_id}/heartbeat", "post"),
        ("/api/v1/assets/{asset_id}/status-history", "get"),
    ],
)
def test_response_is_typed_in_openapi(path: str, method: str) -> None:
    schema = app.openapi()["paths"][path][method]["responses"]["200"]
    body = schema["content"]["application/json"]["schema"]

    assert "$ref" in body or "$ref" in body.get("items", {}), body
