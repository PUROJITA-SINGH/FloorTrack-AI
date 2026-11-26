from datetime import UTC, datetime
from typing import Any, TypedDict

from app.services.localization import BLE_QUALITY_WEIGHTS

CONFLICT_PENALTY = 0.1
STALE_PENALTY = 0.2
ALIGNMENT_WINDOW_SECONDS = 30 * 60


class ConfidenceBreakdown(TypedDict):
    ble_quality: float
    camera_confidence: float
    identity_confidence: float
    temporal_alignment: float
    zone_consistency: float
    freshness: float
    conflict_penalty: float
    stale_penalty: float
    gateway_count_score: float
    rssi_spread_score: float
    freshness_score: float
    capability_score: float
    gateway_count: int
    rssi_spread: float
    evidence_ids: dict[str, list[str]]
    explanation: str


class ConfidenceResult(TypedDict):
    confidence: float
    confidence_band: str
    decision_status: str
    confidence_breakdown: ConfidenceBreakdown
    reason: str


def _timestamp(value: datetime | str) -> datetime:
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _band_for_score(score: float) -> str:
    if score >= 0.80:
        return "high"
    if score >= 0.55:
        return "medium"
    if score >= 0.30:
        return "low"
    return "stale"


def _score_ble_quality(events: list[dict[str, Any]]) -> tuple[float, dict[str, float]]:
    if not events:
        terms = {
            "gateway_count_score": 0.0,
            "rssi_spread_score": 0.0,
            "freshness_score": 0.0,
            "capability_score": 0.0,
        }
        return 0.0, terms

    latest = events[0]
    terms = latest.get("ble_quality_breakdown")
    if terms is None:
        terms = {
            "gateway_count_score": 0.0,
            "rssi_spread_score": 0.0,
            "freshness_score": 0.0,
            "capability_score": 0.0,
        }
    normalized_terms = {
        key: min(1.0, max(0.0, float(terms.get(key, 0.0))))
        for key in BLE_QUALITY_WEIGHTS
    }
    score = sum(
        weight * normalized_terms[key]
        for key, weight in BLE_QUALITY_WEIGHTS.items()
    )
    return score, normalized_terms


def _temporal_alignment(
    camera_events: list[dict[str, Any]],
    ble_events: list[dict[str, Any]],
) -> float:
    camera_times = [
        _timestamp(event["timestamp"])
        for event in camera_events
        if event.get("timestamp") is not None
    ]
    ble_times = [
        _timestamp(event["timestamp"])
        for event in ble_events
        if event.get("timestamp") is not None
    ]
    if not camera_times or not ble_times:
        return 0.0
    closest_delta = min(
        abs((camera_time - ble_time).total_seconds())
        for camera_time in camera_times
        for ble_time in ble_times
    )
    return max(0.0, 1.0 - closest_delta / ALIGNMENT_WINDOW_SECONDS)


def compute_confidence(evidence: dict[str, Any]) -> ConfidenceResult:
    """Combine sensor evidence into a deterministic, uncalibrated score."""
    camera_events = evidence.get("camera_events", [])
    ble_events = evidence.get("ble_events", [])
    zones = evidence.get("zones", {})

    camera_confidence = max(
        (float(event["confidence"]) for event in camera_events),
        default=0.0,
    )
    ble_quality, ble_terms = _score_ble_quality(ble_events)

    camera_zone = camera_events[-1].get("zone_id") if camera_events else None
    ble_zone = ble_events[0].get("zone_id") if ble_events else None
    zone_consistency = 0.0
    if camera_zone is not None and ble_zone is not None:
        if camera_zone == ble_zone:
            zone_consistency = 1.0
        elif ble_zone in zones.get(camera_zone, {}).get("adjacent_zone_ids", []):
            zone_consistency = 0.5
        elif camera_zone in zones.get(ble_zone, {}).get("adjacent_zone_ids", []):
            zone_consistency = 0.5

    has_camera = bool(camera_events)
    has_ble = bool(ble_events)
    evaluated_at = _timestamp(evidence.get("evaluated_at", datetime.now(UTC)))
    timestamps = [
        _timestamp(event["timestamp"])
        for event in [*camera_events, *ble_events]
        if event.get("timestamp") is not None
    ]
    ages_seconds = [
        max(0.0, (evaluated_at - timestamp).total_seconds())
        for timestamp in timestamps
    ]
    if ages_seconds:
        max_age_seconds = max(ages_seconds)
        if max_age_seconds < 5 * 60:
            freshness = 1.0
        else:
            freshness = max(
                0.0,
                (30 * 60 - max_age_seconds) / (25 * 60),
            )
    else:
        freshness = 0.0

    identity_confidence = float(
        evidence.get("identity_confidence", 1.0 if evidence.get("asset_id") else 0.0)
    )
    identity_confidence = min(1.0, max(0.0, identity_confidence))
    temporal_alignment = _temporal_alignment(camera_events, ble_events)
    non_adjacent_conflict = (
        has_camera
        and has_ble
        and camera_zone is not None
        and ble_zone is not None
        and zone_consistency == 0.0
        and camera_zone != ble_zone
    )
    conflict_penalty = CONFLICT_PENALTY if non_adjacent_conflict else 0.0
    stale_penalty = (
        STALE_PENALTY if any(age > 15 * 60 for age in ages_seconds) else 0.0
    )

    score = (
        0.35 * ble_quality
        + 0.30 * camera_confidence
        + 0.15 * identity_confidence
        + 0.10 * temporal_alignment
        + 0.10 * zone_consistency
        - conflict_penalty
        - stale_penalty
    )
    score = round(min(1.0, max(0.0, score)), 4)

    confidence_band = _band_for_score(score)
    if has_camera != has_ble and confidence_band == "high":
        confidence_band = "medium"

    if non_adjacent_conflict:
        decision_status = "sensor_disagreement"
        reason = (
            f"Sensor disagreement: camera reports {camera_zone}, BLE reports "
            f"{ble_zone} (confidence {score:.2f}, {confidence_band} band)"
        )
    elif stale_penalty > 0 and score < 0.30:
        decision_status = "stale"
        reason = f"Evidence is stale (confidence {score:.2f}, stale band)"
    elif has_camera and has_ble and camera_zone == ble_zone and camera_zone is not None:
        decision_status = "confirmed"
        reason = (
            f"Camera and BLE agree on {camera_zone} "
            f"(confidence {score:.2f}, {confidence_band} band)"
        )
    elif has_camera or has_ble:
        modality = "Camera" if has_camera else "BLE"
        reason = f"{modality} evidence available ({confidence_band} band)"
        decision_status = "confirmed"
    else:
        decision_status = "unknown"
        reason = "No sensor evidence available"

    evidence_ids = {
        "camera": [
            str(event["event_id"])
            for event in camera_events
            if event.get("event_id") is not None
        ],
        "ble": [
            str(event["event_id"])
            for event in ble_events
            if event.get("event_id") is not None
        ],
    }
    latest_ble = ble_events[0] if ble_events else {}
    breakdown: ConfidenceBreakdown = {
        "ble_quality": round(ble_quality, 4),
        "camera_confidence": round(camera_confidence, 4),
        "identity_confidence": round(identity_confidence, 4),
        "temporal_alignment": round(temporal_alignment, 4),
        "zone_consistency": round(zone_consistency, 4),
        "freshness": round(freshness, 4),
        "conflict_penalty": round(conflict_penalty, 4),
        "stale_penalty": round(stale_penalty, 4),
        **{
            key: round(value, 4)
            for key, value in ble_terms.items()
        },
        "gateway_count": int(latest_ble.get("gateway_count", 0)),
        "rssi_spread": round(float(latest_ble.get("rssi_spread", 0.0)), 4),
        "evidence_ids": evidence_ids,
        "explanation": reason,
    }
    return {
        "confidence": score,
        "confidence_band": confidence_band,
        "decision_status": decision_status,
        "confidence_breakdown": breakdown,
        "reason": reason,
    }
