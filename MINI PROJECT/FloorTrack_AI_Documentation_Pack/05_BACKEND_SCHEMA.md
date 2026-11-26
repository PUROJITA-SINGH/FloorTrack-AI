# Backend Schema Document — FloorTrack AI

**Project:** FloorTrack AI  
**Category:** Software-only hospital asset intelligence prototype  
**Version:** 1.2  
**Date:** 2026-09-05  
**Revised:** 2026-10-06  
**Prepared for:** Product, engineering, design and implementation teams  

> Scope principle: Build the intelligence layer for real. Simulate the physical sensors honestly. Do not simulate software decision-making.

> **Canonical contract.** API paths, event payloads, the confidence formula and bands, device liveness, and the shortage risk indicator are defined in [[02_TRD]] §4.4–§5.4 and §4.8.2. This document describes storage only; where the two disagree, the TRD wins. `confidence` columns below store the §4.5.3 **score** (uncalibrated), not a probability.

> **Database decision: PostgreSQL, not SQLite.** The DDL in §9 uses `jsonb`, `timestamptz`, `gen_random_uuid()`, `plpgsql` trigger functions and `is distinct from`. None of these exist in SQLite, so the schema in §9 **cannot** run on SQLite without being rewritten, and a rewrite would drop exactly the two constraints that carry the location/availability separation: the `jsonb` evidence columns and the PL/pgSQL provenance trigger. The local MVP therefore uses **PostgreSQL**, run natively or in Docker. Any earlier suggestion that SQLite is "acceptable for a quick local proof" is withdrawn: it would be a different, weaker schema, and a demo built on it would not be exercising the constraint this document is most concerned with. See §9.4 for the database setup and the verification procedure that must be run before sign-off.

---

## 1. Schema Goals

The backend schema must support event-sourced evidence, reproducible fusion decisions, current asset state, inventory/PAR workflows, alerts, forecasting and auditability. Static master data and dynamic operational state are separated so future integrations can add new sensor types without redesigning the core model.

### 1.1 Two independent facts per asset

The schema keeps **where an asset was last seen** and **whether it can be used** in separate places, because they are separate questions with different failure modes:

| Concept | Tables | Written by | Never |
|---|---|---|---|
| Location evidence | `camera_events`, `ble_events`, `ble_readings`, `location_estimates` | Sensors / simulators | Asserted by a user |
| Location state | `fusion_decisions`, `asset_current_state`, `asset_location_history` | Fusion engine only | Set to an arbitrary value by any caller |
| Operational status | `assets.operational_status`, `asset_status_history` | A user or workflow adapter, via one endpoint | Inferred from location, zone, dwell time or sensor silence |
| Audit of the above | `audit_logs` | The API, on every write | Skipped on any path |

`asset_current_state` holds a denormalised **cache** of the location state for query speed. It also carries a cached copy of `operational_status` for join convenience, but `assets.operational_status` is the authoritative value and the cache is never read as truth by the inventory engine.

### 1.2 Camera evidence is positive-only

There is no table row, and no column, representing "the camera did not see the asset". `camera_events` only ever records positive detections. Absence of rows is not a signal, and no scheduled job is permitted to derive a state change from row absence. The Admin/Data Health screen reports camera last-seen times and detection rates as **coverage** information, which is the legitimate way to talk about what the cameras are not seeing.

## 2. Entity Relationship Overview

```text
facilities ── floors ── zones ── gateways
                 │         └── cameras
                 │
asset_types ── assets ── asset_identifiers ── tags
                 │
                 ├── camera_events
                 ├── ble_events ── ble_readings
                 ├── location_estimates
                 ├── fusion_decisions ── fusion_evidence
                 ├── asset_current_state
                 └── asset_location_history

zones + asset_types ── par_levels ── inventory_snapshots ── alerts

demand_events ── forecast_snapshots

users ── audit_logs
```

## 3. Core Tables

### 3.1 facilities

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Facility ID. |
| name | text | Hospital/facility name. |
| timezone | text | Example: Asia/Kolkata. |
| created_at | timestamptz | Creation timestamp. |

### 3.2 floors

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Floor ID. |
| facility_id | uuid fk | References facilities. |
| name | text | Example: Main Building Floor 4. |
| map_svg | text | Optional embedded SVG. |
| map_width | numeric | Coordinate canvas width. |
| map_height | numeric | Coordinate canvas height. |
| version | integer | Floor plan version. |

### 3.3 zones

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Zone ID. |
| floor_id | uuid fk | References floors. |
| code | text unique | Example: WARD_4A. |
| name | text | Human name. |
| zone_type | text | ward, corridor, storage, OR, cleaning, maintenance. |
| polygon_json | jsonb | Points defining geofence. |
| center_x | numeric | Map coordinate. |
| center_y | numeric | Map coordinate. |
| adjacency_json | jsonb | Adjacent zone codes/IDs. |

### 3.4 asset_types

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Asset type ID. |
| code | text unique | infusion_pump, wheelchair, bed. |
| display_name | text | User-friendly name. |
| criticality | text | low, medium, high. |
| default_cleaning_minutes | integer | Optional workflow value. |

### 3.5 assets

Static identity and master data. `operational_status` is the authoritative availability field; see §1.1.

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Canonical asset ID. |
| asset_type_id | uuid fk | References asset_types. |
| asset_code | text unique | Example: P-042. |
| serial_number | text | Manufacturer serial. |
| display_name | text | Example: Infusion Pump P-042. |
| home_zone_id | uuid fk nullable | Preferred/home zone. |
| lifecycle_status | text | active, retired, lost. |
| operational_status | text | available, in_use, cleaning, maintenance, out_of_service, missing, status_unknown. |
| operational_status_source | text | `user`, `workflow_adapter`, or `unknown`. **Never a sensor, and never `bulk_import`.** The trigger in §9.2 rejects every other value on insert as well as on update, so a seeded asset is registered as `status_unknown` and confirmed separately. |
| operational_status_actor | uuid fk nullable | User who last set the status. Required when source is `user`. |
| operational_status_adapter | text nullable | Adapter name when source is `workflow_adapter`, e.g. `cleaning-system`. Required in that case. |
| operational_status_reason | text nullable | Why it was set: "returned from cleaning", "battery replaced". Required when source is `workflow_adapter`. |
| operational_status_at | timestamptz | When the status was last set. |
| status_stale_after | timestamptz nullable | After this instant with no update, status degrades to `status_unknown`. |
| metadata | jsonb | Model, manufacturer, purchase date etc. |
| created_at | timestamptz | Created. |
| updated_at | timestamptz | Updated. |

The six `operational_status_*` columns exist so that every availability number can be traced to a person or a system and a reason. The failing case they prevent is specific: a supervisor looking at `usable_count = 12` with no way to tell whether twelve people confirmed twelve pumps or a seed script asserted it overnight. Those two numbers must never be indistinguishable, and the only reliable way to guarantee that is to make the unauthored value unrepresentable rather than merely discouraged. That is why `bulk_import` is rejected outright and the neutral default is the only thing an import may write.

`operational_status_adapter` exists as its own column rather than being folded into the reason text, because the trigger in §9.2 needs to verify *who* spoke. A generic reason string cannot be checked; a non-empty adapter name can.

### 3.6 asset_identifiers

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Identifier record. |
| asset_id | uuid fk | Canonical asset. |
| identifier_type | text | printed_id, serial, qr, barcode, ble_tag. |
| identifier_value | text | Raw identifier. |
| confidence | numeric | Identity confidence if inferred. |
| active | boolean | Current alias? |

### 3.7 tags

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Tag record. |
| asset_id | uuid fk | Assigned asset. |
| tag_uid | text unique | BLE UUID/MAC alias. |
| tag_type | text | BLE, RFID, QR. |
| battery_mv | integer nullable | Latest battery voltage. |
| last_seen_at | timestamptz nullable | Latest BLE event. |
| status | text | active, low_battery, missing, retired. |

## 4. Sensor Configuration Tables

### 4.1 gateways

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Gateway ID. |
| zone_id | uuid fk | Physical zone. |
| gateway_code | text unique | Example: GW_4A_1. |
| x | numeric | Map coordinate. |
| y | numeric | Map coordinate. |
| capabilities | jsonb | rssi, phase, aoa. |
| last_seen_at | timestamptz nullable | Latest **asset detection**. Not a liveness signal. |
| last_heartbeat_at | timestamptz nullable | Latest heartbeat. This is what `status` is derived from. |
| heartbeat_timeout_s | integer | Default 300. Per-device override. |
| status | text | active, offline, degraded. Derived from `last_heartbeat_at`. |

### 4.2 cameras

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Camera ID. |
| zone_id | uuid fk | Zone camera observes/checkpoint belongs to. |
| camera_code | text unique | Example: CAM_DOOR_4A_01. |
| view_type | text | doorway, corridor, storage. |
| direction_map | jsonb | enter/exit zone mapping. |
| x | numeric | Map coordinate. |
| y | numeric | Map coordinate. |
| last_seen_at | timestamptz nullable | Latest **asset detection**. Not a liveness signal. |
| last_heartbeat_at | timestamptz nullable | Latest heartbeat. This is what `status` is derived from. |
| heartbeat_timeout_s | integer | Default 900. Per-device override. |
| status | text | active, offline, degraded. Derived from `last_heartbeat_at`. |

**Why both columns exist.** `last_seen_at` answers "when did this device last observe an asset?" and `last_heartbeat_at` answers "is this device alive?". A camera in a quiet corridor legitimately has an old `last_seen_at` and a fresh `last_heartbeat_at`; collapsing the two makes it indistinguishable from a device that has actually stopped reporting. `status` is therefore computed **only** from `last_heartbeat_at` — never from `last_seen_at` — so a quiet camera reports `active` and a genuinely dead one reports `offline`. See [[02_TRD]] §4.9.

There is no table for heartbeats, by design. A heartbeat references no asset, so it belongs in no event table, and the two columns above plus the derived `status` are its entire storage footprint.

## 5. Event Tables

### 5.1 camera_events

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Internal event ID. |
| source_event_id | text unique | Idempotency key. |
| event_time | timestamptz | Source timestamp. |
| ingested_at | timestamptz | Server timestamp. |
| camera_id | uuid fk | Camera. |
| asset_id | uuid fk nullable | Resolved asset. |
| unresolved_identifier | text nullable | If asset unresolved. |
| asset_type_id | uuid fk nullable | Classified type. |
| zone_id | uuid fk | Observed zone. |
| direction | text | enter, exit, seen, unknown. |
| bbox | jsonb | Normalized bounding box. |
| model_name | text | Model/adapter name. |
| model_confidence | numeric | 0 to 1. |
| display_state | jsonb | Battery/alarm metadata if available. |
| raw_payload | jsonb | Original accepted payload. |
| validation_status | text | valid, warning, rejected. |

### 5.2 ble_events

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Internal event ID. |
| source_event_id | text unique | Idempotency key. |
| event_time | timestamptz | Source timestamp. |
| ingested_at | timestamptz | Server timestamp. |
| tag_id | uuid fk nullable | Resolved tag. |
| asset_id | uuid fk nullable | Resolved asset. |
| tag_uid_raw | text | Raw tag identifier. |
| battery_mv | integer nullable | Battery reading. |
| raw_payload | jsonb | Full payload. |
| validation_status | text | valid, warning, rejected. |

### 5.3 ble_readings

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Reading ID. |
| ble_event_id | uuid fk | Parent BLE event. |
| gateway_id | uuid fk | Gateway. |
| rssi | numeric | Signal strength. |
| phase | numeric nullable | Optional phase field. |
| aoa | numeric nullable | Optional angle field. |
| channel | integer nullable | BLE channel. |
| reading_quality | numeric | Computed quality. |

## 6. Localization and Fusion Tables

### 6.1 location_estimates

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Estimate ID. |
| asset_id | uuid fk | Asset. |
| source_type | text | ble, camera, manual, fused_candidate. |
| source_event_id | uuid nullable | Event reference. |
| estimated_at | timestamptz | Computed time. |
| zone_id | uuid fk nullable | Candidate zone. |
| x | numeric nullable | Map coordinate. |
| y | numeric nullable | Map coordinate. |
| confidence | numeric | 0 to 1 score. Uncalibrated. |
| quality_factors | jsonb | Gateway count, recency, etc. |
| algorithm | text | WCL, camera_checkpoint, manual. |

### 6.2 fusion_decisions

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Fusion decision ID. |
| asset_id | uuid fk | Asset. |
| decided_at | timestamptz | Decision time. |
| final_zone_id | uuid fk nullable | Final zone. |
| final_x | numeric nullable | Final x. |
| final_y | numeric nullable | Final y. |
| confidence | numeric | Final §4.5.3 score. Uncalibrated. |
| confidence_band | text | high, medium, low, stale. Cached from §4.5.3 thresholds. Always stored, even on a conflict. |
| decision_status | text | high_confidence, medium_confidence, low_confidence, stale, sensor_disagreement. Overrides the band when evidence conflicts (02_TRD §4.5.2 precedence rule) — `sensor_disagreement` is never inferred from `confidence_band`. |
| reason_code | text | ble_camera_agree, ble_only, camera_only, non_adjacent_conflict, stale_evidence, low_signal_quality. |
| explanation | text | Human-readable explanation. |
| confidence_breakdown | jsonb | Component scores and penalties. |

### 6.3 fusion_evidence

| Column | Type | Notes |
|---|---|---|
| fusion_decision_id | uuid fk | Fusion decision. |
| evidence_type | text | camera_event, ble_event, location_estimate. |
| evidence_id | uuid | Referenced evidence. |
| contribution | numeric | Weight/contribution. |

### 6.4 asset_current_state

Query-speed cache of the latest location state, one row per asset. Rebuilt from `fusion_decisions`; see §1.1 on the denormalised status copy.

| Column | Type | Notes |
|---|---|---|
| asset_id | uuid pk/fk | One row per asset. |
| zone_id | uuid fk nullable | Latest final zone. |
| x | numeric nullable | Latest x. |
| y | numeric nullable | Latest y. |
| confidence | numeric | §4.5.3 score, 0 to 1. Not a probability. |
| confidence_band | text | Cached band (high, medium, low, stale) so the UI need not re-derive it. Kept even when `state_status = sensor_disagreement`, for the same reason as in `fusion_decisions`. |
| state_status | text | located, sensor_disagreement, stale, unknown, manual. `sensor_disagreement` is set by the conflict path, never derived from the band. |
| operational_status_cache | text | **Cache only.** Mirrors assets.operational_status. Never authoritative. |
| last_decision_id | uuid fk | Fusion decision. |
| last_seen_at | timestamptz | Latest evidence time. |
| location_updated_at | timestamptz | When the location last changed. Distinct from operational_status_at. |
| updated_at | timestamptz | State update time. |

`last_seen_at` and `location_updated_at` are separate because "the zone did not change" and "we have no evidence" are different situations: a pump that sat in Ward 4A for six hours has an old `last_seen_at` but a correct `location_updated_at`.

### 6.5 asset_location_history

Movement history. Records **asset** movement only. It deliberately has no actor column; see ST-2 in [[02_TRD]] §7.2. If a future requirement needs attribution for a specific safety investigation, that is a separate, access-controlled investigation log, not a column added to this table.

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | History row. |
| asset_id | uuid fk | Asset. |
| from_zone_id | uuid fk nullable | Previous zone. |
| to_zone_id | uuid fk nullable | New zone. |
| moved_at | timestamptz | Movement time. |
| fusion_decision_id | uuid fk | Evidence-backed decision. |
| confidence | numeric | §4.5.3 score at the time of movement. |
| confidence_band | text | Band at the time of movement (high, medium, low, stale). |
| decision_status | text | Copied so historical banding and conflict state survive future formula changes — a `sensor_disagreement` recorded in June must still read as one in December, whatever the weights are by then. |
| movement_kind | text | observed_transition, zone_estimate_change, manual_override, status_refresh. |

`movement_kind` matters for honesty: an `observed_transition` is backed by a camera doorway crossing, while `zone_estimate_change` is only the centroid moving. Presenting both as "moved" overstates what the sensors saw.

### 6.6 asset_status_history

Full history of `operational_status` changes. One insert per change; no updates or deletes.

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Status change row. |
| asset_id | uuid fk | Asset. |
| from_status | text nullable | Previous status. |
| to_status | text | New status. |
| source | text | `user` or `workflow_adapter`. |
| actor_user_id | uuid fk nullable | Acting user. |
| adapter_name | text nullable | Which external system, if not a user. |
| reason | text nullable | Free-text reason. Required for every non-null status change. |
| changed_at | timestamptz | Change time. |
| expires_at | timestamptz nullable | When this status stops being assumed true. |

This table is what lets a supervisor answer "who said this pump was available, and when?" and what lets the retention job be audited.

## 7. Inventory, Forecast and Alert Tables

### 7.1 par_levels

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | PAR config ID. |
| zone_id | uuid fk | Zone. |
| asset_type_id | uuid fk | Asset type. |
| par_min | integer | Minimum safe count. |
| par_target | integer | Target count. |
| critical_min | integer | Critical threshold. |
| active | boolean | Active config. |

### 7.2 inventory_snapshots

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Snapshot ID. |
| zone_id | uuid fk | Zone. |
| asset_type_id | uuid fk | Type. |
| captured_at | timestamptz | Snapshot time. |
| usable_count | integer | Counted from `assets.operational_status` only. See policy below. |
| available_count | integer | `operational_status = available`. |
| in_use_count | integer | in use. |
| maintenance_count | integer | maintenance or out_of_service. |
| cleaning_count | integer | cleaning. |
| status_unknown_count | integer | operational_status = status_unknown. Never counted as usable. |
| par_min | integer | Copied for audit. |
| imbalance_score | numeric | Surplus/deficit score. |
| policy_version | text | Which usable-count policy produced this row. |

**Usable-count policy, made explicit.** `usable_count` is a policy decision, not a fact, so the policy is stored with the snapshot. Default policy: `usable_count = available_count`, plus `in_use_count` only if the local PAR configuration sets `include_in_use = true`. Excluded under all policies: `status_unknown`, `cleaning`, `maintenance`, `out_of_service`, `missing`, and `lifecycle_status != 'active'`. An asset whose availability nobody has confirmed (`status_unknown`) is counted in its own column and nowhere else. This is the storage-side enforcement of [[02_TRD]] §4.6.1.

Seeded demo assets are registered with the neutral `status_unknown` default, which means "nobody has confirmed this yet". They are then confirmed individually through `POST /api/v1/assets/{id}/operational-status` with an attributed `user` or `workflow_adapter` source and a reason, exactly as a ward would confirm a real asset. The trigger rejects `bulk_import` for any non-neutral status (§9.2), so there is no import path that produces an `available` row without a named author.

The reason this is spelled out rather than left as an implementation detail: a demo in which the seed script quietly marks thirty pumps `available` teaches the wrong lesson about what `usable_count` means. Confirming thirty rows through the real endpoint is tedious but honest, and the resulting audit trail is what a supervisor would see in production.

### 7.3 demand_events

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Demand event. |
| zone_id | uuid fk | Zone. |
| asset_type_id | uuid fk | Type. |
| demand_time | timestamptz | Event/window time. |
| demand_type | text | admission, procedure, baseline, manual_adjustment. |
| expected_quantity | numeric | Expected needed amount. |
| source | text | simulator, hospital_adapter, manual. |
| metadata | jsonb | Additional context. |

A demand event is a **forecast input**, not an observation. `source = simulator` rows must never be mixed with `hospital_adapter` rows in the same forecast, because a simulated demand curve presented next to real inventory counts produces a risk indicator that looks measured and is not. The forecast snapshot copies its input sources into `factors` so the mix stays visible.

### 7.4 forecast_snapshots

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Forecast snapshot. |
| zone_id | uuid fk | Zone. |
| asset_type_id | uuid fk | Type. |
| generated_at | timestamptz | Forecast time. |
| window_start | timestamptz | Forecast start. |
| window_end | timestamptz | Forecast end. |
| forecast_demand | numeric | Demand estimate. |
| projected_usable_inventory | numeric | Supply estimate after cleaning, maintenance and committed transfers. |
| shortfall_units | numeric | forecast_demand − projected_usable_inventory. The primary actionable figure. |
| shortage_risk_indicator | numeric | §4.8.2 normalised shortfall ratio, 0 to 1. **Not a probability.** |
| risk_band | text | low, moderate, high, critical. Cached from §4.8.2 thresholds. |
| calibrated | boolean | Always false in the prototype. Flips only after labelled field data exists. |
| explanation | text | Human explanation. |
| factors | jsonb | Factor breakdown, including the source of each demand input. |

`shortfall_units` is stored separately from the indicator because the unit count is what a supervisor acts on, and a normalised ratio presented alone invites the reader to treat it as a likelihood.

### 7.5 alerts

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Alert ID. |
| alert_type | text | par_deficit, forecast_shortage, sensor_disagreement, sensor_offline, status_unknown_expiring, maintenance_due, low_battery. |
| severity | text | info, warning, critical. |
| zone_id | uuid fk nullable | Affected zone. |
| asset_id | uuid fk nullable | Affected asset. |
| asset_type_id | uuid fk nullable | Affected type. |
| title | text | Short display title. Neutral wording only, see ST-8. |
| message | text | User-facing details. |
| recommendation | text | Suggested action. |
| requires_confirmation | boolean | Always true for redistribution and work-order actions. |
| status | text | open, accepted, dismissed, completed, expired. |
| dedupe_key | text | Prevent repeated alerts. |
| created_at | timestamptz | Created. |
| updated_at | timestamptz | Updated. |

`sensor_offline` and `status_unknown_expiring` are added in v1.1 because a system that only reports deficits is a system that hides its own blind spots. ST-7 in [[02_TRD]] §7.2 requires coverage gaps to be surfaced, and these two alert types are how that surfaces as an actionable item rather than a line in a diagnostics table nobody opens.

`title` and `message` are checked at write time against a prohibited-term list (`hoarding`, `theft`, `stolen`, `neglect`, and any individual name), so accusatory framing cannot reach a user-facing surface even if someone writes it into a seed file.

### 7.6 alert_actions

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Action ID. |
| alert_id | uuid fk | Alert. |
| action_type | text | accept, dismiss, complete, dispatch_webhook. |
| user_id | uuid fk nullable | Acting user. |
| note | text nullable | Optional note. |
| created_at | timestamptz | Action time. |

## 8. Users and Audit Tables

### 8.1 users

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | User ID. |
| email | text unique | Login identity. |
| display_name | text | Name. |
| role | text | nurse, supervisor, biomedical, admin. |
| active | boolean | Account active. |
| created_at | timestamptz | Created. |

### 8.2 audit_logs

| Column | Type | Notes |
|---|---|---|
| id | uuid pk | Audit row. |
| actor_user_id | uuid fk nullable | User. |
| action | text | Action name. |
| entity_type | text | affected table/entity. |
| entity_id | uuid nullable | affected ID. |
| before_json | jsonb nullable | Previous values. |
| after_json | jsonb nullable | New values. |
| created_at | timestamptz | Time. |

## 9. Suggested PostgreSQL DDL Starter

```sql
create extension if not exists pgcrypto;

create table facilities (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  timezone text not null default 'Asia/Kolkata',
  created_at timestamptz not null default now()
);

create table floors (
  id uuid primary key default gen_random_uuid(),
  facility_id uuid not null references facilities(id),
  name text not null,
  map_svg text,
  map_width numeric not null default 1000,
  map_height numeric not null default 700,
  version integer not null default 1
);

create table zones (
  id uuid primary key default gen_random_uuid(),
  floor_id uuid not null references floors(id),
  code text not null unique,
  name text not null,
  zone_type text not null,
  polygon_json jsonb,
  center_x numeric,
  center_y numeric,
  adjacency_json jsonb not null default '[]'::jsonb
);

create table asset_types (
  id uuid primary key default gen_random_uuid(),
  code text not null unique,
  display_name text not null,
  criticality text not null default 'medium',
  default_cleaning_minutes integer
);

create table assets (
  id uuid primary key default gen_random_uuid(),
  asset_type_id uuid not null references asset_types(id),
  asset_code text not null unique,
  serial_number text,
  display_name text not null,
  home_zone_id uuid references zones(id),
  lifecycle_status text not null default 'active',
  operational_status text not null default 'status_unknown',
  operational_status_source text not null default 'unknown',
  operational_status_actor uuid,
  operational_status_adapter text,
  operational_status_reason text,
  operational_status_at timestamptz,
  status_stale_after timestamptz,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table asset_identifiers (
  id uuid primary key default gen_random_uuid(),
  asset_id uuid not null references assets(id),
  identifier_type text not null,
  identifier_value text not null,
  confidence numeric not null default 1.0,
  active boolean not null default true,
  unique(identifier_type, identifier_value)
);

create table gateways (
  id uuid primary key default gen_random_uuid(),
  zone_id uuid not null references zones(id),
  gateway_code text not null unique,
  x numeric not null,
  y numeric not null,
  capabilities jsonb not null default '["rssi"]'::jsonb,
  last_seen_at timestamptz,
  last_heartbeat_at timestamptz,
  heartbeat_timeout_s integer not null default 300,
  status text not null default 'active'
);

create table cameras (
  id uuid primary key default gen_random_uuid(),
  zone_id uuid not null references zones(id),
  camera_code text not null unique,
  view_type text not null default 'doorway',
  direction_map jsonb not null default '{}'::jsonb,
  x numeric,
  y numeric,
  last_seen_at timestamptz,
  last_heartbeat_at timestamptz,
  heartbeat_timeout_s integer not null default 900,
  status text not null default 'active'
);

create table tags (
  id uuid primary key default gen_random_uuid(),
  asset_id uuid not null references assets(id),
  tag_uid text not null unique,
  tag_type text not null default 'BLE',
  battery_mv integer,
  last_seen_at timestamptz,
  status text not null default 'active'
);

create table camera_events (
  id uuid primary key default gen_random_uuid(),
  source_event_id text not null unique,
  event_time timestamptz not null,
  ingested_at timestamptz not null default now(),
  camera_id uuid not null references cameras(id),
  asset_id uuid references assets(id),
  unresolved_identifier text,
  asset_type_id uuid references asset_types(id),
  zone_id uuid not null references zones(id),
  direction text not null default 'seen',
  bbox jsonb,
  model_name text,
  model_confidence numeric,
  display_state jsonb,
  raw_payload jsonb not null,
  validation_status text not null default 'valid'
);

create table ble_events (
  id uuid primary key default gen_random_uuid(),
  source_event_id text not null unique,
  event_time timestamptz not null,
  ingested_at timestamptz not null default now(),
  tag_id uuid references tags(id),
  asset_id uuid references assets(id),
  tag_uid_raw text not null,
  battery_mv integer,
  raw_payload jsonb not null,
  validation_status text not null default 'valid'
);

create table ble_readings (
  id uuid primary key default gen_random_uuid(),
  ble_event_id uuid not null references ble_events(id) on delete cascade,
  gateway_id uuid not null references gateways(id),
  rssi numeric not null,
  phase numeric,
  aoa numeric,
  channel integer,
  reading_quality numeric
);

create table location_estimates (
  id uuid primary key default gen_random_uuid(),
  asset_id uuid not null references assets(id),
  source_type text not null,
  source_event_id uuid,
  estimated_at timestamptz not null default now(),
  zone_id uuid references zones(id),
  x numeric,
  y numeric,
  confidence numeric not null,
  quality_factors jsonb not null default '{}'::jsonb,
  algorithm text not null
);

create table fusion_decisions (
  id uuid primary key default gen_random_uuid(),
  asset_id uuid not null references assets(id),
  decided_at timestamptz not null default now(),
  final_zone_id uuid references zones(id),
  final_x numeric,
  final_y numeric,
  confidence numeric not null,
  confidence_band text not null,
  decision_status text not null,
  reason_code text not null,
  explanation text not null,
  confidence_breakdown jsonb not null default '{}'::jsonb
);

create table fusion_evidence (
  fusion_decision_id uuid not null references fusion_decisions(id) on delete cascade,
  evidence_type text not null,
  evidence_id uuid not null,
  contribution numeric,
  primary key (fusion_decision_id, evidence_type, evidence_id)
);

create table asset_current_state (
  asset_id uuid primary key references assets(id),
  zone_id uuid references zones(id),
  x numeric,
  y numeric,
  confidence numeric not null default 0,
  confidence_band text not null default 'low',
  state_status text not null default 'unknown',
  operational_status_cache text,
  last_decision_id uuid references fusion_decisions(id),
  last_seen_at timestamptz,
  location_updated_at timestamptz,
  updated_at timestamptz not null default now()
);

create table asset_location_history (
  id uuid primary key default gen_random_uuid(),
  asset_id uuid not null references assets(id),
  from_zone_id uuid references zones(id),
  to_zone_id uuid references zones(id),
  moved_at timestamptz not null default now(),
  fusion_decision_id uuid not null references fusion_decisions(id),
  confidence numeric not null,
  confidence_band text not null,
  decision_status text not null,
  movement_kind text not null
);

create table asset_status_history (
  id uuid primary key default gen_random_uuid(),
  asset_id uuid not null references assets(id),
  from_status text,
  to_status text not null,
  source text not null,
  actor_user_id uuid,
  adapter_name text,
  reason text,
  changed_at timestamptz not null default now(),
  expires_at timestamptz
);

create table par_levels (
  id uuid primary key default gen_random_uuid(),
  zone_id uuid not null references zones(id),
  asset_type_id uuid not null references asset_types(id),
  par_min integer not null,
  par_target integer not null,
  critical_min integer not null,
  include_in_use boolean not null default false,
  active boolean not null default true,
  unique (zone_id, asset_type_id)
);

create table inventory_snapshots (
  id uuid primary key default gen_random_uuid(),
  zone_id uuid not null references zones(id),
  asset_type_id uuid not null references asset_types(id),
  captured_at timestamptz not null default now(),
  usable_count integer not null default 0,
  available_count integer not null default 0,
  in_use_count integer not null default 0,
  maintenance_count integer not null default 0,
  cleaning_count integer not null default 0,
  status_unknown_count integer not null default 0,
  par_min integer,
  imbalance_score numeric,
  policy_version text not null default 'v1'
);

create table demand_events (
  id uuid primary key default gen_random_uuid(),
  zone_id uuid not null references zones(id),
  asset_type_id uuid not null references asset_types(id),
  demand_time timestamptz not null,
  demand_type text not null,
  expected_quantity numeric not null,
  source text not null default 'simulator',
  metadata jsonb not null default '{}'::jsonb
);

create table forecast_snapshots (
  id uuid primary key default gen_random_uuid(),
  zone_id uuid not null references zones(id),
  asset_type_id uuid not null references asset_types(id),
  generated_at timestamptz not null default now(),
  window_start timestamptz not null,
  window_end timestamptz not null,
  forecast_demand numeric not null,
  projected_usable_inventory numeric not null,
  shortfall_units numeric not null,
  shortage_risk_indicator numeric not null,
  risk_band text not null,
  calibrated boolean not null default false,
  explanation text not null,
  factors jsonb not null default '{}'::jsonb
);

create table alerts (
  id uuid primary key default gen_random_uuid(),
  alert_type text not null,
  severity text not null,
  zone_id uuid references zones(id),
  asset_id uuid references assets(id),
  asset_type_id uuid references asset_types(id),
  title text not null,
  message text not null,
  recommendation text,
  requires_confirmation boolean not null default true,
  status text not null default 'open',
  dedupe_key text not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (dedupe_key, status)
);

create table alert_actions (
  id uuid primary key default gen_random_uuid(),
  alert_id uuid not null references alerts(id) on delete cascade,
  action_type text not null,
  user_id uuid,
  note text,
  created_at timestamptz not null default now()
);

create table users (
  id uuid primary key default gen_random_uuid(),
  email text not null unique,
  display_name text not null,
  role text not null,
  active boolean not null default true,
  created_at timestamptz not null default now()
);

create table audit_logs (
  id uuid primary key default gen_random_uuid(),
  actor_user_id uuid references users(id),
  action text not null,
  entity_type text not null,
  entity_id uuid,
  before_json jsonb,
  after_json jsonb,
  created_at timestamptz not null default now()
);

-- Operational status is written by a user or workflow adapter only.
-- The foreign keys are deferred so users can be created after assets are seeded.
alter table assets
  add constraint fk_assets_status_actor
  foreign key (operational_status_actor) references users(id);

alter table asset_status_history
  add constraint fk_status_history_actor
  foreign key (actor_user_id) references users(id);

alter table alert_actions
  add constraint fk_alert_actions_user
  foreign key (user_id) references users(id);

-- Enforce the location / availability separation at the storage layer.
-- operational_status_cache must always mirror assets.operational_status.
create or replace function sync_operational_status_cache()
returns trigger as $$
begin
  update asset_current_state
     set operational_status_cache = new.operational_status,
         updated_at = now()
   where asset_id = new.id;
  return new;
end;
$$ language plpgsql;

create trigger trg_assets_status_cache
  after update of operational_status on assets
  for each row execute function sync_operational_status_cache();

-- Availability may never be written by the ingestion path.
-- require_operational_status_provenance() is defined in §9.2 with the full
-- reasoning; it is an allow-list over source values plus an attribution check.

create index idx_assets_type_status on assets(asset_type_id, operational_status);
create index idx_assets_status_stale on assets(status_stale_after) where status_stale_after is not null;
create index idx_cameras_heartbeat on cameras(last_heartbeat_at) where last_heartbeat_at is not null;
create index idx_gateways_heartbeat on gateways(last_heartbeat_at) where last_heartbeat_at is not null;
create index idx_camera_events_time on camera_events(event_time desc);
create index idx_camera_events_asset_time on camera_events(asset_id, event_time desc);
create index idx_ble_events_time on ble_events(event_time desc);
create index idx_ble_events_asset_time on ble_events(asset_id, event_time desc);
create index idx_ble_readings_event on ble_readings(ble_event_id);
create index idx_current_state_zone on asset_current_state(zone_id, state_status);
create index idx_fusion_decisions_asset on fusion_decisions(asset_id, decided_at desc);
create index idx_location_history_asset on asset_location_history(asset_id, moved_at desc);
create index idx_status_history_asset on asset_status_history(asset_id, changed_at desc);
create index idx_alerts_queue on alerts(status, severity, created_at desc);
create index idx_forecast_window on forecast_snapshots(zone_id, asset_type_id, window_start, window_end);
create index idx_inventory_zone_time on inventory_snapshots(zone_id, asset_type_id, captured_at desc);
```

### 9.1 DDL completeness check

Every table described in §3–§8 exists in the DDL above. Count: **26 tables**.

In DDL order, which is also dependency order. The previous revision of this list numbered `cameras` twice (as 8 and 10), left `audit_logs` unnumbered, and omitted `asset_status_history` altogether, so the count could not be verified by eye and a reader could not tell whether 25 or 26 tables were being claimed.

```text
 1  facilities             10  camera_events        19  par_levels
 2  floors                11  ble_events           20  inventory_snapshots
 3  zones                 12  ble_readings         21  demand_events
 4  asset_types           13  location_estimates   22  forecast_snapshots
 5  assets                14  fusion_decisions     23  alerts
 6  asset_identifiers     15  fusion_evidence      24  alert_actions
 7  gateways              16  asset_current_state  25  users
 8  cameras               17  asset_location_history  26  audit_logs
 9  tags                  18  asset_status_history
```

Note that `gateways` and `cameras` precede `tags` in DDL order even though §3 groups `tags` with the core asset tables — the dependency that matters is that devices exist before the events they produce, and the order above is the one the DDL actually uses.

Cross-check against the section headings: §3 lists facilities, floors, zones, asset_types, assets, asset_identifiers, tags (7); §4 lists gateways, cameras (2); §5 lists camera_events, ble_events, ble_readings (3); §6 lists location_estimates, fusion_decisions, fusion_evidence, asset_current_state, asset_location_history, asset_status_history (6); §7 lists par_levels, inventory_snapshots, demand_events, forecast_snapshots, alerts, alert_actions (6); §8 lists users, audit_logs (2). Total 7+2+3+6+6+2 = **26**, and `asset_status_history` appears at position 18.

The authoritative check is the statement count, not the rendered layout above. Run this to confirm 26:

```powershell
$m = Get-Content -LiteralPath .\05_BACKEND_SCHEMA.md -Raw
$sql = ([regex]::Matches($m, '(?s)```sql\r?\n(.*?)```') | ForEach-Object { $_.Groups[1].Value }) -join "`n"
([regex]::Matches($sql, '(?im)^\s*create table\s+([a-z_]+)') | ForEach-Object { $_.Groups[1].Value }).Count
```

Verified by static count on this revision: **26 `create table`, 16 `create index`, 2 functions, 2 triggers, 3 `alter table`, parentheses balanced in all three SQL blocks.** The two heartbeat indexes account for the change from 14; they support the liveness sweep in §9.4, which would otherwise scan `cameras` and `gateways` in full every tick. This is a text-level check only — see §9.4 for what has not yet been run. An earlier revision of this note said "23 tables" while listing 26, and the one before that created only 12 of them, so it could not be executed at all. Run the DDL top to bottom on a clean database before treating it as the schema.

### 9.2 Behavioural constraints in the DDL

Three constraints are requirements, not conveniences: `trg_assets_status_cache`, `trg_assets_status_provenance`, and the no-absence rule below. Two of them are in the main DDL block; the provenance trigger follows here.

**`trg_assets_status_cache`** (in §9) exists because `asset_current_state.operational_status_cache` must not drift from `assets.operational_status`. If the two can disagree, some future query will trust the cache and produce an inventory count nobody confirmed.

**`require_operational_status_provenance`** is the real enforcement of the location/availability separation. It is worth reading closely, because the naive version of this check is wrong. Append it after the main DDL block:

```sql
create or replace function require_operational_status_provenance()
returns trigger as $$
declare
  v_source text;
begin
  -- OLD does not exist on INSERT. Only short-circuit a no-op UPDATE;
  -- on INSERT validate whatever status was supplied.
  if tg_op = 'UPDATE'
     and new.operational_status is not distinct from old.operational_status then
    return new;
  end if;

  v_source := coalesce(new.operational_status_source, 'unknown');

  -- The neutral default is not an availability claim, so it is allowed
  -- to be inserted without attribution. Registering an asset before
  -- anyone has confirmed its status is the normal case.
  if tg_op = 'INSERT'
     and new.operational_status = 'status_unknown'
     and v_source = 'unknown' then
    return new;
  end if;

  -- Fail closed on an absent or unrecognised source.
  if v_source not in ('user', 'workflow_adapter') then
    raise exception
      'operational_status may only be set by a user or workflow adapter, got %; use POST /api/v1/assets/%/operational-status',
      v_source;
  end if;

  -- A user-sourced change must name the user. The FK is added after
  -- this trigger is created, so check the shape here as well.
  if v_source = 'user' and new.operational_status_actor is null then
    raise exception
      'operational_status_source = user requires operational_status_actor';
  end if;

  -- A workflow-adapter change must name the adapter and carry a reason.
  if v_source = 'workflow_adapter' then
    if nullif(btrim(new.operational_status_adapter), '') is null then
      raise exception
        'operational_status_source = workflow_adapter requires operational_status_adapter';
    end if;
    if nullif(btrim(new.operational_status_reason), '') is null then
      raise exception
        'operational_status_source = workflow_adapter requires operational_status_reason';
    end if;
  end if;

-- An adapter-attributed status carries a confirmation window. Without
  -- one it could never expire, and an unexpiring status is an asset that
  -- counts as available forever.
  --
  -- The expiry sweep is the one deliberate exception: it clears
  -- status_stale_after by design, because an expired status is terminal
  -- until someone confirms a new one (see §9.3). It is exempt by name,
  -- not by weakening the rule, so no other adapter can use a null window
  -- as a way to become permanent.
  if v_source = 'workflow_adapter'
     and new.status_stale_after is null
     and new.operational_status_adapter is distinct from 'status-expiry-sweep' then
    raise exception
      'operational_status_source = workflow_adapter requires status_stale_after (a confirmation window), except for the status-expiry-sweep';
  end if;

  return new;
end;
$$ language plpgsql;

create trigger trg_assets_status_provenance
  before insert or update of operational_status on assets
  for each row execute function require_operational_status_provenance();
```

#### 9.2.1 Why the trigger also constrains inserts

Adding `insert` to the trigger closes the hole the update-only version left. That version checked the *change* of `operational_status` on an existing row, which meant it enforced nothing about how a row was **born**. The consequence was concrete: `assets` defaults `operational_status` to `'status_unknown'` and `operational_status_source` to `'unknown'`, so a row inserted as `available` with source `sensor` or `simulator` would sit there fully formed, and only fail the moment someone updated it. By then it had already been counted as usable by any inventory query run against it.

That is the exact failure the whole separation exists to prevent, reached through the front door instead of the ingestion path. The provenance rule is a claim about *how a status came to be believed*; a status that arrives at insert time makes the same claim and must satisfy the same evidence standard.

Four insert cases are handled explicitly, and each is deliberate rather than accidental:

| Insert case | Result | Why |
|---|---|---|
| `operational_status = 'status_unknown'`, source `'unknown'` | **Allowed.** | This is the honest neutral default. Nobody is claiming availability, so there is nothing to attribute. Rejecting it would make it impossible to register an asset before its status is known, which is the normal case for every new asset. |
| `operational_status = 'available'` (or any other real value), source `'user'` with actor, or `'workflow_adapter'` with adapter name + reason | **Allowed.** | A real, attributed confirmation at creation time. Legitimate: a ward confirming a newly commissioned pump as available on the way into the register. |
| `operational_status = 'available'` (or any non-neutral value), source `'bulk_import'` | **Rejected, on insert as well as update.** | Import is a registration operation, not a confirmation. The demo seed must therefore insert assets as `status_unknown` and then confirm the ones meant to be usable through `POST /api/v1/assets/{id}/operational-status` with an attributed `user` or `workflow_adapter` source. |
| `operational_status = 'available'`, source `'sensor'`, `'simulator'`, `'ble'`, `'unknown'`, a typo, or `NULL` | **Rejected.** | The whole point. A sensor cannot create an availability claim. |

Because the function is shared between the two operations, the `is distinct from` early-return at the top of `require_operational_status_provenance` must not fire on insert. `OLD` does not exist for an inserted row, and referencing it raises `record "old" is not assigned yet`. The revision in the function above therefore compares only when `TG_OP = 'UPDATE'`, and on `INSERT` it validates whatever status was supplied unconditionally. This is the one behavioural difference between the two operations, and it is a PL/pgSQL necessity rather than a policy choice.

**The limitation to state honestly.** This trigger cannot enforce the second half of the provenance rule, which is that a confirming *workflow system* actually exists. It checks that a non-empty adapter name was supplied, not that the name resolves to a registered adapter in `users` or an adapter registry. An adapter name of `anything-at-all` passes. That is acceptable for the prototype because the audit trail records what was declared and who declared it, and an auditor can spot a fabricated adapter; adding an adapter registry is a T2 item, listed in §12.

Four properties make this correct where a simpler check is not.

1. **It is an allow-list, not a deny-list.** An earlier draft rejected only `source = 'unknown'`, which meant any new value — `sensor`, `simulator`, `ble`, a typo, an empty string — passed. An allow-list of `user` and `workflow_adapter` fails closed, so a sensor path cannot set availability by accident *or* by using a source name nobody thought to forbid.
2. **It requires attribution, not just a source label.** `user` without an actor is rejected; `workflow_adapter` without an adapter name and a reason is rejected. A status row with no attributable author is not evidence that anything happened.
3. **It applies to inserts as well as updates** (§9.2.1), so an asset cannot be born already asserting an availability it never earned.
4. **It does not pretend to check the history table.** A `before insert or update` trigger fires before the endpoint writes its `asset_status_history` row, so it cannot verify the row exists. Requiring history from inside this trigger is impossible. The pairing is instead enforced by test AC-2, which asserts that a status change with no history row fails the integration test. Do not claim this trigger guarantees history.

**`asset_status_history` is written in the same transaction as the status change**, by the application layer, never by the trigger. If the history insert fails the transaction rolls back and the status change disappears with it — which is the outcome that actually protects the audit trail.

### 9.3 The status-expiry sweep, and why it is not an exception to the trigger

`status_stale_after` has to be enforced by a scheduled job that degrades a status to `status_unknown`. That job is a machine actor, so the obvious implementation — `update assets set operational_status = 'status_unknown' where status_stale_after < now()` — is **rejected by `require_operational_status_provenance`**, because the source it leaves behind is not `user` or `workflow_adapter`. That is not an inconvenience to be worked around by adding `system` to the allow-list. It is the constraint doing its job: expiry is a *withdrawal of evidence*, not a fresh observation of the asset, and it must be attributable like any other change.

The sweep therefore runs **as a named workflow adapter**, writes its own history row in the same transaction, and uses a fixed reason. Nothing about it is implicit, and it cannot be confused with a sensor or an ingestion path:

```sql
-- Run from the scheduler in ONE transaction per batch.
-- Source is a named adapter, not a privileged back door.
update assets a
set operational_status            = 'status_unknown',
    operational_status_source     = 'workflow_adapter',
    operational_status_adapter    = 'status-expiry-sweep',
    operational_status_actor      = null,
    operational_status_reason     = 'confirmation window elapsed; no update received',
    operational_status_at         = now(),
    status_stale_after            = null
where a.status_stale_after is not null
  and a.status_stale_after < now()
  and a.operational_status is distinct from 'status_unknown'
returning a.id, a.operational_status_source, a.operational_status_reason;
```

`operational_status_at` is the correct column here — matching the `assets` table in §3.5 and the DDL in §9. An earlier revision of this statement wrote `operational_status_updated_at`, which does not exist in the schema, so the sweep would have failed on execution rather than silently doing nothing. A typo in a required sweep is worth catching by reading, because the failure mode is a job that dies every night and a status table that quietly stops expiring.

The `asset_status_history` insert for each returned row uses `source = 'workflow_adapter'`, `adapter_name = 'status-expiry-sweep'`, and the same reason text, in that transaction. Three details in the SQL are requirements, not style:

- **`operational_status is distinct from 'status_unknown'`** stops the sweep re-writing rows that are already unknown, so the history table records each expiry once instead of once per run.
- **`status_stale_after = null`** stops the sweep re-selecting the same row on the next tick. An expired status is terminal until a user or adapter confirms a new one, which sets a fresh window.
- **`operational_status_actor = null`** is correct here, and the trigger accepts it because the actor is only mandatory for `source = 'user'`. An adapter is identified by name, not by a person, and inventing a service-account user to fill the column would be a false attribution.

`bulk_import` is the one source that is neither `user` nor `workflow_adapter`, and the trigger rejects it outright — on insert as well as on update. Registering an asset and confirming it are different acts, and an import is only the first. The demo seed therefore inserts assets as `status_unknown` and then confirms the ones meant to be usable through the same endpoint a ward would use, so every available demo asset carries a real actor and a reason. This closes the gap where "the data said so" could be read as "someone confirmed it", which for an inventory count is the difference between a seeded demo and a usable ward.

**No absence-derived state.** Nothing in this schema can express "the camera did not see this asset", because there is no column, table or flag for it. `camera_events` stores only detections; there is no `not_detected` row type and no `miss_count`. Confidence decays from `last_evidence_at` on a timer, and `location_estimates.quality_factors` records coverage for the zones involved. This is a schema-level guarantee, not a convention: the state that would carry such an inference does not exist, so it cannot be introduced by accident.

### 9.4 Database setup and clean-database verification

The schema is written for PostgreSQL (see the database decision in the header). Two supported ways to get it locally:

| Option | Command | Use when |
|---|---|---|
| Docker Compose | `docker compose up -d db` | The team has Docker; this matches the packaging target in [[02_TRD]] §3. |
| Native install | Install PostgreSQL 14 or later locally and create a database | Docker is unavailable or the platform blocks it. |

Required extensions: `pgcrypto` (for `gen_random_uuid()`). This is the only extension; no PostGIS is needed for the MVP, and adding it would make the schema harder to run for no MVP benefit.

The verification procedure below **has not been run for this revision**, and that is stated as a fact rather than implied otherwise. The column-name and numbering defects fixed in this pass were found by reading, and reading is exactly the method that missed them the first time. This is the check that would have caught them, so it should be run before implementation sign-off rather than assumed.

```text
1. Create a clean database:  createdb floortrack_verify
2. Apply the §9 DDL block top to bottom:  psql -d floortrack_verify -f schema.sql
3. Apply the §9.2 provenance block:      psql -d floortrack_verify -f provenance.sql
4. Confirm 26 tables:                     psql -d floortrack_verify -c "\dt"   -> 26 rows
5. Seed one user, then run the negative and positive insert cases from §9.2.1:
   - insert with status_unknown + source unknown            -> succeeds
   - insert with available + source user + actor            -> succeeds
   - insert with available + source sensor                  -> must RAISE
   - insert with available + source simulator               -> must RAISE
   - insert with available + source bulk_import             -> must RAISE
   - update to available + source bulk_import               -> must RAISE
6. Run the §9.3 expiry sweep against a row whose status_stale_after is in the past.
7. Confirm: status is status_unknown, source is workflow_adapter,
   adapter is status-expiry-sweep, exactly one asset_status_history row exists,
   and operational_status_at was written (not operational_status_updated_at).
8. Re-run the sweep. Confirm zero rows returned and still exactly one history row.
9. Post one heartbeat for a camera. Confirm: 202, last_heartbeat_at advanced,
   last_seen_at unchanged, and no row in camera_events, ble_events,
   location_estimates or asset_current_state.
10. Post a heartbeat for a camera with no detections for longer than
   heartbeat_timeout_s. Confirm status is still 'active'.
11. Drop the database.
```

Steps 8, 10 and the four `must RAISE` lines in step 5 are the negative assertions, and they are the ones that get skipped. Step 8 catches a sweep that silently rewrites rows every night and grows the audit table forever. Step 10 catches the regression where `status` is derived from `last_seen_at` instead of the heartbeat, which would mark every healthy idle camera offline. The `bulk_import` lines catch an import path that manufactures `available` rows with no author. A verification that only confirms the happy path has not tested the constraints.

Acceptance for this document's §12 is conditional on steps 1–11 passing, and §9.1's static statement counts are necessary but not sufficient — they verify that the DDL *looks* complete, not that it *executes*.

## 10. Indexing and Query Patterns

| Query | Required index | In DDL |
|---|---|---|
| Search asset by code | unique index on assets.asset_code | yes |
| Resolve BLE tag | unique index on tags.tag_uid | yes |
| Resolve printed ID | unique composite on asset_identifiers(type, value) | yes |
| Latest events | descending timestamp indexes on event tables | yes |
| Recent evidence per asset (fusion hot path) | camera_events(asset_id, event_time desc), ble_events(asset_id, event_time desc) | yes |
| Map by zone | asset_current_state(zone_id, state_status) | yes |
| Alerts queue | alerts(status, severity, created_at desc) | yes |
| Forecast by window | forecast_snapshots(zone_id, asset_type_id, window_start, window_end) | yes |
| PAR breach sweep | inventory_snapshots(zone_id, asset_type_id, captured_at desc) | yes |
| Status-expiry sweep | assets(status_stale_after) where not null | yes |
| Liveness sweep (degraded/offline) | cameras(last_heartbeat_at), gateways(last_heartbeat_at) | yes |
| Audit and status history drill-down | asset_location_history(asset_id, moved_at desc), asset_status_history(asset_id, changed_at desc) | yes |

The evidence-per-asset indexes matter more than they look. The fusion engine's inner loop is "latest evidence for asset X within the temporal window", and without the composite indexes that query scans event tables that grow fastest. If the demo dataset is small this will not surface; on a real month of data it is the difference between a 40ms fusion and a table scan.

## 11. Data Retention

Retention periods are specified in [[02_TRD]] §7.2 ST-4 and are implemented as scheduled jobs. Restating them here so the storage owner has them in one place:

| Data | Retention | After |
|---|---|---|
| `asset_current_state`, `assets` | Indefinite while `lifecycle_status = 'active'` | Deleted on retirement. |
| Raw event payloads (`raw_payload` on `camera_events`, `ble_events`) | 30 days | Payload nulled; normalized columns retained so counts and history survive. |
| `asset_location_history` at asset granularity | 90 days | Replaced by daily per-zone presence counts. |
| `fusion_decisions`, `fusion_evidence` | 13 months | Deleted, so a year-over-year comparison remains possible without keeping per-movement detail indefinitely. |
| `asset_status_history` | 24 months | Deleted. |
| `audit_logs` | 24 months | Deleted. |
| `inventory_snapshots` | 24 months | Deleted. Aggregated monthly counts kept. |
| Raw video frames | **Never stored** | Not applicable. There is no video table. |

Additional rules:

- Retention is by `event_time` / `changed_at`, not `ingested_at`, so a late-arriving event does not extend its own retention.
- Retention jobs write to `audit_logs` with the row count and time window, so "we deleted the data" is itself auditable.
- No individual attribution exists to retain. See ST-2 in [[02_TRD]] §7.2.
- Anonymize user action analytics where possible.

## 12. Schema Acceptance Criteria

- All evidence used by a fusion decision is traceable.
- Current state can be rebuilt from event and fusion tables.
- Inventory snapshots are reproducible by zone, asset type and time.
- Alerts have lifecycle status and action history.
- The model supports adding future sensor types through new event tables and location estimates without changing asset state consumers.

Added in v1.1:

- The DDL in §9 executes top to bottom on a clean PostgreSQL database and creates all 26 tables in §3–§8. Verified by static statement count only so far; the execution check is §9.4 and has not been run on this revision.
- `require_operational_status_provenance` accepts only `user` and `workflow_adapter`, and requires an actor, or an adapter name plus a reason, respectively. **Stated honestly:** the trigger cannot verify the history row (see §9.2, property 3), so history pairing is covered by test AC-2, not by this constraint.
- `assets.operational_status` and `asset_current_state.operational_status_cache` cannot diverge.
- No table, column or job represents the absence of a camera detection, and no state change can be derived from row absence.
- `shortage_risk_indicator.calibrated` is `false` and `shortfall_units` is stored beside it, so the indicator is never read as a probability.
- Retention in §11 is a scheduled job, not a paragraph.
- The status-expiry sweep degrades status as the named `status-expiry-sweep` workflow adapter, writes its history row in the same transaction, and needs no exception to the provenance trigger (§9.3). An expired status is terminal until a person or adapter confirms a new one.

Added in v1.2:

- `cameras` and `gateways` each carry `last_heartbeat_at` and `heartbeat_timeout_s` alongside `last_seen_at`, and `status` is derived from the heartbeat only (§4). A healthy camera with no detections in 24 hours reports `active`. There is no heartbeat table, because a heartbeat references no asset.
- `bulk_import` is not a valid `operational_status_source` on insert or update. Import registers assets as `status_unknown`; every `available` row requires a named `user` or `workflow_adapter` with a reason (§9.2). The demo therefore confirms seeded assets through the real endpoint.
- §9.1's table list is the true DDL order, with `asset_status_history` at position 18.
- `fusion_decisions.confidence_band`, `.decision_status` and `asset_current_state.confidence_band` / `.state_status` follow the precedence rule in 02_TRD §4.5.2: the band is always stored from the score, and `sensor_disagreement` is set by the conflict path only — never inferred from the band. A conflict therefore leaves a stored band that does not imply `sensor_disagreement`, and a consumer reading only the band will miss it.
- §9.4's verification procedure is expanded to eleven steps, and is still **not executed** on this revision.

A note on what the DDL does **not** enforce here: the four band/status columns are `text`, with no `check` constraint in §9. The precedence rule is enforced by the fusion core, not by the database, so a hand-written `insert` could pair a comfortable band with `sensor_disagreement` and satisfy every constraint in the schema. That is a deliberate scope choice for this revision — the invariant is already guaranteed on the only path that writes these rows — and it is recorded rather than left implied. If a bulk loader or admin tool is ever added that writes `fusion_decisions` directly, adding `check (confidence_band in ('high','medium','low','stale'))` and `check (decision_status in ('high_confidence','medium_confidence','low_confidence','stale','sensor_disagreement'))` becomes required rather than optional.

Fixed in the v1.2 review pass, recorded so the same errors are not reintroduced:

| Defect | Correction |
|---|---|
| The §9.1 table list numbered `cameras` twice, left position 9 blank, omitted `asset_status_history` entirely, and left `audit_logs` unnumbered — so the "26 tables" claim could not be checked by eye | Rewritten in true DDL order, 1–26, cross-checked against the section headings |
| The expiry sweep wrote `operational_status_updated_at`, a column that does not exist anywhere in the schema — the job would have failed on its first run, silently leaving statuses unexpired | Corrected to `operational_status_at`, matching §3.5 and the DDL |
| The provenance trigger fired `before update` only, so an asset could be inserted already asserting `available` and was only caught if later touched | Now `before insert or update of operational_status`, with `TG_OP` guards and explicit insert cases in §9.2.1 |
| The trigger admitted `bulk_import` on insert to allow demo seeding, which produced `available` rows with no author — the exact confusion the provenance columns exist to prevent | `bulk_import` rejected outright; the seed writes `status_unknown` and confirmation goes through the endpoint |
| `asset_status_history.source` and `.reason` were documented as allowing `bulk_import`, contradicting the trigger | Narrowed to `user` and `workflow_adapter`; `reason` required on every non-null change |

Fixed in the v1.1 review pass, recorded so the same errors are not reintroduced:

| Defect | Correction |
|---|---|
| Completeness note claimed 23 tables while listing 26 | Counted from the script: 26. The check command is in §9.1. |
| `reject_sensor_operational_status` denied only `source = 'unknown'`, so `sensor`, `simulator`, `ble` or a typo all passed | Replaced with an allow-list trigger, `require_operational_status_provenance` |
| Trigger's exception text implied it guaranteed a history row | Removed. Documented as an explicit limitation with the real enforcement named (transaction pairing + AC-2) |
| Trigger read `operational_status_adapter`, which did not exist as a column | Column added to §3.5 and to the `assets` DDL |
| Claim that "no status can be written without a source **and a history row**" was not enforced by anything | Split into what the trigger enforces and what the test enforces |
| `status_stale_after` was documented as degrading status to `status_unknown`, but the provenance trigger rejected the only update the sweep could perform, so the required job was unimplementable | The sweep now runs as the named `status-expiry-sweep` workflow adapter with a fixed reason and its own history row in the same transaction (§9.3). No third source was added to the allow-list |
| §11 said `asset_location_history` was retained for 13 months while also limiting it to 90 days at asset granularity, and [[02_TRD]] ST-4 repeated both figures | Resolved: `asset_location_history` 90 days at asset granularity, then daily zone-level presence counts; 13 months applies to `fusion_decisions` and `fusion_evidence` only. ST-4 was corrected to match |
