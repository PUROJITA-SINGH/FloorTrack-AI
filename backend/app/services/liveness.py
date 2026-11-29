"""Device liveness, derived only from the last heartbeat and the device timeout."""

from datetime import datetime
from typing import Literal

HeartbeatStatus = Literal["active", "degraded", "offline"]


def heartbeat_status(
    last_heartbeat_at: datetime | None,
    timeout_seconds: int,
    now: datetime,
) -> HeartbeatStatus:
    if last_heartbeat_at is None:
        return "offline"
    age_seconds = (now - last_heartbeat_at).total_seconds()
    if age_seconds < timeout_seconds:
        return "active"
    if age_seconds < 2 * timeout_seconds:
        return "degraded"
    return "offline"
