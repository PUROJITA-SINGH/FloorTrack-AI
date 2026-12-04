# Technical Requirements Document — FloorTrack AI

**Revision:** 2.0 · **Date:** 2026-10-08 · **Canonical behavior contract**

## 1. API surface

All endpoints use `/api/v1` and JSON. PostgreSQL is the only supported database.

- `POST /events/camera` — positive camera observation only.
- `POST /events/ble` — one tag batch containing all gateway readings for that timestamp.
- `POST /sensors/{sensor_id}/heartbeat` — device liveness only; contains no asset identifier.
- `POST /assets/{asset_id}/operational-status` — the only availability write path.
- Read endpoints for assets, zones, inventory, alerts and sensor health are required before UI integration.

Every event has an idempotency key, source timestamp, ingestion timestamp and schema version. Invalid payloads return a structured 4xx response. Unknown identifiers are retained for review and do not create an asset state.

## 2. BLE and localization

A position requires at least two distinct gateways. Empty or single-gateway batches are stored as evidence and produce no `location_estimates`, `fusion_decisions` or `asset_current_state` location change.

For each gateway:

```text
distance = 10 ^ ((tx_power - rssi) / (10 * path_loss_exponent))
weight = 1 / max(distance, epsilon)^p
x = sum(weight * gateway_x) / sum(weight)
y = sum(weight * gateway_y) / sum(weight)
```

The result is mapped to a zone polygon. Calibration constants and gateway coordinates are marked site-simulated until a walk test exists. No room-level, sub-metre or clinical accuracy claim is permitted.

## 3. Confidence and fusion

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
```

`ble_quality` is:

```text
0.40 * gateway_count_score + 0.30 * rssi_spread_score +
0.20 * freshness_score + 0.10 * capability_score
```

A single-modality decision cannot receive the `high` band. Bands are `high`, `medium`, `low`, `stale`. A non-adjacent conflict sets `decision_status = sensor_disagreement` regardless of numeric band; the computed band is still stored. The UI renders the conflict treatment first.

Every decision stores all terms, penalties, evidence IDs, explanation, freshness and status. Scores are uncalibrated evidence scores, not probabilities.

- Resolved confidence weights: `0.35 * ble_quality + 0.30 * camera_confidence + 0.15 * identity_confidence + 0.10 * temporal_alignment + 0.10 * zone_consistency`.
- Resolved band cut-offs: `high >= 0.80`, `medium >= 0.55`, `low >= 0.30`, otherwise `stale`; a single modality can never receive `high`.

## 4. Liveness and silence

`status` is derived only from `last_heartbeat_at` and the device timeout. `last_seen_at` is detection coverage and cannot determine liveness. A healthy idle camera remains active. A device beyond the timeout becomes degraded/offline and can create a sensor-health alert, but no asset becomes missing because of that outage.

Heartbeat writes no camera event, BLE event, location estimate, fusion decision or asset state.

## 5. Operational status

Valid sources are `user` and `workflow_adapter`; `bulk_import`, `sensor`, `simulator`, `ble` and missing/unknown sources are rejected. New assets start as `status_unknown`. Every non-unknown status requires actor/adapter, reason and timestamp and creates an `asset_status_history` row in the same transaction. Expiry changes the status to `status_unknown` through the named workflow adapter `status-expiry-sweep`.

- Resolved usable status: only `available`, and only while its confirmation window is active.
- Resolved manual missing status: not permitted in the MVP; missing must remain a known limit rather than a sensor-inferred or manually written status.
- Resolved concurrent status updates: last-write-wins, with every successful write retained in `asset_status_history`.
- Resolved prototype authentication: a shared token is used at the prototype level.
- Every request except `GET`, `HEAD` and `OPTIONS` sends `Authorization: Bearer <FLOORTRACK_API_TOKEN>`; a missing or wrong token, or no configured token, returns 401. The token identifies no user and is not production authentication.
- Resolved retention: periods are documented but no automated deletion job is implemented.

## 6. Forecasting

The MVP reports a normalized shortfall ratio, not probability:

```text
shortfall_units = max(forecast_demand - usable_inventory, 0)
indicator = shortfall_units / forecast_demand   # zero when demand is zero
```

The output includes horizon, demand, usable inventory, shortfall units, band, assumptions and `calibrated = false`. Inputs and outputs are persisted for reproducibility.

- Resolved forecast demand: use seeded demand events; MVP forecast handling does not support cancellation events.
- Resolved live updates: use polling, every 10 seconds for the map, inventory and alerts (see README, Live Updates); WebSocket live updates are optional.
