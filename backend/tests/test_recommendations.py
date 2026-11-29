"""Gate C5: neutral surplus, deficit and recommended transfer drafts."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import SessionLocal
from app.main import app
from app.models import Asset, AssetType, ParLevel, Zone
from scripts.seed import seed_database

PUMP = "Infusion Pump"


@pytest.fixture
def client() -> TestClient:
    seed_database()  # PAR: Ward A 10, Ward B 8, Storage 5
    return TestClient(app)


def _codes(first: int, last: int) -> list[str]:
    return [f"P-{number:03d}" for number in range(first, last + 1)]


def _place(zone_name: str, codes: list[str]) -> None:
    with SessionLocal() as session:
        zone_id = session.scalar(select(Zone.id).where(Zone.name == zone_name))
        for code in codes:
            asset = session.scalar(select(Asset).where(Asset.code == code))
            asset.current_zone_id = zone_id
        session.commit()


def _confirm(client: TestClient, codes: list[str], status: str = "available") -> None:
    ids = {a["code"]: a["id"] for a in client.get("/api/v1/assets").json()}
    for code in codes:
        response = client.post(
            f"/api/v1/assets/{ids[code]}/operational-status",
            json={
                "status": status,
                "source": "user",
                "actor": "unit manager",
                "reason": "checked",
            },
        )
        assert response.status_code == 200


def _rows(client: TestClient) -> dict[tuple[str, str], dict[str, Any]]:
    response = client.get("/api/v1/inventory")
    assert response.status_code == 200
    return {(r["zone_name"], r["asset_type_name"]): r for r in response.json()}


def _recommendations(client: TestClient) -> list[dict[str, Any]]:
    response = client.get("/api/v1/inventory/recommendations")
    assert response.status_code == 200
    return response.json()


def _snapshot() -> list[tuple[Any, ...]]:
    with SessionLocal() as session:
        return [
            (a.code, a.current_zone_id, a.operational_status, a.status_confirmed_at)
            for a in session.scalars(select(Asset).order_by(Asset.code))
        ]


def test_inventory_reports_surplus_and_deficit(client: TestClient) -> None:
    _place("Storage", _codes(1, 8))
    _confirm(client, _codes(1, 7))

    rows = _rows(client)

    storage = rows[("Storage", PUMP)]
    assert (storage["surplus_count"], storage["deficit_count"]) == (2, 0)
    ward = rows[("Ward A", PUMP)]
    assert (ward["surplus_count"], ward["deficit_count"]) == (0, 10)


def test_recommends_every_unit_of_a_surplus_and_no_more(client: TestClient) -> None:
    _place("Storage", _codes(1, 8))
    _confirm(client, _codes(1, 8))  # three more than Storage PAR

    transfers = _recommendations(client)

    assert [t["asset_code"] for t in transfers] == _codes(1, 3)
    for transfer in transfers:
        assert transfer["source_zone"] == "Storage"
        assert transfer["destination_zone"] == "Ward A"
        assert transfer["status"] == "draft"
        assert transfer["requires_human_confirmation"] is True


def test_surplus_is_shared_without_overfilling_a_destination(
    client: TestClient,
) -> None:
    _place("Storage", _codes(1, 9))
    _confirm(client, _codes(1, 9))  # surplus 4
    _place("Ward A", [*_codes(10, 12), "P-042"])
    _confirm(client, [*_codes(10, 12), "P-042"])
    with SessionLocal() as session:
        ward_a = session.scalar(select(Zone.id).where(Zone.name == "Ward A"))
        session.scalar(
            select(ParLevel).where(ParLevel.zone_id == ward_a)
        ).par_count = 6  # deficit 2
        session.commit()

    transfers = _recommendations(client)

    destinations = [t["destination_zone"] for t in transfers]
    assert destinations == ["Ward A", "Ward A", "Ward B", "Ward B"]
    assert len({t["asset_id"] for t in transfers}) == 4


@pytest.mark.parametrize("excluded", ["status_unknown", "expired", "in_use", "maintenance"])
def test_assets_that_are_not_usable_never_count_toward_surplus(
    client: TestClient, excluded: str
) -> None:
    _place("Storage", _codes(1, 12))
    _confirm(client, _codes(1, 5))  # exactly at PAR
    extra = _codes(6, 12)
    if excluded == "expired":
        _confirm(client, extra)
        with SessionLocal() as session:
            for asset in session.scalars(select(Asset).where(Asset.code.in_(extra))):
                asset.status_stale_after = datetime.now(UTC) - timedelta(seconds=1)
            session.commit()
    elif excluded != "status_unknown":
        _confirm(client, extra, excluded)

    storage = _rows(client)[("Storage", PUMP)]

    assert (storage["usable_count"], storage["surplus_count"]) == (5, 0)
    assert _recommendations(client) == []


def test_surplus_of_one_asset_type_is_not_offered_for_another(
    client: TestClient,
) -> None:
    with SessionLocal() as session:
        monitor = AssetType(name="Monitor")  # sorts after Infusion Pump
        session.add(monitor)
        session.flush()
        for name in ("Storage", "Ward B"):
            zone_id = session.scalar(select(Zone.id).where(Zone.name == name))
            session.add(
                ParLevel(zone_id=zone_id, asset_type_id=monitor.id, par_count=1)
            )
        session.commit()
    _place("Storage", _codes(1, 7))
    _confirm(client, _codes(1, 7))  # pump surplus 2, no monitor stock at all

    transfers = _recommendations(client)

    assert [t["asset_type"] for t in transfers] == [PUMP, PUMP]


def test_reading_recommendations_changes_no_asset(client: TestClient) -> None:
    _place("Storage", _codes(1, 8))
    _confirm(client, _codes(1, 8))
    before = _snapshot()

    assert _recommendations(client)
    _recommendations(client)

    assert _snapshot() == before


def test_confirming_a_draft_moves_nothing(client: TestClient) -> None:
    _place("Storage", _codes(1, 6))
    _confirm(client, _codes(1, 6))
    transfer = _recommendations(client)[0]
    zones = {z["name"]: z["id"] for z in client.get("/api/v1/zones").json()}
    before = _snapshot()

    draft = client.post(
        "/api/v1/inventory/redistributions",
        json={
            "source_zone_id": zones[transfer["source_zone"]],
            "destination_zone_id": zones[transfer["destination_zone"]],
            "asset_id": transfer["asset_id"],
            "created_by": "unit supervisor",
        },
    )
    assert draft.json()["status"] == "draft"
    confirmed = client.post(
        f"/api/v1/inventory/redistributions/{draft.json()['id']}/confirm",
        json={"actor": "unit supervisor"},
    )

    assert confirmed.json()["status"] == "confirmed"
    assert _snapshot() == before


def test_api_text_uses_neutral_vocabulary(client: TestClient) -> None:
    _place("Storage", _codes(1, 8))
    _confirm(client, _codes(1, 8))

    text = json.dumps(
        [
            list(_rows(client).values()),
            _recommendations(client),
            client.get("/api/v1/alerts").json(),
        ]
    ).casefold()

    assert "surplus" in text and "deficit" in text
    for term in ("hoard", "neglig", "theft", "stolen", "lazy"):
        assert term not in text


def _alerts(client: TestClient, status: str) -> dict[str, dict[str, Any]]:
    response = client.get("/api/v1/alerts", params={"status": status})
    return {alert["zone_name"]: alert for alert in response.json()}


def test_open_deficit_alerts_follow_the_current_usable_count(
    client: TestClient,
) -> None:
    _place("Storage", _codes(1, 6))
    _place("Ward A", _codes(7, 8))
    _rows(client)  # raises alerts while nothing is confirmed
    before = _alerts(client, "open")

    _confirm(client, _codes(1, 8))
    _rows(client)
    after = _alerts(client, "open")

    assert "Storage" in before and "Storage" not in after  # surplus: resolved
    ward = after["Ward A"]
    assert ward["id"] == before["Ward A"]["id"]
    assert (ward["count"], ward["par_count"], ward["severity"]) == (2, 10, "medium")
    assert ward["message"] == (
        "Usable count (2) is below PAR (10). 8 additional units recommended."
    )


def test_acknowledged_alert_keeps_the_figures_that_were_acknowledged(
    client: TestClient,
) -> None:
    _place("Ward A", _codes(1, 2))
    _rows(client)
    alert = _alerts(client, "open")["Ward A"]
    client.post(
        f"/api/v1/alerts/{alert['id']}/acknowledge", json={"actor": "demo_admin"}
    ).raise_for_status()

    _confirm(client, _codes(1, 2))
    _rows(client)

    acknowledged = _alerts(client, "acknowledged")["Ward A"]
    assert acknowledged["message"] == alert["message"]
    assert "Ward A" not in _alerts(client, "open")
