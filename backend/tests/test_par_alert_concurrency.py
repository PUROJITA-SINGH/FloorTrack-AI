"""Concurrent reads must not fail while creating the same PAR deficit alert."""

import threading
import time

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import SessionLocal
from app.main import app
from app.models import Alert, ParLevel
from scripts.seed import seed_database


def _par_alerts() -> list[Alert]:
    with SessionLocal() as session:
        return list(
            session.scalars(select(Alert).where(Alert.alert_type == "par_deficit"))
        )


def test_inventory_read_survives_an_alert_created_at_the_same_time() -> None:
    seed_database()
    assert _par_alerts() == []
    responses: list[int] = []
    errors: list[str] = []

    def read_inventory() -> None:
        try:
            responses.append(TestClient(app).get("/api/v1/inventory").status_code)
        except Exception as error:  # surfaced in the assertion below
            errors.append(type(error).__name__)

    with SessionLocal() as other:
        par = other.scalars(select(ParLevel)).first()
        other.add(
            Alert(
                alert_type="par_deficit",
                zone_id=par.zone_id,
                asset_type_id=par.asset_type_id,
                count=0,
                par_count=par.par_count,
                severity="high",
                title="PAR deficit",
                message="Created by a concurrent request.",
                status="open",
            )
        )
        other.flush()  # inserted but not yet visible to the other connection
        thread = threading.Thread(target=read_inventory)
        thread.start()
        time.sleep(0.5)
        other.commit()
    thread.join(timeout=10)

    assert errors == []
    assert responses == [200]
    alerts = _par_alerts()
    pairs = [(a.zone_id, a.asset_type_id) for a in alerts]
    with SessionLocal() as session:
        deficit_pairs = len(session.scalars(select(ParLevel)).all())
    # One alert per deficit pair: the others were still created, none twice.
    assert len(pairs) == len(set(pairs)) == deficit_pairs
