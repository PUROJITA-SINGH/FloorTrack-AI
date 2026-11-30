"""A transfer draft is only accepted for a usable asset moving between two zones."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.database import SessionLocal
from app.main import app
from app.models import Asset, AuditLog, WebhookLog, Zone
from scripts.seed import seed_database

ENDPOINT = "/api/v1/inventory/redistributions"


@pytest.fixture
def client() -> TestClient:
    seed_database()
    return TestClient(app)


def _zone_id(name: str) -> str:
    with SessionLocal() as session:
        return str(session.scalar(select(Zone.id).where(Zone.name == name)))


def _change_asset(code: str, **values: Any) -> str:
    with SessionLocal() as session:
        asset = session.scalar(select(Asset).where(Asset.code == code))
        for field, value in values.items():
            setattr(asset, field, value)
        session.commit()
        return str(asset.id)


def _set_status(client: TestClient, asset_id: str, status: str) -> None:
    response = client.post(
        f"/api/v1/assets/{asset_id}/operational-status",
        json={
            "status": status,
            "source": "user",
            "actor": "unit manager",
            "reason": "checked",
        },
    )
    assert response.status_code == 200


def _pump_in_storage(client: TestClient, status: str | None = "available") -> str:
    asset_id = _change_asset("P-001", current_zone_id=_zone_id("Storage"))
    if status is not None:
        _set_status(client, asset_id, status)
    return asset_id


def _body(asset_id: str, **overrides: str) -> dict[str, str]:
    return {
        "source_zone_id": _zone_id("Storage"),
        "destination_zone_id": _zone_id("Ward A"),
        "asset_id": asset_id,
        "created_by": "unit supervisor",
        **overrides,
    }


def _count(model: type) -> int:
    with SessionLocal() as session:
        return session.scalar(select(func.count()).select_from(model))


def _expire_without_sweeping(asset_id: str) -> None:
    with SessionLocal() as session:
        asset = session.get(Asset, asset_id)
        asset.status_stale_after = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()


def test_usable_asset_in_the_source_zone_is_accepted(client: TestClient) -> None:
    response = client.post(ENDPOINT, json=_body(_pump_in_storage(client)))

    assert response.status_code == 200
    assert response.json()["status"] == "draft"
    assert response.json()["requires_human_confirmation"] is True
    assert _count(WebhookLog) == 1


@pytest.mark.parametrize("status", [None, "in_use", "maintenance", "status_unknown"])
def test_asset_that_is_not_usable_is_rejected(
    client: TestClient, status: str | None
) -> None:
    response = client.post(ENDPOINT, json=_body(_pump_in_storage(client, status)))

    assert response.status_code == 409
    assert "available" in response.json()["detail"]
    assert _count(WebhookLog) == 0


def test_expired_confirmation_is_rejected_before_any_sweep(client: TestClient) -> None:
    asset_id = _pump_in_storage(client)
    _expire_without_sweeping(asset_id)

    response = client.post(ENDPOINT, json=_body(asset_id))

    assert response.status_code == 409
    assert _count(WebhookLog) == 0


def test_same_source_and_destination_is_rejected(client: TestClient) -> None:
    asset_id = _pump_in_storage(client)

    response = client.post(
        ENDPOINT, json=_body(asset_id, destination_zone_id=_zone_id("Storage"))
    )

    assert response.status_code == 422
    assert "different" in response.json()["detail"]
    assert _count(WebhookLog) == 0


@pytest.mark.parametrize("zone_name", ["Ward B", None])
def test_asset_outside_the_source_zone_is_rejected(
    client: TestClient, zone_name: str | None
) -> None:
    asset_id = _pump_in_storage(client)
    _change_asset(
        "P-001", current_zone_id=_zone_id(zone_name) if zone_name else None
    )

    response = client.post(ENDPOINT, json=_body(asset_id))

    assert response.status_code == 409
    assert "source zone" in response.json()["detail"]
    assert _count(WebhookLog) == 0


@pytest.mark.parametrize(
    "field", ["source_zone_id", "destination_zone_id", "asset_id"]
)
def test_unknown_zone_or_asset_is_not_found(client: TestClient, field: str) -> None:
    body = _body(_pump_in_storage(client))
    body[field] = str(uuid4())

    response = client.post(ENDPOINT, json=body)

    assert response.status_code == 404
    assert _count(WebhookLog) == 0


def test_blank_creator_is_rejected(client: TestClient) -> None:
    response = client.post(
        ENDPOINT, json=_body(_pump_in_storage(client), created_by="   ")
    )

    assert response.status_code == 422
    assert _count(WebhookLog) == 0


@pytest.mark.parametrize("change", ["maintenance", "expired", "moved"])
def test_draft_that_no_longer_holds_cannot_be_confirmed(
    client: TestClient, change: str
) -> None:
    asset_id = _pump_in_storage(client)
    draft_id = client.post(ENDPOINT, json=_body(asset_id)).json()["id"]
    if change == "maintenance":
        _set_status(client, asset_id, "maintenance")
    elif change == "expired":
        _expire_without_sweeping(asset_id)
    else:
        _change_asset("P-001", current_zone_id=_zone_id("Ward B"))
    audits = _count(AuditLog)

    response = client.post(
        f"{ENDPOINT}/{draft_id}/confirm", json={"actor": "unit supervisor"}
    )

    assert response.status_code == 409
    with SessionLocal() as session:
        assert session.get(WebhookLog, draft_id).status == "draft"
    assert _count(AuditLog) == audits
