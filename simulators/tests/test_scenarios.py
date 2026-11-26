from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import httpx

from simulators import common
from simulators.ble import simulator as ble_simulator
from simulators.camera import simulator as camera_simulator
from simulators.heartbeat import simulator as heartbeat_simulator
from simulators.run_scenario import SCENARIO_NAMES

ROOT = Path(__file__).resolve().parents[1]
TOPOLOGY = {
    "assets": [
        {
            "id": f"00000000-0000-0000-0000-0000000000{number:02d}",
            "code": f"P-{number:03d}",
            "serial_number": f"SN-{number:03d}",
            "qr_code": f"QR-{number:03d}",
            "tags": [f"TAG-{number:03d}"],
        }
        for number in range(1, 10)
    ],
    "zones": [
        {"id": "00000000-0000-0000-0000-000000000010", "name": "Ward A"},
        {"id": "00000000-0000-0000-0000-000000000011", "name": "Ward B"},
    ],
    "cameras": [{"id": "00000000-0000-0000-0000-000000000020", "name": "CAM-1"}],
    "gateways": [
        {
            "id": f"00000000-0000-0000-0000-0000000000{number + 29:02d}",
            "name": f"GW-{number}",
            "x": x,
            "y": y,
        }
        for number, (x, y) in enumerate(((10, 10), (90, 10), (10, 90), (90, 90)), start=1)
    ],
}


class FakeClient:
    def __init__(self, *args, **kwargs) -> None:
        self.posted: list[tuple[str, dict]] = []

    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        return None

    def get(self, url: str) -> httpx.Response:
        return httpx.Response(200, json=TOPOLOGY, request=httpx.Request("GET", url))

    def post(self, url: str, json: dict) -> httpx.Response:
        self.posted.append((url, json))
        return httpx.Response(
            201,
            json={"status": "accepted"},
            request=httpx.Request("POST", url),
        )


def test_all_required_scenarios_have_recorded_expected_outputs() -> None:
    definitions = common.load_scenario_definitions()
    assert set(SCENARIO_NAMES) == {
        "normal_movement",
        "agreement",
        "camera_occlusion",
        "ble_signal_bleeding",
        "ble_tag_failure",
        "unknown_asset",
        "stale_gateway",
        "shortage_surge",
        "excess_inventory",
        "camera_silent",
        "status_never_confirmed",
    }
    assert all(
        isinstance(definitions[name].get("expected"), dict)
        and definitions[name].get("description")
        for name in SCENARIO_NAMES
    )
    assert "operational-status" not in (ROOT / "run_scenario.py").read_text(
        encoding="utf-8"
    )


def test_scenario_definitions_match_simulator_input_shapes() -> None:
    definitions = common.load_scenario_definitions()

    for definition in definitions.values():
        assert isinstance(definition.get("description"), str)
        assert definition["description"].strip()
        assert isinstance(definition.get("expected"), dict)

        camera = definition.get("camera", {"enabled": False})
        assert isinstance(camera, dict)
        if camera.get("enabled", False):
            assert isinstance(camera.get("camera_name"), str)
            assert camera.get("asset_code") or camera.get("asset_identifier")
            camera_events = camera.get("events", [{}])
            assert isinstance(camera_events, list) and camera_events
            for item in camera_events:
                assert isinstance(item, dict)
                assert item.get("zone_name", camera.get("zone_name"))
                confidence = item.get("confidence", camera.get("confidence", 0.9))
                assert isinstance(confidence, (int, float))
                assert 0.0 <= confidence <= 1.0

        ble = definition.get("ble", {"enabled": False})
        assert isinstance(ble, dict)
        if ble.get("enabled", False):
            assert ble.get("asset_code") or ble.get("tag_id")
            ble_events = ble.get("events", [{}])
            assert isinstance(ble_events, list) and ble_events
            for item in ble_events:
                assert isinstance(item, dict)
                readings = item.get("readings", ble.get("readings", []))
                assert isinstance(readings, list) and readings
                for reading in readings:
                    assert isinstance(reading, dict)
                    assert isinstance(reading.get("gateway_name"), str)
                    assert isinstance(reading.get("rssi"), (int, float))
                    assert -127.0 <= reading["rssi"] <= 0.0

        heartbeat = definition.get("heartbeat", {"enabled": False})
        assert isinstance(heartbeat, dict)
        if heartbeat.get("enabled", False):
            assert heartbeat.get("sensor_type") in {"camera", "gateway"}
            assert isinstance(heartbeat.get("sensor_name"), str)

        demand = definition.get("demand")
        if demand is not None:
            assert isinstance(demand, dict)
            assert isinstance(demand.get("zone_name"), str)
            assert isinstance(demand.get("asset_code"), str)
            assert isinstance(demand.get("target_demand"), int)
            assert demand["target_demand"] >= 0


def test_camera_simulator_posts_public_event_for_configured_zone(monkeypatch) -> None:
    fake = FakeClient()
    monkeypatch.setattr(camera_simulator.httpx, "Client", lambda **kwargs: fake)

    event_ids = camera_simulator.run("agreement", base_url="http://test")

    assert len(event_ids) == 1
    url, payload = fake.posted[0]
    assert url == "http://test/api/v1/events/camera"
    assert set(payload) == {"camera_id", "event_id", "timestamp", "detections"}
    assert payload["event_id"] == event_ids[0]
    datetime.fromisoformat(payload["timestamp"])
    assert payload["camera_id"] == TOPOLOGY["cameras"][0]["id"]
    assert payload["detections"][0]["asset_identifier"] == "TAG-002"
    assert set(payload["detections"][0]) == {
        "asset_identifier",
        "confidence",
        "zone_id",
    }
    assert 0.0 <= payload["detections"][0]["confidence"] <= 1.0
    assert payload["detections"][0]["zone_id"] == TOPOLOGY["zones"][0]["id"]


def test_ble_simulator_posts_gateway_batch_with_one_timestamp(monkeypatch) -> None:
    fake = FakeClient()
    monkeypatch.setattr(ble_simulator.httpx, "Client", lambda **kwargs: fake)

    event_ids = ble_simulator.run("agreement", base_url="http://test")

    assert len(event_ids) == 1
    url, payload = fake.posted[0]
    assert url == "http://test/api/v1/events/ble"
    assert set(payload) == {"tag_id", "event_id", "timestamp", "readings"}
    assert payload["event_id"] == event_ids[0]
    datetime.fromisoformat(payload["timestamp"])
    assert payload["tag_id"] == "TAG-002"
    assert len(payload["readings"]) == 2
    assert all(
        set(reading) == {"gateway_id", "rssi", "timestamp"}
        and isinstance(reading["gateway_id"], str)
        and isinstance(reading["rssi"], (int, float))
        for reading in payload["readings"]
    )
    assert len({reading["gateway_id"] for reading in payload["readings"]}) == 2
    assert {reading["timestamp"] for reading in payload["readings"]} == {
        payload["timestamp"]
    }


def test_heartbeat_simulator_posts_timestamp_only_payload(monkeypatch) -> None:
    fake = FakeClient()
    monkeypatch.setattr(heartbeat_simulator.httpx, "Client", lambda **kwargs: fake)
    monkeypatch.setattr(
        heartbeat_simulator,
        "load_scenario",
        lambda _component, _name: {
            "enabled": True,
            "sensor_type": "camera",
            "sensor_name": "CAM-1",
            "interval_seconds": 1,
            "duration_seconds": 0.001,
        },
    )

    heartbeat_simulator.run("test-heartbeat", base_url="http://test")

    assert len(fake.posted) == 1
    url, payload = fake.posted[0]
    assert url == (
        "http://test/api/v1/sensors/"
        f"{TOPOLOGY['cameras'][0]['id']}/heartbeat"
    )
    assert set(payload) == {"timestamp"}
    datetime.fromisoformat(payload["timestamp"])


def test_disabled_camera_silence_posts_no_negative_detection(monkeypatch) -> None:
    fake = FakeClient()
    monkeypatch.setattr(camera_simulator.httpx, "Client", lambda **kwargs: fake)

    assert camera_simulator.run("camera_silent", base_url="http://test") == []
    assert fake.posted == []


def test_stale_event_timestamp_is_older_than_twenty_minutes() -> None:
    stale = datetime.fromisoformat(common.event_timestamp("now_minus_20m"))
    assert (datetime.now(UTC) - stale).total_seconds() >= 19 * 60
