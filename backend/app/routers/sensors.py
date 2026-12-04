from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Camera, Gateway, SensorHeartbeat
from app.schemas import ResponseModel
from app.services.liveness import HeartbeatStatus, heartbeat_status

router = APIRouter(tags=["sensors"])


class HeartbeatPayload(BaseModel):
    timestamp: datetime


class HeartbeatResponse(ResponseModel):
    status: HeartbeatStatus
    last_heartbeat_at: datetime


class SensorHealth(ResponseModel):
    id: UUID
    type: Literal["camera", "gateway"]
    name: str
    # Liveness: from heartbeats only.
    heartbeat_status: HeartbeatStatus
    last_heartbeat_at: datetime | None
    heartbeat_timeout_s: int
    # Detection coverage: from sensor events only. Never implies liveness.
    last_detection_at: datetime | None
    coverage_zone_ids: list[str]


class SensorListResponse(ResponseModel):
    sensors: list[SensorHealth]


def _sensor_health(sensor: Camera | Gateway, now: datetime) -> SensorHealth:
    is_camera = isinstance(sensor, Camera)
    zones = sensor.coverage_zone_ids if is_camera else []
    return SensorHealth(
        id=sensor.id,
        type="camera" if is_camera else "gateway",
        name=sensor.name,
        heartbeat_status=heartbeat_status(
            sensor.last_heartbeat_at, sensor.heartbeat_timeout_s, now
        ),
        last_heartbeat_at=sensor.last_heartbeat_at,
        heartbeat_timeout_s=sensor.heartbeat_timeout_s,
        last_detection_at=sensor.last_seen_at,
        coverage_zone_ids=[str(zone_id) for zone_id in zones or []],
    )


@router.get("/sensors")
def list_sensors(db: Session = Depends(get_db)) -> SensorListResponse:
    # Computed at read time: a device that stops sending must not stay "active".
    now = datetime.now(UTC)
    sensors: list[Camera | Gateway] = [
        *db.scalars(select(Camera).order_by(Camera.name)),
        *db.scalars(select(Gateway).order_by(Gateway.name)),
    ]
    return SensorListResponse(
        sensors=[_sensor_health(sensor, now) for sensor in sensors]
    )


@router.post("/sensors/{sensor_id}/heartbeat")
def receive_heartbeat(
    sensor_id: str,
    payload: HeartbeatPayload,
    db: Session = Depends(get_db),
) -> HeartbeatResponse:
    try:
        sensor_uuid = UUID(sensor_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Sensor not found") from error

    sensor = db.get(Camera, sensor_uuid)
    if sensor is None:
        sensor = db.get(Gateway, sensor_uuid)
    if sensor is None:
        raise HTTPException(status_code=404, detail="Sensor not found")

    heartbeat_at = payload.timestamp
    if heartbeat_at.tzinfo is None:
        heartbeat_at = heartbeat_at.replace(tzinfo=UTC)

    # A delayed heartbeat is recorded but must not move liveness backwards.
    latest = heartbeat_at
    if sensor.last_heartbeat_at is not None:
        latest = max(sensor.last_heartbeat_at, heartbeat_at)
    sensor_status = heartbeat_status(
        latest, sensor.heartbeat_timeout_s, datetime.now(UTC)
    )

    sensor.last_heartbeat_at = latest
    sensor.status = sensor_status
    db.add(
        SensorHeartbeat(
            sensor_type="camera" if isinstance(sensor, Camera) else "gateway",
            sensor_id=str(sensor.id),
            timestamp=heartbeat_at,
        )
    )
    db.commit()

    return HeartbeatResponse(status=sensor_status, last_heartbeat_at=latest)
