import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Asset, AssetStatusHistory, AuditLog

logger = logging.getLogger(__name__)


def run_status_expiry_sweep(session: Session) -> int:
    now = datetime.now(UTC)
    # Row locks make concurrent sweeps and status writes safe: a second sweep
    # waits, re-checks the row, and skips it if it is no longer expired.
    expired_assets = session.scalars(
        select(Asset)
        .where(
            Asset.status_stale_after.is_not(None),
            Asset.status_stale_after < now,
            Asset.operational_status != "status_unknown",
        )
        .order_by(Asset.id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    ).all()
    for asset in expired_assets:
        previous_status = asset.operational_status
        asset.operational_status = "status_unknown"
        asset.status_stale_after = None
        asset.status_source = "workflow_adapter"
        asset.status_actor = "status-expiry-sweep"
        asset.status_adapter_name = "status-expiry-sweep"
        asset.status_reason = "confirmation window elapsed"
        asset.status_confirmed_at = None
        session.add(
            AssetStatusHistory(
                asset_id=asset.id,
                status="status_unknown",
                source="workflow_adapter",
                actor="status-expiry-sweep",
                reason="confirmation window elapsed",
                adapter_name="status-expiry-sweep",
            )
        )
        session.add(
            AuditLog(
                action="status_expired",
                entity_type="asset",
                entity_id=str(asset.id),
                actor="status-expiry-sweep",
                details={
                    "previous_status": previous_status,
                    "new_status": "status_unknown",
                    "reason": "confirmation window elapsed",
                },
            )
        )
    session.flush()
    return len(expired_assets)


def run_scheduled_sweep() -> int:
    """Run one sweep in its own session and commit it."""
    with SessionLocal() as session:
        expired = run_status_expiry_sweep(session)
        session.commit()
    return expired


async def run_status_sweep_loop(interval_seconds: float, stop: asyncio.Event) -> None:
    """Sweep at startup and then every interval until `stop` is set.

    A sweep already in progress finishes before the loop returns.
    """
    while not stop.is_set():
        try:
            await asyncio.to_thread(run_scheduled_sweep)
        except Exception:
            # For example a brief database outage; try again next interval.
            logger.exception("Scheduled status-expiry sweep failed")
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval_seconds)
        except TimeoutError:
            pass
