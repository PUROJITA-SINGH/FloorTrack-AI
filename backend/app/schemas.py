"""What each operation returns, for the OpenAPI document and response checks.

A model refuses fields it does not declare, so a handler that gains a field
fails loudly instead of having it silently removed from the response.

Fields typed as free-form dictionaries are evidence stored as JSON, whose keys
depend on what the sensors sent.
"""

from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

OperationalStatus = Literal["available", "in_use", "maintenance", "status_unknown"]
ConfidenceBand = Literal["high", "medium", "low", "stale"]
DecisionStatus = Literal["confirmed", "sensor_disagreement", "stale", "unknown"]
MockChannel = Literal["slack", "teams"]
# Stored coordinates keep their original form: 0 stays 0, not 0.0.
Polygon = list[list[int | float]]


class ResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# Floor, topology and inventory


class ZoneSummary(ResponseModel):
    id: UUID
    name: str
    zone_type: str
    polygon_json: Polygon
    floor_id: UUID


class TopologyAsset(ResponseModel):
    id: UUID
    code: str
    serial_number: str | None
    qr_code: str | None
    tags: list[str]
    operational_status: OperationalStatus
    status_stale_after: datetime | None


class TopologyZone(ResponseModel):
    id: UUID
    name: str
    polygon_json: Polygon


class TopologyCamera(ResponseModel):
    id: UUID
    name: str
    heartbeat_timeout_s: int


class TopologyGateway(ResponseModel):
    id: UUID
    name: str
    x: float
    y: float
    heartbeat_timeout_s: int


class SimulatorTopology(ResponseModel):
    assets: list[TopologyAsset]
    zones: list[TopologyZone]
    cameras: list[TopologyCamera]
    gateways: list[TopologyGateway]


class InventoryRow(ResponseModel):
    zone_name: str
    asset_type_name: str
    usable_count: int
    available_count: int
    in_use_count: int
    maintenance_count: int
    status_unknown_count: int
    par_count: int
    status: Literal["ok", "deficit"]
    deficit_count: int
    surplus_count: int


class TransferRecommendation(ResponseModel):
    source_zone: str
    destination_zone: str
    asset_id: UUID
    asset_code: str
    asset_type: str
    status: Literal["draft"]
    requires_human_confirmation: Literal[True]
    reason: str


class TransferDraft(ResponseModel):
    id: UUID
    status: Literal["draft"]
    requires_human_confirmation: Literal[True]


class ConfirmedDraft(ResponseModel):
    id: UUID
    status: Literal["confirmed"]
    confirmed_by: str


# Assets


class EvidenceLink(ResponseModel):
    source: str
    event_id: str
    href: str


class FusionDetail(ResponseModel):
    camera_zone: str | None
    ble_zone: str | None
    gateway_count: int | None
    ble_quality: float | None
    reason: str | None
    confidence_breakdown: dict[str, Any] | None
    evidence_links: list[EvidenceLink]
    rssi_spread: float | None
    calibration: dict[str, Any] | None


class AssetSummary(ResponseModel):
    id: UUID
    code: str
    serial_number: str | None
    qr_code: str | None
    asset_type: str | None
    asset_type_name: str | None
    asset_type_id: UUID
    floor_id: UUID
    zone: str | None
    zone_id: UUID | None
    current_zone_id: UUID | None
    confidence_band: ConfidenceBand | None
    confidence: float | None
    decision_status: DecisionStatus | None
    confidence_breakdown: dict[str, Any] | None
    camera_zone_id: UUID | None
    ble_zone_id: UUID | None
    camera_zone: str | None
    ble_zone: str | None
    decision_reason: str | None
    disagreement_reason: str | None
    camera_coverage: float | None
    camera_last_seen: datetime | None
    fusion_detail: FusionDetail
    freshness: float | None = Field(
        description="Seconds since the last fusion run for this asset."
    )
    operational_status: OperationalStatus
    status_source: str | None
    status_actor: str | None
    status_reason: str | None
    status_confirmed_at: datetime | None
    status_stale_after: datetime | None
    last_fusion_at: datetime | None
    created_at: datetime
    updated_at: datetime


class MovementEntry(ResponseModel):
    timestamp: datetime
    from_zone: str | None
    to_zone: str | None
    confidence_band: ConfidenceBand | None
    decision_status: DecisionStatus | None
    reason: str | None
    evidence_links: list[EvidenceLink]


class OperationalStatusResult(ResponseModel):
    status: OperationalStatus
    source: Literal["user", "workflow_adapter"]
    confirmed_at: datetime | None
    stale_after: datetime | None


class StatusSweepResult(ResponseModel):
    expired_count: int


# Fusion and events


class FusionOutcome(ResponseModel):
    """A fusion result as returned with an ingested event."""

    asset_id: UUID
    decision_status: DecisionStatus | None
    confidence_band: ConfidenceBand | None
    zone_id: str | None
    reason: str | None
    review_state: Literal["needs_review"] | None
    review_alert_id: UUID | None
    camera_zone_id: str | None
    ble_zone_id: str | None
    evidence_links: list[EvidenceLink]
    gateway_count: int | None
    rssi_spread: float | None
    calibration: dict[str, Any] | None


class CameraSilentOutcome(FusionOutcome):
    """No usable evidence: the asset's state was left unchanged."""

    status: Literal["camera_silent"]
    state_changed: Literal[False]
    coverage: float
    camera_last_seen: str | None = Field(description="ISO 8601 timestamp.")


class FusedRunOutcome(FusionOutcome):
    status: Literal["fused"]


class FusionRunResult(ResponseModel):
    processed: int
    results: list[CameraSilentOutcome | FusedRunOutcome]


class DuplicateEvent(ResponseModel):
    status: Literal["duplicate"]
    event_id: str


class BleEventAccepted(ResponseModel):
    status: Literal["accepted"]
    event_id: str
    readings_count: int
    # Present only when the request asked for fusion.
    fusion_results: list[CameraSilentOutcome | FusionOutcome] = Field(
        default_factory=list
    )


class CameraEventAccepted(ResponseModel):
    status: Literal["accepted"]
    event_id: str
    detections_count: int
    # Present only when the request asked for fusion.
    fusion_results: list[CameraSilentOutcome | FusionOutcome] = Field(
        default_factory=list
    )


class IngestAndFuseResult(ResponseModel):
    camera_accepted: int
    ble_accepted: int
    fusion_results: list[CameraSilentOutcome | FusionOutcome]


class DemandEventAccepted(ResponseModel):
    status: Literal["accepted"]
    zone_id: UUID
    asset_type_id: UUID
    demand_count: int
    event_date: date


class BleEvidence(ResponseModel):
    event_id: str
    source: Literal["ble"]
    asset_id: UUID | None
    timestamp: datetime
    readings: list[dict[str, Any]]
    unknown_asset: bool


class CameraEvidence(ResponseModel):
    event_id: str
    source: Literal["camera"]
    asset_id: UUID | None
    timestamp: datetime
    detections: list[dict[str, Any]]
    unknown_asset: bool


EventEvidence = Annotated[BleEvidence | CameraEvidence, Field(discriminator="source")]


# Alerts and integrations


class AlertSummary(ResponseModel):
    id: UUID
    alert_type: str
    zone_id: UUID
    zone_name: str
    asset_type_id: UUID
    asset_id: UUID | None
    asset_type_name: str
    count: int
    par_count: int
    severity: str
    title: str
    message: str
    status: str
    created_at: datetime
    acknowledged_at: datetime | None
    acknowledged_by: str | None


class AlertsReconciled(ResponseModel):
    status: Literal["reconciled"]


class AlertCreated(ResponseModel):
    id: UUID
    alert_type: str
    title: str
    message: str
    status: Literal["open"]


class AlertConfirmed(ResponseModel):
    id: UUID
    status: Literal["confirmed"]
    confirmed_by: str
    channel: MockChannel
    dispatched_to_mock_webhook: bool


class AlertAcknowledged(ResponseModel):
    id: UUID
    status: Literal["acknowledged"]
    acknowledged_at: datetime
    acknowledged_by: str


class AlertDismissed(ResponseModel):
    id: UUID
    status: Literal["dismissed"]


class MockWebhookReceipt(ResponseModel):
    id: UUID
    channel: MockChannel
    status: Literal["received"]


class WorkOrderContent(ResponseModel):
    asset_id: UUID
    asset_code: str
    reason: str
    created_by: str


class WorkOrderDraft(ResponseModel):
    id: UUID
    status: Literal["draft"]
    requires_human_confirmation: Literal[True]
    dispatched: Literal[False]
    payload: WorkOrderContent
