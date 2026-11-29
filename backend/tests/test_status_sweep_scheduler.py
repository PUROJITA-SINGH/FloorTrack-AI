"""Gate C1: the scheduled status-expiry sweep."""

import asyncio
import importlib
import threading
import time
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import config
from app.database import SessionLocal
from app.main import app
from app.models import Asset, AssetStatusHistory, AuditLog, Zone
from app.services import status_sweep
from scripts.seed import seed_database


def _confirm_in_ward(code: str) -> None:
    """Confirm availability through the real endpoint and place the asset."""
    with SessionLocal() as session:
        asset = session.scalar(select(Asset).where(Asset.code == code))
        asset.current_zone_id = session.scalar(
            select(Zone.id).where(Zone.name == "Ward A")
        )
        session.commit()
        asset_id = asset.id
    response = TestClient(app).post(
        f"/api/v1/assets/{asset_id}/operational-status",
        json={
            "status": "available",
            "source": "user",
            "actor": "unit manager",
            "reason": "checked",
        },
    )
    assert response.status_code == 200


def _close_window(code: str) -> None:
    with SessionLocal() as session:
        asset = session.scalar(select(Asset).where(Asset.code == code))
        asset.status_stale_after = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()


def _state(code: str) -> dict[str, Any]:
    """Read the database directly: API reads run their own sweep."""
    with SessionLocal() as session:
        asset = session.scalar(select(Asset).where(Asset.code == code))
        expiries = session.scalars(
            select(AssetStatusHistory).where(
                AssetStatusHistory.asset_id == asset.id,
                AssetStatusHistory.status == "status_unknown",
            )
        ).all()
        audits = session.scalars(
            select(AuditLog).where(
                AuditLog.action == "status_expired",
                AuditLog.entity_id == str(asset.id),
            )
        ).all()
        return {
            "status": asset.operational_status,
            "source": asset.status_source,
            "actor": asset.status_actor,
            "adapter": asset.status_adapter_name,
            "reason": asset.status_reason,
            "confirmed_at": asset.status_confirmed_at,
            "stale_after": asset.status_stale_after,
            "zone_id": asset.current_zone_id,
            "history": [
                (h.source, h.actor, h.adapter_name, h.reason) for h in expiries
            ],
            "audits": [(a.actor, a.details) for a in audits],
        }


def _wait_for_status(code: str, expected: str) -> None:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if _state(code)["status"] == expected:
            return
        time.sleep(0.05)
    pytest.fail(f"{code} did not become {expected}")


def _ward_usable() -> int:
    rows = TestClient(app).get("/api/v1/inventory").json()
    return next(r["usable_count"] for r in rows if r["zone_name"] == "Ward A")


def test_scheduled_sweep_expires_without_any_request_and_stops_on_shutdown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seed_database()
    _confirm_in_ward("P-001")
    _confirm_in_ward("P-002")
    monkeypatch.setattr(config, "STATUS_SWEEP_INTERVAL_SECONDS", 0.1)

    with TestClient(app):
        time.sleep(0.3)
        assert _state("P-001")["status"] == "available"
        _close_window("P-001")
        _wait_for_status("P-001", "status_unknown")

    # After shutdown nothing sweeps any more.
    _close_window("P-002")
    time.sleep(0.4)
    assert _state("P-002")["status"] == "available"


def test_expiry_drops_asset_from_usable_count_without_moving_it() -> None:
    seed_database()
    _confirm_in_ward("P-001")
    before = _state("P-001")
    assert _ward_usable() == 1

    _close_window("P-001")
    assert status_sweep.run_scheduled_sweep() == 1

    after = _state("P-001")
    assert after["status"] == "status_unknown"
    assert after["adapter"] == "status-expiry-sweep"
    assert after["zone_id"] == before["zone_id"]
    assert _ward_usable() == 0
    assert status_sweep.run_scheduled_sweep() == 0
    assert len(_state("P-001")["history"]) == 1


def test_manual_and_scheduled_sweeps_produce_identical_results() -> None:
    seed_database()
    _confirm_in_ward("P-001")
    _confirm_in_ward("P-002")

    _close_window("P-001")
    response = TestClient(app).post("/api/v1/admin/status-sweep")
    assert response.json() == {"expired_count": 1}
    _close_window("P-002")
    assert status_sweep.run_scheduled_sweep() == 1

    assert _state("P-001") == _state("P-002")


def _sweep_in_thread() -> tuple[threading.Thread, list[int]]:
    results: list[int] = []
    thread = threading.Thread(
        target=lambda: results.append(status_sweep.run_scheduled_sweep())
    )
    thread.start()
    return thread, results


def test_concurrent_sweeps_record_one_expiry() -> None:
    seed_database()
    _confirm_in_ward("P-001")
    _close_window("P-001")

    with SessionLocal() as first:
        assert status_sweep.run_status_expiry_sweep(first) == 1
        thread, results = _sweep_in_thread()
        time.sleep(0.5)  # the second sweep is now running against the same row
        first.commit()
    thread.join(timeout=10)

    assert results == [0]
    assert len(_state("P-001")["history"]) == 1
    assert len(_state("P-001")["audits"]) == 1


def test_sweep_does_not_overwrite_a_confirmation_made_at_the_same_time() -> None:
    seed_database()
    _confirm_in_ward("P-001")
    _close_window("P-001")

    with SessionLocal() as user:
        asset = user.scalar(select(Asset).where(Asset.code == "P-001"))
        asset.status_reason = "rechecked"
        asset.status_confirmed_at = datetime.now(UTC)
        asset.status_stale_after = datetime.now(UTC) + timedelta(hours=1)
        user.flush()  # row locked, not yet committed
        thread, results = _sweep_in_thread()
        time.sleep(0.5)
        user.commit()
    thread.join(timeout=10)

    assert results == [0]
    state = _state("P-001")
    assert state["status"] == "available"
    assert state["reason"] == "rechecked"
    assert state["history"] == []


def test_loop_keeps_running_after_a_failed_sweep(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[int] = []

    async def scenario() -> None:
        stop = asyncio.Event()

        def flaky_sweep() -> int:
            calls.append(len(calls))
            if len(calls) == 1:
                raise RuntimeError("database unavailable")
            return 0

        monkeypatch.setattr(status_sweep, "run_scheduled_sweep", flaky_sweep)
        task = asyncio.create_task(status_sweep.run_status_sweep_loop(0.01, stop))
        deadline = time.monotonic() + 5
        while len(calls) < 3 and time.monotonic() < deadline:
            await asyncio.sleep(0.01)
        stop.set()
        await asyncio.wait_for(task, timeout=5)

    asyncio.run(scenario())
    assert len(calls) >= 3


@pytest.mark.parametrize("value", ["0", "-5", "nan"])
def test_invalid_sweep_interval_is_rejected(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("STATUS_SWEEP_INTERVAL_SECONDS", value)
    with pytest.raises(ValueError, match="STATUS_SWEEP_INTERVAL_SECONDS"):
        importlib.reload(config)
    monkeypatch.delenv("STATUS_SWEEP_INTERVAL_SECONDS")
    importlib.reload(config)
