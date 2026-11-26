# App Flow / Project Flow Document — FloorTrack AI

**Project:** FloorTrack AI  
**Category:** Software-only hospital asset intelligence prototype  
**Version:** 1.2  
**Date:** 2026-09-05  
**Revised:** 2026-10-06  
**Prepared for:** Product, engineering, design and implementation teams  

> Scope principle: Build the intelligence layer for real. Simulate the physical sensors honestly. Do not simulate software decision-making.

> **Canonical contract.** Endpoint paths and payload field names are defined in [[02_TRD]] §5. Operational-status changes use `POST /api/v1/assets/{asset_id}/operational-status`. Where this document shows an older path or field name, the TRD wins.

---


## 1. Purpose

This document explains how data, users and project work move through FloorTrack AI. It combines application runtime flows with development/project execution flows so product, design and engineering teams can align around the same operating model.

## 2. Runtime Application Flow

```text
 1. Simulator or future hardware adapter emits event
 2. API validates event schema and stores raw evidence
 3. Normalizer resolves IDs and standardizes fields
 4. Localization estimates candidate zone/coordinate
 5. Fusion core combines BLE and camera evidence
 6. Asset LOCATION state and history are updated
 7. Inventory and forecast engines recompute affected zones
 8. Alert engine evaluates PAR, shortage, sensor-health and coverage rules
 9. Dashboard refreshes map, tables and alert queues
10. User sets AVAILABILITY, accepts, dismisses or completes an action
11. Audit log records the action and optional webhook is dispatched
```

Steps 6 and 10 are different flows and stay separate. Step 6 is written by the fusion engine from sensor evidence. Step 10 is written by a person or a workflow system, and it changes a different set of fields. Note what is **not** in this list: nothing writes availability, and nothing derives a state change from the absence of an event.

## 3. Data Flow Detail

### 3.1 Camera Event Flow

```text
Camera simulator / edge adapter
→ POST /api/v1/events/camera
→ Validate camera_id, zone_id, timestamp, model.confidence
→ Reject unknown cameras (quarantine; never auto-register)
→ Resolve printed asset_identifier to asset_id
→ Store event as positive observation evidence
→ Create camera candidate location
→ Fusion core compares with recent BLE evidence
→ Update asset_current_state LOCATION fields only
→ Push dashboard update
```

A non-detection never enters this flow. There is no payload for "asset not seen", because a camera that saw nothing has not established that the asset did not pass. The legitimate output of a silent camera is a coverage figure for the Admin screen, produced by the sensor-health path in §3.5, not an asset state.

### 3.2 BLE Event Flow

```text
BLE simulator / gateway adapter
→ POST /api/v1/events/ble   (one tag, all gateways that heard it)
→ Validate tag_id, gateway ids and RSSI values
→ Resolve tag_id to asset_id
→ Estimate per-gateway distance from RSSI
→ Weighted Centroid Localization (server-side; client cannot supply x/y)
→ Assign candidate zone from floor geometry
→ Fusion core compares with recent camera evidence
→ Update asset_current_state LOCATION fields only
→ Recompute inventory status
```

### 3.3 Operational Status Flow

Availability runs on its own path, and no sensor touches it.

```text
User action (UI) or external workflow adapter (cleaning, nurse-call, CMMS)
→ POST /api/v1/assets/{asset_id}/operational-status
→ Authenticate and check role
→ Validate status value; require a reason unless source is bulk_import
→ UPDATE assets.operational_status + source/actor/reason/at
→ Trigger mirrors operational_status_cache on asset_current_state
→ INSERT asset_status_history row (actor, adapter, reason, expires_at)
→ INSERT audit_logs row (before/after)
→ Recompute inventory snapshots for that zone and asset type
→ Zone PAR status and any open PAR alert are re-evaluated
```

Rules enforced on this path:

- The ingestion endpoints cannot reach it, and the storage layer enforces this independently of the API code: the trigger `require_operational_status_provenance` in [[05_BACKEND_SCHEMA]] §9.2 accepts only `user` and `workflow_adapter` as sources. It is an allow-list, so an accidental sensor-side write fails loudly whether it declares `sensor`, `simulator`, `ble` or nothing at all, instead of quietly producing an inventory number nobody confirmed.
- A scheduled sweep moves any status past `status_stale_after` to `status_unknown`. Assets in that state are excluded from usable counts and are never proposed as transferable. "We do not know" must not be silently promoted to "available". The sweep is itself a write on this flow and obeys the same rule: it runs as the named `status-expiry-sweep` workflow adapter with a fixed reason and its own history row, so expiry is attributable and is never mistaken for a fresh observation ([[05_BACKEND_SCHEMA]] §9.3).
- This flow never modifies `asset_current_state.zone_id`, x, y, confidence or freshness. A location and its availability change for different reasons, at different times, and by different actors.
- Bulk status updates are allowed from an adapter but not from the UI list view, where a mis-click would change dozens of assets unreviewably. Re-running the seed import is not a way to confirm a status either: `bulk_import` is rejected outright by the provenance trigger, so an import can only register assets as `status_unknown`.

### 3.4 Demand/Forecast Flow

```text
Seeded admission/procedure demand
→ POST or load demand_events
→ Aggregate by zone, asset_type and time window
→ Combine with current usable inventory (from operational_status, not location)
→ Calculate shortage risk indicator
→ Store forecast_snapshot with shortfall_units, indicator, band, calibrated=false
→ Show risk cards and generate alerts if threshold crossed
```

Demand rows carry their `source`. Simulated demand and hospital-adapter demand are never mixed in one forecast, because a simulated demand curve beside real inventory counts produces an indicator that looks measured and is not.

### 3.5 Sensor Health / Coverage Flow

```text
Device (camera or gateway)
→ POST /api/v1/sensors/{id}/heartbeat every heartbeat_timeout_s / 2
→ Update last_heartbeat_at only; no event row, no asset reference
→ Liveness is proven. Detection still requires a real asset observation

Scheduled sweep
→ Compare last_heartbeat_at against heartbeat_timeout_s (not last_seen_at)
→ UPDATE sensors.status to degraded, or offline past 2 × timeout
→ Emit sensor_offline alert naming the device and its last heartbeat time
→ Mark dependent zones as reduced coverage
→ Confidence there decays through normal staleness, not a special penalty
→ No asset is marked missing, non-compliant or unaccounted for
```

The two signals are separate all the way through, and the sweep keys on `last_heartbeat_at`. A camera in a quiet corridor has no detections but recent heartbeats, so it stays `active`. Reading liveness off `last_seen_at` instead would mark healthy idle devices offline — and the only way to avoid the false alarm would be to stop reporting the real outage. See [[02_TRD]] §4.9.

### 3.6 Alert Flow

```text
Inventory, forecast or sensor-health condition detected
→ Generate alert candidate
→ Deduplicate by zone + asset type + alert type + window
→ Assign severity
→ Reject prohibited wording in title/message (ST-8)
→ Store alert with requires_confirmation = true
→ Optionally dispatch webhook
→ User action updates alert status
→ Audit log records action
```

## 4. User Journey Flows

### 4.1 Nurse: Find Available Equipment

| Step | User action | System response |
|---|---|---|
| 1 | Opens Nurse Map | Loads floor map and latest active assets. |
| 2 | Searches “infusion pump” | Returns ranked available pumps. |
| 3 | Selects P-042 | Highlights zone and opens detail drawer. |
| 4 | Checks confidence | Shows “BLE + Camera agree” or a warning. Never shows a bare percentage. |
| 5 | Checks availability | Availability shown separately from location, with its source and timestamp. |
| 6 | Retrieves asset | Optional “Found” action improves audit signal. |

### 4.2 Nurse or Supervisor: Set Availability

| Step | User action | System response |
|---|---|---|
| 1 | Opens asset detail or the PAR table | Location and availability shown as two separate fields. |
| 2 | Taps the availability field | Enters the status endpoint; a reason is requested. |
| 3 | Confirms the status and reason | Status, source, actor and timestamp written; history row and audit row created. |
| 4 | Zone inventory recomputes | PAR status and open alerts for that zone re-evaluate. |
| 5 | Later, no confirmation arrives | Status degrades to `status_unknown` and the asset leaves usable counts. |

There is no sensor-driven counterpart to this flow. Nothing in steps 1–5 can be triggered by a camera or gateway event.

### 4.3 Supervisor: Balance Inventory

| Step | User action | System response |
|---|---|---|
| 1 | Opens Inventory | Shows ward/type PAR summary. |
| 2 | Filters high risk | Shows deficit rows and active alerts. |
| 3 | Opens recommendation | Shows source zone, target zone and asset candidates. |
| 4 | Accepts transfer | Alert changes to accepted and webhook/action log is created. |
| 5 | Completes transfer | Inventory status recomputes after movement events. |

### 4.4 Biomedical Engineer: Retrieve Maintenance Asset

| Step | User action | System response |
|---|---|---|
| 1 | Opens Maintenance view | Lists assets due for service. |
| 2 | Selects asset | Shows current location, confidence and history. |
| 3 | Sends work order | CMMS adapter or mock webhook logs request. |
| 4 | Marks retrieved | Status changes and audit trail records action. |

### 4.5 Admin: Run Demo Scenario

| Step | User action | System response |
|---|---|---|
| 1 | Opens Admin Simulator | Shows available scenarios. |
| 2 | Chooses baseline/conflict/shortage scenario | Seeds deterministic event plan. |
| 3 | Starts playback | Simulators post to real APIs, and each simulated device also posts heartbeats on its own interval. |
| 4 | Monitors health | Event count, unresolved events, and device liveness update. Liveness is read from heartbeats; a device with no detections stays `active`. |
| 5 | Exports validation | Scenario result report is generated, carrying the qualifier in §9.1 of [[02_TRD]]. |

## 5. Two Separate State Machines

Location and availability are independent. They have different inputs, different writers and different failure modes, and no transition crosses between them.

### 5.1 Location state (written by the fusion engine)

```text
unknown
  ├─ evidence_received → located_low_confidence
  ├─ strong_single_source → located_medium_confidence
  ├─ ble_camera_agree → located_high_confidence
  ├─ non_adjacent_conflict → sensor_disagreement
  ├─ evidence_timeout → stale_last_known
  ├─ manual_override → manually_verified
  └─ retired/decommissioned → retired
```

The three `located_*` states are entered from the band, and `sensor_disagreement` is entered from the conflict path — it is not one of the three. That is the same precedence rule as [[02_TRD]] §4.5.2, expressed as states rather than as fields: `non_adjacent_conflict` leads to `sensor_disagreement` at any band, so the machine has no transition *into* a conflict state that depends on how high the score was.

| State | Meaning | Entered from | UI behavior |
|---|---|---|---|
| unknown | No usable evidence yet | — | Hidden by default or shown in admin. |
| located_low_confidence | Band `low` (0.30–0.54) or below | Score band | Warning marker and candidate zones. |
| located_medium_confidence | Band `medium` (0.55–0.79), including all single-modality results | Score band | Amber marker. |
| located_high_confidence | Band `high` (0.80–1.00), which requires two agreeing sources | Score band | Green marker. |
| sensor_disagreement | Sources conflict, at any band | Conflict path, **not** the score band | Verification banner and split marker, per §3.2. |
| stale_last_known | Location evidence expired | Timeout, not a score | Grey marker and stale label. |
| manually_verified | Human-confirmed override | User action | Blue check marker with expiry. |
| retired | Asset removed from active tracking | Asset lifecycle | Not counted as usable. |

`stale_last_known` is entered on a timeout rather than on the `stale` band, and the two are related but not identical. A score below 0.30 still has evidence behind it — old evidence — so it is a location with a band of `stale`. `stale_last_known` is the state after the retention window has passed and there is nothing left to band. [[02_TRD]] §4.5.3 uses the word `stale` for the band; this machine uses `stale_last_known` for the state, so the same word does not name two different things on this page.

Two transitions are deliberately absent from this machine:

- **No `evidence_expired → missing`.** Evidence expiring is not an asset disappearing. It produces `stale_last_known`, which says what it means: the last known position is old.
- **No `no_camera_event → not_seen`.** There is no such transition, because there is no such event. Camera silence is handled by the sensor-health flow in §3.5 and never reaches this machine.

### 5.2 Operational status (written by a user or workflow adapter)

```text
status_unknown  (default, and the state after status_stale_after elapses)
  ├─ user confirms            → available
  ├─ user confirms            → in_use
  ├─ cleaning system reports  → cleaning
  ├─ CMMS reports             → maintenance
  ├─ user reports             → out_of_service
  └─ ward reports             → missing
```

| Status | Meaning | Counts as usable? |
|---|---|---|
| status_unknown | Nobody has confirmed availability | **No.** Excluded from usable counts and from transfer suggestions. |
| available | Confirmed ready for use | Yes |
| in_use | Assigned or in active use | Only where the local PAR config sets `include_in_use = true` |
| cleaning | In the wash/decontamination cycle | No |
| maintenance | Under biomedical service | No |
| out_of_service | Failed or withdrawn from service | No |
| missing | Reported lost by a person | No, and raises a human-owned investigation, not a sensor inference |

This machine is not reachable from §5.1. An asset can sit in `located_high_confidence` and `status_unknown` at the same time, which is the normal state of a well-configured deployment and the state the demo should show.

## 6. Project Delivery Flow

```text
Discovery → Requirements → Architecture → Data Model → API Contracts → Algorithm Prototype → UI Prototype → MVP Integration → Validation → Demo/Release
```

### 6.1 Discovery

Inputs:
- Existing idea documents, research notes and project synopsis.
- Target personas and hospital asset categories.
- Software-only boundary and demo expectations.

Outputs:
- PRD, TRD, UI/UX plan, app flow, backend schema and implementation plan.

### 6.2 Architecture and Contracts

Activities:
- Define services and modules.
- Create OpenAPI schemas.
- Define event payloads and database tables.
- Decide seed data and floor map structure.

Exit criteria:
- API contracts support camera, BLE, assets, floors, inventory, forecasts and alerts.
- Database schema supports reproducible fusion decisions.

### 6.3 Algorithm Prototype

Activities:
- Implement WCL localization.
- Implement candidate zone assignment.
- Implement fusion decision table and confidence formula.
- Create deterministic scenario tests.

Exit criteria:
- Agreement, conflict, stale and single-source scenarios produce expected states.

### 6.4 UI Prototype

Activities:
- Build static screens for nurse map, inventory, forecast and admin health.
- Use seeded data first, then connect APIs.
- Validate microcopy and confidence indicators.

Exit criteria:
- User can search and inspect a selected asset.
- PAR deficit and conflict states are visible.

### 6.5 MVP Integration

Activities:
- Connect frontend to backend.
- Run simulators into real APIs.
- Persist state and history.
- Trigger alerts and display live updates.

Exit criteria:
- End-to-end demo works from simulator event to UI and alert.

### 6.6 Validation and Demo

Activities:
- Run baseline scenario, conflict scenario, below-PAR scenario and forecast scenario.
- Compare expected outcomes to actual state.
- Prepare judge/client demo script.

Exit criteria:
- Validation report confirms all acceptance tests pass.

## 7. MVP Demo Scenarios

| Scenario | Purpose | Expected visible outcome |
|---|---|---|
| Baseline tracking | Demonstrate normal asset movement | Map updates asset from corridor to Ward 4A. |
| BLE-camera agreement | Demonstrate high confidence | Asset marker becomes high confidence with explanation. |
| Signal bleeding conflict | Demonstrate honesty | Sensor disagreement alert appears. |
| Camera occlusion | Demonstrate graceful degradation | BLE-only medium confidence state appears. |
| PAR deficit | Demonstrate workflow | Ward below-PAR alert and transfer recommendation. |
| Predictive shortage | Demonstrate intelligence | 24–48h risk card with explanation. |
| Maintenance retrieval | Demonstrate CMMS path | Due asset appears with location and work order action. |
| Availability set by user | Demonstrate the location/availability split | Status changes with source and timestamp; zone inventory recomputes; location untouched. |
| Sensor goes silent | Demonstrate coverage honesty | Coverage-gap banner naming the device; confidence decays; **no asset marked missing**. |

## 8. Dependencies

| Dependency | Required for MVP? | Notes |
|---|---|---|
| Physical BLE tags | No | Replaced by simulator. |
| Physical cameras | No | Replaced by camera event simulator. |
| Hospital floor plan | Seeded version yes | Use JSON/SVG demo floor. |
| Slack/Teams credentials | No | Mock webhook log acceptable. |
| CMMS credentials | No | Adapter contract and mock log acceptable. |
| Production auth provider | No | Demo RBAC can be seeded. |
| PostgreSQL | **Required** | The canonical schema in [[05_BACKEND_SCHEMA]] uses `jsonb`, `timestamptz` and PL/pgSQL. There is no SQLite fallback. |

## 9. Handoff Checklist

- [ ] PRD approved.
- [ ] TRD approved.
- [ ] UI/UX wireframes approved.
- [ ] API contracts drafted.
- [ ] Database schema reviewed.
- [ ] Seed floor plan and asset inventory created, with availability left as `status_unknown` by the seed itself.
- [ ] Algorithm tests written.
- [ ] Simulators post to real endpoints, including heartbeats.
- [ ] Dashboard connected to API.
- [ ] Demo scenarios documented.
- [ ] Operational-status endpoint implemented with source, actor, reason and history, and proven unreachable from ingestion.
- [ ] Availability staleness sweep implemented and tested.
- [ ] Coverage-gap path implemented; verified that no asset state derives from camera absence.
- [ ] Heartbeat endpoint live; device `status` derived from `last_heartbeat_at` only, and a healthy idle device verified to stay `active`.
- [ ] UI shows band words, not bare percentages, for confidence and shortage indicator.
- [ ] Prohibited-wording check running on alert titles and messages.
- [ ] Every validation number carries the qualifier from §9.1 of [[02_TRD]].
