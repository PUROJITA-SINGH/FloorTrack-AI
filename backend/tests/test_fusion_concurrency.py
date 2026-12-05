"""Concurrent fusion runs for one asset must not fail or duplicate its state.

Regression test for the race found at gate B: a request and a background task
could both run fusion for the same asset at the same time and both try to insert
its current-state row, which raised IntegrityError. `run_fusion` now locks the
asset row until commit, so the runs queue up instead.
"""

import threading
from datetime import UTC, datetime

from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import (
    Asset,
    AssetCurrentState,
    Camera,
    CameraEvent,
    FusionDecision,
    Zone,
)
from app.services.fusion import run_fusion
from scripts.seed import seed_database

RUNS = 8


def _prepare() -> str:
    seed_database()
    with SessionLocal() as session:
        asset = session.scalars(select(Asset).where(Asset.code == "P-004")).one()
        zone = session.scalars(select(Zone).where(Zone.name == "Ward A")).one()
        camera = session.scalars(select(Camera)).first()
        assert session.scalar(
            select(func.count()).select_from(AssetCurrentState).where(
                AssetCurrentState.asset_id == asset.id
            )
        ) == 0, "the asset must start without a current-state row"
        session.add(
            CameraEvent(
                camera_id=camera.id,
                asset_id=asset.id,
                event_id="fusion-race-camera",
                timestamp=datetime.now(UTC),
                zone_id=zone.id,
                confidence=0.9,
                raw_payload={},
            )
        )
        session.commit()
        return str(asset.id)


def test_concurrent_fusion_runs_for_one_asset_all_succeed_and_leave_one_state() -> None:
    asset_id = _prepare()
    barrier = threading.Barrier(RUNS)
    results: list[str] = []
    errors: list[str] = []

    def fuse() -> None:
        try:
            with SessionLocal() as session:
                barrier.wait(timeout=10)
                results.append(run_fusion(asset_id, session)["status"])
        except Exception as error:  # surfaced in the assertions below
            errors.append(f"{type(error).__name__}: {error}"[:200])

    threads = [threading.Thread(target=fuse) for _ in range(RUNS)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert errors == []
    assert results == ["fused"] * RUNS
    with SessionLocal() as session:
        states = session.scalar(
            select(func.count()).select_from(AssetCurrentState).where(
                AssetCurrentState.asset_id == asset_id
            )
        )
        decisions = session.scalar(
            select(func.count()).select_from(FusionDecision).where(
                FusionDecision.asset_id == asset_id
            )
        )
    assert states == 1
    assert decisions == RUNS
