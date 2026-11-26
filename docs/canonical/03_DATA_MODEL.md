# PostgreSQL Data Model — FloorTrack AI

**Revision:** 2.0 · **Date:** 2026-10-08 · **Canonical storage contract**

## 1. Core entities

- `facilities`, `floors`, `zones`
- `asset_types`, `assets`, `asset_identifiers`, `tags`
- `gateways`, `cameras`
- `camera_events`, `ble_events`, `ble_readings`
- `location_estimates`, `fusion_decisions`, `fusion_evidence`
- `asset_current_state`, `asset_location_history`
- `par_levels`, `inventory_snapshots`, `alerts`, `alert_actions`
- `demand_events`, `forecast_snapshots`
- `users`, `asset_status_history`, `audit_logs`

## 2. Required constraints

- PostgreSQL only; migrations must be tested on a clean PostgreSQL database.
- UUID primary keys, UTC `timestamptz`, JSONB evidence/raw-payload fields and unique idempotency keys.
- `camera_events` is positive-only; no `not_seen`, `missing_due_to_silence` or equivalent event/column exists.
- Location state is writable only by the fusion service.
- Operational status is writable only by the operational-status service and must pass a database provenance trigger.
- `status_unknown` is the neutral import/default value and is excluded from usable counts.
- `fusion_decisions` must constrain `confidence_band` and `decision_status` to documented values.
- Status history and audit rows are mandatory for status changes.

## 3. Operational-status provenance

For `source = user`, require `actor_user_id`, reason and timestamp. For `source = workflow_adapter`, require a non-empty adapter name, reason and timestamp. Reject all other sources, including `bulk_import`, `sensor`, `simulator` and `ble`. The seed script may insert only `status_unknown`; demo availability is confirmed through the real endpoint.

## 4. State-transition rules

| Current | Event | Result |
|---|---|---|
| Any | valid user/adapter confirmation | requested status + history + audit |
| Any confirmed status | expiry sweep | `status_unknown` + history + audit |
| Any | camera/BLE event | location state only; availability unchanged |
| Any | heartbeat | device liveness only; asset state unchanged |
| Any | sensor silence | no state transition |

## 5. Verification still required

The DDL and trigger must be exercised on a clean PostgreSQL instance. Required tests include direct rejection of `bulk_import`, atomic status history, idempotent expiry, single-gateway no-position behavior, heartbeat non-mutation, and usable-count exclusion of unknown/stale statuses.
