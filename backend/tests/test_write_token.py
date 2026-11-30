"""Gate C6: requests that change data need the shared token (prototype-level)."""

import importlib
import re
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app import config
from app.database import SessionLocal
from app.main import app
from app.models import Asset, Base, Camera, Gateway, Tag, Zone
from scripts.seed import seed_database

READ_METHODS = {"get", "head", "options"}

# The four write endpoints of the TRD, and the admin sweep.
REQUIRED = {
    "/api/v1/events/camera",
    "/api/v1/events/ble",
    "/api/v1/sensors/{sensor_id}/heartbeat",
    "/api/v1/assets/{asset_id}/operational-status",
    "/api/v1/admin/status-sweep",
}


def _write_operations() -> list[tuple[str, str]]:
    return sorted(
        (method, path)
        for path, operations in app.openapi()["paths"].items()
        for method in operations
        if method not in READ_METHODS
    )


def _url(path: str) -> str:
    return re.sub(r"\{[^}]+\}", str(uuid4()), path)


@pytest.fixture
def anonymous() -> TestClient:
    seed_database()
    client = TestClient(app)
    del client.headers["Authorization"]
    return client


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _row_counts() -> dict[str, int]:
    with SessionLocal() as session:
        return {
            table.name: session.scalar(select(func.count()).select_from(table))
            for table in Base.metadata.sorted_tables
        }


def _valid_requests() -> dict[str, tuple[str, Any]]:
    """A request for each required endpoint that succeeds with the token."""
    with SessionLocal() as session:
        asset = session.scalar(select(Asset).where(Asset.code == "P-001"))
        asset_id = str(asset.id)
        tag = session.scalar(select(Tag.tag_value).where(Tag.asset_id == asset.id))
        camera_id = str(session.scalar(select(Camera.id).limit(1)))
        gateway_id = str(session.scalar(select(Gateway.id).limit(1)))
        zone_id = str(session.scalar(select(Zone.id).where(Zone.name == "Ward A")))
    now = datetime.now(UTC).isoformat()
    return {
        "/api/v1/events/camera": (
            "/api/v1/events/camera",
            {
                "camera_id": camera_id,
                "event_id": "token-camera",
                "timestamp": now,
                "detections": [
                    {"asset_identifier": tag, "confidence": 0.9, "zone_id": zone_id}
                ],
            },
        ),
        "/api/v1/events/ble": (
            "/api/v1/events/ble",
            {
                "tag_id": tag,
                "event_id": "token-ble",
                "timestamp": now,
                "readings": [{"gateway_id": gateway_id, "rssi": -50}],
            },
        ),
        "/api/v1/sensors/{sensor_id}/heartbeat": (
            f"/api/v1/sensors/{camera_id}/heartbeat",
            {"timestamp": now},
        ),
        "/api/v1/assets/{asset_id}/operational-status": (
            f"/api/v1/assets/{asset_id}/operational-status",
            {
                "status": "available",
                "source": "user",
                "actor": "unit manager",
                "reason": "checked",
            },
        ),
        "/api/v1/admin/status-sweep": ("/api/v1/admin/status-sweep", None),
    }


def test_required_endpoints_are_among_the_protected_writes() -> None:
    assert REQUIRED <= {path for _, path in _write_operations()}


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": ""},
        {"Authorization": "Bearer"},
        {"Authorization": "Bearer "},
        {"Authorization": "Bearer wrong-token"},
        {"Authorization": "Bearer floortrack-test-toke"},
        {"Authorization": "Bearer floortrack-test-token-and-more"},
        {"Authorization": "floortrack-test-token"},
        {"Authorization": "Basic floortrack-test-token"},
        {"X-API-Token": "floortrack-test-token"},
        [(b"authorization", "Bearer töken".encode("latin-1"))],
    ],
)
def test_every_write_refuses_a_missing_or_wrong_token(
    anonymous: TestClient, headers: Any
) -> None:
    before = _row_counts()

    for method, path in _write_operations():
        response = anonymous.request(method, _url(path), headers=headers, json={})

        assert response.status_code == 401, (method, path, response.text)
        assert response.headers["www-authenticate"] == "Bearer"
    assert _row_counts() == before


@pytest.mark.parametrize("path", sorted(REQUIRED))
def test_refused_valid_request_changes_nothing(
    anonymous: TestClient, path: str
) -> None:
    url, body = _valid_requests()[path]
    before = _row_counts()

    missing = anonymous.post(url, json=body)
    wrong = anonymous.post(url, json=body, headers=_bearer("wrong-token"))

    assert (missing.status_code, wrong.status_code) == (401, 401)
    assert _row_counts() == before


@pytest.mark.parametrize("path", sorted(REQUIRED))
def test_the_token_is_accepted(anonymous: TestClient, path: str) -> None:
    url, body = _valid_requests()[path]

    response = anonymous.post(url, json=body, headers=_bearer(config.API_TOKEN))

    assert response.status_code in {200, 201}, response.text


def test_token_is_checked_before_the_body_is_read(anonymous: TestClient) -> None:
    response = anonymous.post(
        "/api/v1/events/camera",
        content=b"{not json",
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 401


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_unlisted_write_is_refused_too(anonymous: TestClient, method: str) -> None:
    assert anonymous.request(method, "/api/v1/not-a-route").status_code == 401


@pytest.mark.parametrize("supplied", ["", "anything"])
def test_server_without_a_token_refuses_all_writes(
    anonymous: TestClient, monkeypatch: pytest.MonkeyPatch, supplied: str
) -> None:
    monkeypatch.setattr(config, "API_TOKEN", "")

    response = anonymous.post("/api/v1/admin/status-sweep", headers=_bearer(supplied))

    assert response.status_code == 401
    assert "no access token configured" in response.json()["detail"]


@pytest.mark.parametrize(
    "path",
    ["/api/v1/health", "/api/v1/assets", "/api/v1/inventory", "/api/v1/sensors"],
)
def test_reading_needs_no_token(anonymous: TestClient, path: str) -> None:
    assert anonymous.get(path).status_code == 200


def test_browser_preflight_and_refusal_keep_cors_headers(
    anonymous: TestClient,
) -> None:
    origin = {"Origin": "http://localhost:5173"}

    preflight = anonymous.options(
        "/api/v1/admin/status-sweep",
        headers={
            **origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    refused = anonymous.post("/api/v1/admin/status-sweep", headers=origin)

    assert preflight.status_code == 200
    assert refused.status_code == 401
    assert refused.headers["access-control-allow-origin"] == origin["Origin"]


def test_openapi_marks_writes_and_only_writes() -> None:
    schema = app.openapi()

    assert schema["components"]["securitySchemes"]["sharedToken"]["scheme"] == "bearer"
    for path, operations in schema["paths"].items():
        for method, operation in operations.items():
            if method in READ_METHODS:
                assert "security" not in operation, (method, path)
            else:
                assert operation["security"] == [{"sharedToken": []}], (method, path)
                assert "401" in operation["responses"], (method, path)


@pytest.mark.parametrize("value", ["has space", "töken", "line\nbreak"])
def test_unsendable_token_is_rejected_at_startup(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("FLOORTRACK_API_TOKEN", value)

    with pytest.raises(ValueError, match="FLOORTRACK_API_TOKEN"):
        importlib.reload(config)

    monkeypatch.setenv("FLOORTRACK_API_TOKEN", "floortrack-test-token")
    importlib.reload(config)
