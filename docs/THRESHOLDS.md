Confidence is an uncalibrated evidence score, not a probability. The canonical
formula from `docs/canonical/02_TRD.md` §3 is:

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

ble_quality = 0.40 * gateway_count_score +
              0.30 * rssi_spread_score +
              0.20 * freshness_score +
              0.10 * capability_score
```

Bands: `high >= 0.80`, `medium >= 0.55`, `low >= 0.30`, otherwise `stale`.
Single-modality evidence cannot receive `high`. A non-adjacent camera/BLE zone
conflict always sets `decision_status=sensor_disagreement`; the computed band
is retained and the prior location is frozen.

Implementation assumptions, not specified by the TRD:

- [T] `gateway_count_score` saturates at four distinct gateways.
  `rssi_spread_score` is 1 when readings vary and 0.5 when they do not.
  `capability_score` is the fraction of observed gateways with known
  coordinates. Missing readings score zero; omitted reading timestamps are
  treated as fresh. Timestamped BLE readings receive full freshness through
  [T] 60 seconds and decay linearly to zero at [T] 300 seconds.
- `camera_confidence` is the maximum camera detection confidence for the asset.
  [T] `identity_confidence` is 1 for a resolved asset and 0 otherwise.
- [T] `temporal_alignment` declines linearly from 1 to 0 over a [T] 30-minute
  event gap. [T] `zone_consistency` is 1 for the same zone, 0.5 for adjacent
  zones, and 0 for non-adjacent or unavailable zones.
- [T] The conflict penalty is 0.10 and the stale penalty is 0.20. Evidence
  older than [T] 15 minutes incurs the stale penalty. Sensor conflict status
  takes precedence over stale status. The general freshness term is 1 through
  [T] 5 minutes and decays linearly to zero at [T] 30 minutes. The clamped
  score is rounded to four decimal places before band assignment.
- Every persisted decision includes the component terms, penalties, event IDs,
  computed explanation, and freshness in its JSON confidence breakdown; its
  reason field also stores the explanation.
