from datetime import UTC, datetime, timedelta

import pytest

from app.services import confidence as confidence_module
from app.services.confidence import compute_confidence


def _evidence(
    *,
    camera_confidence: float = 0.8,
    ble_components: float = 0.8,
    camera_zone: str | None = "ward-a",
    ble_zone: str | None = "ward-a",
    evaluated_at: datetime | None = None,
    timestamp: datetime | None = None,
) -> dict[str, object]:
    at = evaluated_at or datetime(2026, 1, 1, tzinfo=UTC)
    event_time = timestamp or at
    return {
        "camera_events": [
            {
                "zone_id": camera_zone,
                "confidence": camera_confidence,
                "timestamp": event_time,
                "event_id": "camera-event-1",
            }
        ],
        "ble_events": [
            {
                "zone_id": ble_zone,
                "ble_quality_breakdown": {
                    "gateway_count_score": ble_components,
                    "rssi_spread_score": ble_components,
                    "freshness_score": ble_components,
                    "capability_score": ble_components,
                },
                "timestamp": event_time,
                "gateway_count": 4,
                "rssi_spread": 20,
                "event_id": "ble-event-1",
            }
        ],
        "asset_id": "asset-1",
        "zones": {},
        "evaluated_at": at,
    }


def test_agreeing_camera_and_ble_use_trd_weights() -> None:
    result = compute_confidence(_evidence())

    assert result["decision_status"] == "confirmed"
    assert result["confidence"] == 0.87
    assert result["confidence_band"] == "high"
    assert result["confidence_breakdown"]["ble_quality"] == 0.8
    assert result["confidence_breakdown"]["zone_consistency"] == 1.0
    assert result["confidence_breakdown"]["evidence_ids"] == {
        "camera": ["camera-event-1"],
        "ble": ["ble-event-1"],
    }
    assert result["confidence_breakdown"]["explanation"] == result["reason"]


def test_adjacent_zones_receive_partial_agreement() -> None:
    evidence = _evidence(ble_zone="corridor")
    evidence["zones"] = {"ward-a": {"adjacent_zone_ids": ["corridor"]}}
    result = compute_confidence(evidence)

    assert result["confidence_breakdown"]["zone_consistency"] == 0.5
    assert result["decision_status"] == "confirmed"


def test_high_score_non_adjacent_conflict_keeps_high_band() -> None:
    result = compute_confidence(
        _evidence(
            camera_confidence=1.0,
            ble_components=1.0,
            ble_zone="ward-b",
        )
    )

    assert result["decision_status"] == "sensor_disagreement"
    assert result["confidence"] == 0.8
    assert result["confidence_band"] == "high"
    assert result["confidence_breakdown"]["conflict_penalty"] == 0.1


def test_low_score_non_adjacent_conflict_still_disagrees() -> None:
    result = compute_confidence(
        _evidence(
            camera_confidence=0.1,
            ble_components=0.1,
            ble_zone="ward-b",
        )
    )

    assert result["decision_status"] == "sensor_disagreement"
    assert result["confidence"] == 0.215
    assert result["confidence_band"] == "stale"


def test_single_modality_cannot_receive_high_band() -> None:
    evidence = _evidence(camera_confidence=1.0, ble_components=1.0)
    evidence["ble_events"] = []

    result = compute_confidence(evidence)

    assert result["confidence_band"] != "high"


@pytest.mark.parametrize("missing", ["ble_events", "camera_events"])
def test_perfect_single_modality_evidence_stays_below_the_high_cut_off(
    missing: str,
) -> None:
    evidence = _evidence(camera_confidence=1.0, ble_components=1.0)
    evidence[missing] = []

    result = compute_confidence(evidence)

    # Without the other modality the weights cap the score at 0.70 (BLE only)
    # or 0.65 (camera only), so no single-modality estimate reaches 0.80.
    assert result["confidence"] <= 0.70
    assert result["confidence_band"] in {"medium", "low"}


@pytest.mark.parametrize("missing", ["ble_events", "camera_events"])
def test_single_modality_cap_holds_even_if_the_score_would_be_high(
    monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    # The cap is a second line of defence: it must still apply if the weights
    # or cut-offs are ever changed so that one modality alone could score high.
    monkeypatch.setattr(confidence_module, "_band_for_score", lambda score: "high")
    evidence = _evidence(camera_confidence=1.0, ble_components=1.0)
    evidence[missing] = []

    result = compute_confidence(evidence)

    assert result["confidence_band"] == "medium"


def test_two_modalities_can_still_receive_the_high_band() -> None:
    result = compute_confidence(_evidence(camera_confidence=1.0, ble_components=1.0))

    assert result["confidence_band"] == "high"


def test_stale_evidence_penalty_and_decision() -> None:
    now = datetime(2026, 1, 1, tzinfo=UTC)
    old_timestamp = now - timedelta(minutes=40)
    result = compute_confidence(
        {
            "camera_events": [
                {"zone_id": "ward-a", "confidence": 0.1, "timestamp": old_timestamp}
            ],
            "ble_events": [],
            "zones": {},
            "evaluated_at": now,
        }
    )

    assert result["confidence_breakdown"]["freshness"] == 0.0
    assert result["confidence_breakdown"]["stale_penalty"] == 0.2
    assert result["decision_status"] == "stale"
    assert result["confidence_band"] == "stale"


def test_absent_evidence_is_unknown_with_zero_score() -> None:
    result = compute_confidence({"camera_events": [], "ble_events": [], "zones": {}})
    assert result["confidence"] == 0.0
    assert result["decision_status"] == "unknown"
    assert result["confidence_band"] == "stale"


def test_identical_inputs_and_evaluation_time_are_deterministic() -> None:
    evidence = _evidence(
        evaluated_at=datetime(2026, 1, 1, tzinfo=UTC),
        timestamp=datetime(2026, 1, 1, tzinfo=UTC),
    )

    assert compute_confidence(evidence) == compute_confidence(evidence)


def test_confidence_output_never_calls_the_score_a_probability() -> None:
    results = [
        compute_confidence(_evidence()),
        compute_confidence(_evidence(camera_zone="ward-a", ble_zone="ward-z")),
        compute_confidence(_evidence(timestamp=datetime(2025, 12, 31, tzinfo=UTC))),
    ]

    for result in results:
        text = repr(result).lower()
        assert "probab" not in text
        assert "percent" not in text
        assert "%" not in text
