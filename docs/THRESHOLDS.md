# Confidence and forecast thresholds

These values describe the prototype implementation. Confidence is an uncalibrated evidence score, not a probability. Forecast output is a deterministic shortfall ratio and is returned with `calibrated=false`.

## Confidence formula

The weights below are specified by `docs/canonical/02_TRD.md` section 3; they are design coefficients, not empirical weights.

```text
confidence = clamp(
  0.35 * ble_quality +
  0.30 * camera_confidence +
  0.15 * identity_confidence +
  0.10 * temporal_alignment +
  0.10 * zone_consistency -
  conflict_penalty - stale_penalty,
  0, 1
)

ble_quality =
  0.40 * gateway_count_score +
  0.30 * rssi_spread_score +
  0.20 * freshness_score +
  0.10 * capability_score
```

The code clamps the result to `[0, 1]` and rounds the score to four decimal places before assigning a band. The top-level `freshness` field is also retained in the confidence breakdown; it is metadata, not an additional term in the five-term formula.

### Band rules

The band cutoffs are specified by the TRD:

- `high`: score at least `0.80`
- `medium`: score at least `0.55` and below `0.80`
- `low`: score at least `0.30` and below `0.55`
- `stale`: score below `0.30`

A single-modality decision is capped at `medium`. A non-adjacent camera/BLE conflict sets `decision_status=sensor_disagreement` regardless of band; the computed band is retained and the conflicting zone is not silently adopted.

### Implementation assumptions (not calibrated)

The following are implementation choices in `backend/app/services/confidence.py` and `backend/app/services/localization.py`, not claims about real sensors:

- **[Assumption] Conflict penalty:** `0.10` for a non-adjacent camera/BLE conflict. **[Assumption] Stale penalty:** `0.20` when any evidence is older than 15 minutes.
- **[Assumption] BLE quality:** gateway-count score is distinct gateways divided by four, capped at one; RSSI-spread score is `1.0` if readings vary and `0.5` if they are equal; capability score is the fraction of observed gateways with known coordinates.
- **[Assumption] BLE freshness:** untimestamped readings are treated as fresh. Timestamped readings have a 60-second grace period and decay linearly to zero freshness at 300 seconds.
- **[Assumption] Camera and identity:** camera confidence is the maximum positive detection confidence; resolved identity confidence defaults to `1.0`.
- **[Assumption] Temporal alignment:** falls linearly from `1.0` to zero over a 30-minute camera/BLE event gap.
- **[Assumption] Zone consistency:** `1.0` for the same zone, `0.5` for adjacent zones, and `0.0` for non-adjacent or unavailable zones.
- **[Assumption] Freshness metadata:** is `1.0` for evidence younger than five minutes, then decays linearly to zero at 30 minutes. This field is distinct from the BLE sub-score's freshness input above.

Relevant source tests are `backend/tests/test_confidence.py::test_agreeing_camera_and_ble_use_trd_weights`, `test_high_score_non_adjacent_conflict_keeps_high_band`, `test_low_score_non_adjacent_conflict_still_disagrees`, `test_single_modality_cannot_receive_high_band`, and `test_stale_evidence_penalty_and_decision`. The latest included proof record, `results/proof_20261204T035421Z_3cf727b.json`, records the P-004 conflict scenario as `sensor_disagreement`, medium band, on commit `3cf727b`. That proof record does not store the numeric score.

### P-004 example

**[Assumption: deterministic synthetic input, not a hardware measurement]** With the configured P-004 scenario inputs, a frozen-time recomputation gives BLE quality `0.65` and confidence `0.6625` (about `0.66`, medium): camera confidence `0.95`, two equal-RSSI gateway readings, resolved identity, equal event timestamps, and a non-adjacent zone conflict with the `0.10` penalty. Real replay timestamps can differ slightly, so this is an illustrative calculation, not a calibrated score. The proof record cited above verifies the medium band, not this exact decimal.

## Forecast formula and bands

The TRD specifies the shortfall formula:

```text
shortfall_units = max(forecast_demand - usable_inventory, 0)
indicator = 0 when forecast_demand is 0
indicator = shortfall_units / forecast_demand otherwise
```

The response includes demand, usable supply, shortfall units, horizon, band, assumptions, and `calibrated=false`. It does not express a likelihood.

The forecast-band cutoffs below are **[Assumption: implementation thresholds]** in `backend/app/services/forecast.py`; they are not an accuracy claim:

- `low`: indicator below `0.25`
- `moderate`: indicator at least `0.25` and below `0.50`
- `high`: indicator at least `0.50` and at most `0.75`
- `critical`: indicator above `0.75`

The existing parameterized check is `backend/tests/test_forecast.py::test_forecast_indicator_and_band`. These source references are not a claim that the full database-backed suite was rerun for this documentation handoff; see `docs/STATUS_REPORT.md`.
