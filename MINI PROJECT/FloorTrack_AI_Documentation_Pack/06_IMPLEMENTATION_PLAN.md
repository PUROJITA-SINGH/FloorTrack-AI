# Implementation Plan — FloorTrack AI

**Project:** FloorTrack AI  
**Category:** Software-only hospital asset intelligence prototype  
**Version:** 1.2  
**Date:** 2026-09-05  
**Revised:** 2026-10-06  
**Prepared for:** Product, engineering, design and implementation teams  

> Scope principle: Build the intelligence layer for real. Simulate the physical sensors honestly. Do not simulate software decision-making.

> **Canonical contracts.** Endpoint paths and payloads: [[02_TRD]] §5. Executable schema: [[05_BACKEND_SCHEMA]]. State machines and UI wording: [[03_UI_UX_DESIGN]]. This plan schedules work against those contracts; it does not define interfaces, and where it did define them differently in v1.0, those definitions are superseded.

> **Runway and scope.** This document is the **4-week T2** runway of the scope ladder in §18.3 of [[FloorTrack_AI_Detailed_Solution (3)]]. It is not the 36-hour T0 demo plan and not the 3-week T1 build plan; those are in §18.4 and [[FloorTrack_AI_Timeline_Checklist]]. The milestones below are T2 because they include multi-zone coverage, WebSockets and adapters. MVP scope within a runway is **one floor, one asset type** — see §1.1.

---

## 1. Implementation Strategy

Build a credible software-only MVP in iterative milestones. The first priority is a reliable end-to-end vertical slice: seed assets and floor plan, ingest simulated BLE/camera events through real APIs, compute fused asset state, and display it on a searchable map. After the vertical slice works, add inventory/PAR workflows, forecasts, alerts, admin diagnostics and validation scenarios.

### 1.1 Scope ladder and MVP boundary

Three horizons appear across this project's documents. They are the same ladder at different runways, not three different commitments.

| Tier | Horizon | Plan | Must work |
|---|---|---|---|
| **T0** | 36 hours | §18.4 of [[FloorTrack_AI_Detailed_Solution (3)]] | One floor, infusion pumps, BLE-only location, one camera-confirmed scenario, map, search, one PAR alert |
| **T1** | 3 weeks | [[FloorTrack_AI_Timeline_Checklist]] | T0 plus camera/BLE fusion with conflict handling, operational-status write path, imbalance recommendation, shortage indicator, validation harness |
| **T2** | 4 weeks | this document | T1 plus multi-zone and adapter support, WebSocket updates, mock webhook delivery, validation script, OpenAPI hardening |

**MVP boundary for the T2 runway: floor 1, infusion pumps only.** Every milestone below is scoped to that. Multi-floor, multi-asset-type and phase/AoA work are explicitly T2 stretch items — which means they are optional within this runway too, and are marked as such.

The rule that keeps this honest: **a tier is complete when its own gate passes, and a partially built higher-tier feature does not count toward a lower one.** Milestone effort does not get double-counted across tiers.

---

## 2. Team Roles

| Role | Responsibilities |
|---|---|
| Product owner | Requirements, acceptance criteria, demo narrative. |
| Backend engineer | API, database, localization, fusion, alerts and integrations. |
| Frontend engineer | Dashboard UI, map, search, inventory and admin screens. |
| Data/algorithm engineer | WCL, confidence scoring, validation scenarios, forecasting formula. |
| QA/test engineer | API tests, algorithm tests, UI smoke tests, scenario validation. |
| Designer | Wireframes, visual system, accessibility and clinical workflow clarity. |

For a solo build, the same developer can execute all roles using this sequence.

## 3. Milestone Roadmap

### Milestone 0 — Repository and Developer Setup (0.5–1 day)

Deliverables:
- Monorepo structure.
- Docker Compose or local scripts.
- Environment example file.
- Lint/test configuration.

Tasks:
- Create `/backend`, `/frontend`, `/simulators`, `/docs` directories.
- Set up FastAPI or selected backend framework.
- Set up React/TypeScript frontend.
- Add database migrations.
- Add README quickstart.

Acceptance criteria:
- Developer can start API and frontend locally.
- Health endpoint returns OK.

### Milestone 1 — Data Model and Seed Data (1–2 days)

Deliverables:
- Database schema/migrations.
- Seeded facility, floor, zones, gateways, cameras, asset types, assets, tags and PAR levels.
- Demo SVG/JSON floor map.

Tasks:
- Implement schema from backend schema document, on PostgreSQL.
- Create seed script with deterministic IDs/codes. Assets are seeded with `operational_status = 'status_unknown'`; the script must not set any other status.
- After the insert, confirm the demo's usable assets through the real `POST /api/v1/assets/{id}/operational-status` endpoint with a named actor and reason. This is a separate step from the seed, and it is what gives every `available` row an author.
- Add indexes for search and map queries, including `cameras(last_heartbeat_at)` and `gateways(last_heartbeat_at)` for the liveness sweep.
- Create sample floor geometry for wards, corridors, storage and maintenance.

Acceptance criteria:
- Seed script can reset and reload demo data.
- API can list assets, floors and zones.
- The seed path cannot produce an `available` row. `bulk_import` is not a valid status source and the trigger rejects it on insert as well as on update, so this is a database property rather than a convention the seed script is trusted to honour.
- Re-running the seed resets availability to `status_unknown`; it never silently restores a previously confirmed status.

### Milestone 2 — Ingestion APIs (2 days)

Deliverables:
- Camera event endpoint.
- BLE event endpoint.
- Validation errors and idempotency handling.
- OpenAPI route documentation.

Tasks:
- Implement the two ingestion endpoints exactly as specified in [[02_TRD]] §5.2 and §5.3.
- Implement identity resolution for printed IDs and tag IDs.
- Store raw payloads and normalized rows.
- Update camera/gateway `last_seen_at` on detection — a coverage signal only, never an asset state.
- Implement `POST /api/v1/sensors/{sensor_id}/heartbeat` and the `last_heartbeat_at` / `heartbeat_timeout_s` columns, with `status` derived from the heartbeat alone ([[02_TRD]] §4.9, §5.4).
- Add API tests for valid, invalid and duplicate events.

Acceptance criteria:
- Simulated camera and BLE payloads are accepted and persisted.
- BLE arrives as one batch per tag per timestamp with all hearing gateways in `readings[]`. A **single-gateway** payload is accepted and stored as evidence but produces **no position** — no `location_estimates` row, no state change. This resolves the v1.0 contradiction where this plan said such a payload was rejected while [[02_TRD]] §5.3 permitted it; the TRD rule now governs and rejection is not used ([[02_TRD]] §5.3, §6).
- An empty `readings[]` array is accepted, produces no position, and produces no state change.
- Duplicate event IDs are idempotent.
- Unknown identifiers are stored for review without crashing.
- **No endpoint, payload field or event type can express "not detected".** A camera event is a positive observation; silence is represented only by absence of rows, and nothing derives state from that absence.

### Milestone 3 — Localization Engine (2 days)

Deliverables:
- RSSI-to-distance utility.
- Weighted Centroid Localization.
- Zone assignment and quality scoring.
- Location estimate records.

Tasks:
- Implement WCL using the log-distance path-loss model in [[02_TRD]] §4.4, not the RSSI-only heuristic.
- Compute gateway count, RSSI spread and freshness quality.
- Map x/y to zone polygons from the seeded floor plan.
- Return `quality_factors` including which calibration was used and, where available, fit residuals.
- Add unit tests for deterministic gateway readings.

Acceptance criteria:
- BLE readings from seeded gateways produce candidate x/y, zone and confidence.
- Weak or sparse readings produce lower confidence. A single-gateway reading produces `ble_quality = 0` **by definition** (§4.5.3.1 in [[02_TRD]]) and therefore no position and no confident point — it is not a "low confidence point", it is no point.
- Output is labelled **zone-level estimate from N gateways**. Room-level accuracy is not claimed, and `tx_power` / path-loss exponent / gateway coordinates are recorded as site-simulated until a walk-test calibration exists.

### Milestone 4 — Fusion Core (2–3 days)

Deliverables:
- Fusion decision table implementation.
- The canonical confidence formula from [[02_TRD]] §4.5.3, with band assignment.
- Every component as defined in [[02_TRD]] §4.5.3.1 — including the four `ble_quality` sub-scores, the `camera_confidence` "highest event wins" rule, the zone-adjacency lookup and the two penalty magnitudes — with the missing-input policy of §4.5.3.2. Written into `confidence_breakdown` so each score is hand-recomputable.
- Asset current state update — **location state only**.
- Movement history creation.
- Sensor disagreement state.

Tasks:
- Fetch recent evidence window by asset.
- Compare camera zone, BLE zone and adjacency.
- Apply `conflict_penalty` and `stale_penalty` per the canonical formula.
- Assign a confidence band alongside every score.
- Write fusion decision/evidence rows.
- Update current asset state transactionally.
- Add tests for BLE-only, camera-only, agreement, conflict, stale, and camera-silent scenarios.

Acceptance criteria:
- Seeded conflict scenario produces `sensor_disagreement` **and still stores the computed `confidence_band`**, per the precedence rule in [[02_TRD]] §4.5.2. A test asserts the UI renders the conflict treatment, not the band treatment, in that case.
- Agreement scenario produces a high confidence band.
- All outputs include explanation and evidence links.
- **The `camera_silent` scenario leaves location state, band and operational status unchanged**, producing only a coverage figure and a staleness indicator.
- **This milestone writes no operational status.** Availability arrives in Milestone 4b, through a different path.

### Milestone 4b — Operational Status Workflow (1–2 days)

Added in v1.1. This milestone did not exist in v1.0, which is how a location-tracking prototype quietly became an inventory system that reported availability it never measured.

Deliverables:
- `POST /api/v1/assets/{asset_id}/operational-status` endpoint.
- `asset_status_history` writes in the same transaction as each status change.
- Staleness sweep job.
- Availability read API.

Tasks:
- Accept only `user` and `workflow_adapter` sources; require an actor, or an adapter name plus a reason. `bulk_import` is not a source — import registers assets, it does not confirm them.
- Reject any status change arriving from the ingestion path, enforced in the storage layer as well as the API.
- Default new assets to `status_unknown`, not `available`.
- Run the sweep as the named `status-expiry-sweep` workflow adapter with reason "confirmation window elapsed", writing its own history row in the same transaction — do not add a privileged `system` source to get past the provenance trigger ([[05_BACKEND_SCHEMA]] §9.3).
- Sweep past `status_stale_after` to `status_unknown`, clear the stale window, and exclude those assets from usable counts.
- Expose status source and confirming timestamp on every read.

Acceptance criteria:
- A status change with source `sensor`, `simulator`, `ble`, `bulk_import`, `unknown` or an unrecognised value is rejected, verified by a negative test. The `bulk_import` case must be tested **against the database directly**, because an API-only test would still pass with the trigger missing.
- A single-modality fusion decision never reaches the `high_confidence` band. Assert it in the camera-only and BLE-only scenarios.
- Two runs over identical evidence rows produce identical `confidence` to two decimal places (per-term rounding, §4.5.3.2).
- A status change that would leave no history row fails the integration test.
- The sweep's own update passes the provenance trigger **because** it declares `workflow_adapter` + adapter name + reason; a hand-written sweep that omits those is rejected by the negative test, which is the intended outcome.
- A second sweep run over the same row is a no-op, so one expiry produces exactly one history row.
- A simulated adapter that stops reporting causes the asset to leave usable counts within one sweep interval.
- Seeded demo assets are inserted as `status_unknown` and then confirmed one by one through the real `operational-status` endpoint with a named actor and reason, so every `available` row in the demo carries an author. `bulk_import` is rejected by the provenance trigger for any non-neutral status, so no import path can produce an unconfirmed `available`.

### Milestone 5 — Nurse Map UI (2–3 days)

Deliverables:
- Main dashboard shell.
- Search and filters.
- SVG floor map with markers.
- Asset detail drawer.

Tasks:
- Build role-aware layout and navigation.
- Implement asset search API integration.
- Render zones and markers from floor data.
- Color-code the confidence **band**, not the raw score.
- Add stale/conflict labels.
- Render zone, confidence band and operational status as three separate fields, per [[03_UI_UX_DESIGN]].

Acceptance criteria:
- User can search P-042 and see current location on map.
- Detail drawer shows location, confidence band with freshness, evidence, and operational status with its source and confirming time.
- A confident location and an unknown availability read as two different, non-contradictory facts on the same card.
- No surface describes a confidence score or shortage indicator as a probability.

### Milestone 6 — Inventory, PAR and Alerts (2 days)

Deliverables:
- Inventory status endpoint.
- PAR evaluation service.
- Alert table/API.
- Supervisor inventory screen.

Tasks:
- Count usable assets by zone and type, using the explicit usable-count policy in [[05_BACKEND_SCHEMA]] §7.2.
- Compare with PAR thresholds.
- Generate deduplicated alerts.
- Build alert queue and actions.
- Reject prohibited terms in alert titles and messages at write time.
- Add mock Slack/Teams webhook log.

Acceptance criteria:
- Below-PAR seeded scenario creates visible alert.
- User can accept/dismiss/complete alert.
- Audit action is recorded.
- Assets with `status_unknown` are excluded from usable counts, so an unconfirmed asset cannot mask a shortage.
- Alert copy uses `surplus`, `deficit`, `imbalance`, `recommended transfer`. No user-facing string contains "hoarding", "theft", "stolen" or "neglect", and no alert identifies an individual.

### Milestone 7 — Predictive Shortage MVP (1–2 days)

Deliverables:
- Demand event table/API or seed loader.
- Forecast service.
- Predictive shortage screen.

Tasks:
- Load seeded admission/procedure demand.
- Calculate forecast demand and projected usable inventory per [[02_TRD]] §4.8.2.
- Compute `shortage_risk_indicator` with `calibrated = false` and store `shortfall_units` beside it.
- Assign a risk band and build an explanation from the actual inputs.
- Trigger `forecast_shortage` alerts when the band crosses its threshold.

Acceptance criteria:
- A 24–48 hour scenario shows the indicator, its band, and the demand and usable-inventory figures behind it.
- Forecast output is reproducible from stored inputs.
- **The figure is never presented as a percentage-of-likelihood.** Worked reference: demand 13, usable inventory 9 gives `(13 − 9) / 13 = 0.3077`, i.e. 31%, Moderate. A 31% shortfall ratio is not a 31% chance of a shortage, and `calibrated` stays false until a deployment collects labelled history.

### Milestone 8 — Simulators and Demo Scenarios (2 days)

Deliverables:
- BLE CSV/JSON playback runner.
- Camera event playback runner.
- Demand scenario loader.
- Admin simulator controls.

Tasks:
- Create baseline, agreement, conflict, occlusion, PAR deficit, forecast, `camera_silent` and `status_never_confirmed` scenarios, each with a recorded expected output.
- Ensure simulators call real API endpoints.
- Add speed controls and deterministic replay.
- Generate validation logs.

Acceptance criteria:
- Demo can be run repeatedly with same results.
- Simulator never writes directly to DB bypassing the API.
- **The simulator has no code path that sets operational status.** If it appears to need one, the requirement is being satisfied the wrong way.
- `camera_silent` produces no asset state change. `status_never_confirmed` produces `status_unknown` and an asset that leaves usable counts. Both have recorded expected outputs, so "conflict detection worked" is a falsifiable claim rather than a narrative.

### Milestone 9 — Testing, Hardening and Documentation (2–3 days)

Deliverables:
- Test suite.
- OpenAPI export.
- Validation report.
- Demo script.
- Deployment README.

Tasks:
- Add unit, integration and UI smoke tests.
- Add error/empty/loading UI states.
- Verify accessibility basics.
- Document architecture and known limitations.
- Prepare final presentation/demo flow.

Acceptance criteria:
- All critical tests pass.
- End-to-end demo scenario completes from event playback to UI alert.

## 4. Suggested Sprint Plan

| Sprint | Duration | Focus | Output |
|---|---:|---|---|
| Sprint 1 | Week 1 | Setup, schema, seed data, ingestion | APIs accept and store demo events; no "not detected" event exists. |
| Sprint 2 | Week 2 | Localization, fusion, asset state, operational status | Searchable backend state with a confidence band; availability only via the status endpoint. |
| Sprint 3 | Week 3 | Nurse map, inventory, alerts | Usable dashboard and PAR workflow with neutral wording. |
| Sprint 4 | Week 4 | Forecasting, simulators, testing, demo | Complete software-only MVP, with silence and unconfirmed-status scenarios validated. |

This 4-week schedule is the **T2** runway. A 36-hour T0 demo and a 3-week T1 plan exist separately; they are stricter, not equivalent. Do not report T1 progress against this plan's milestones — a T1 build that satisfies this plan's week 2 has still not met T1's own gates in [[FloorTrack_AI_Timeline_Checklist]].

## 5. Development Backlog

### Backend

- [ ] Create project structure and configuration.
- [ ] Implement database migrations.
- [ ] Implement seed data.
- [ ] Implement camera ingestion endpoint.
- [ ] Implement BLE ingestion endpoint (batch contract).
- [ ] Implement identity resolution.
- [ ] Implement WCL localization with path-loss weights and site calibration constants.
- [ ] Implement fusion engine and the canonical confidence formula with bands.
- [ ] Implement the operational-status endpoint and its staleness sweep.
- [ ] Implement asset search and detail APIs.
- [ ] Implement inventory/PAR service using the usable-count policy.
- [ ] Implement forecast service with the canonical shortage indicator.
- [ ] Implement alert actions and the prohibited-term check.
- [ ] Implement mock webhook adapter.
- [ ] Add OpenAPI metadata and examples.

### Frontend

- [ ] Create app shell and routing.
- [ ] Build design tokens and components.
- [ ] Build Nurse Map screen.
- [ ] Build search and results list.
- [ ] Build asset detail drawer showing location, confidence band and availability as separate fields.
- [ ] Build Supervisor Inventory screen.
- [ ] Build Predictive Shortage screen.
- [ ] Build Biomedical Maintenance screen.
- [ ] Build Admin/Data Health screen.
- [ ] Add loading, error and empty states.

### Simulators and Data

- [ ] Create seeded floor map.
- [ ] Create asset inventory seed file.
- [ ] Create camera event scenario files.
- [ ] Create BLE event scenario files.
- [ ] Create demand scenario files.
- [ ] Create `camera_silent` and `status_never_confirmed` scenarios.
- [ ] Create playback CLI.
- [ ] Add deterministic validation report output.

### QA

- [ ] Unit tests for WCL.
- [ ] Unit tests for confidence formula and band boundaries.
- [ ] Unit tests for fusion decision table.
- [ ] Unit tests for the shortage indicator, including the 13-demand / 9-supply reference case.
- [ ] API contract tests for both ingestion endpoints and the status endpoint.
- [ ] Negative test: status change from a non-user, non-adapter source is rejected.
- [ ] Negative test: a status change with no history row fails.
- [ ] Negative test: no code path derives state from camera-event absence.
- [ ] End-to-end simulator tests.
- [ ] UI smoke tests.
- [ ] Accessibility checklist.

## 6. Definition of Done

A feature is done when:

- Code is implemented and committed.
- Unit/integration tests cover expected and error cases.
- API schema or UI documentation is updated.
- User-facing copy follows neutral and explainable language.
- Feature works with seeded demo data.
- Known limitations are documented.

## 7. Acceptance Test Scenarios

| Test | Input | Expected result |
|---|---|---|
| Camera ingestion | Valid camera payload for P-042 | Event stored and camera location estimate created. Positive observation only. |
| BLE ingestion | Three gateway readings for TAG-P-042 in one batch | WCL estimate created with a candidate zone and quality factors. |
| BLE single gateway | One gateway reading for TAG-P-042 | **Accepted and stored.** No position, no state change, gateway detection health updated. |
| BLE two gateways | Two gateway readings for TAG-P-042 | Accepted; coarse zone-level position with a confidence band. Minimum honest case. |
| BLE no gateways | Empty `readings[]` | Accepted; no position, no state change. |
| Agreement fusion | BLE and camera indicate same zone | High confidence band, with evidence links. |
| Conflict fusion | BLE says Ward 4A, camera says non-adjacent Storage S2 | Sensor disagreement state and alert with a named reason. |
| Stale evidence | No update after configured threshold | Location becomes stale / last known. **No status change.** |
| **Camera silence** | Healthy camera stops reporting | Coverage figure and decaying confidence. **No asset marked missing, no state change.** |
| **Status set by user** | `POST /assets/P-042/operational-status`, source `user`, actor present | Status applied; history row written in the same transaction. |
| **Status set by sensor** | Direct write with source `sensor` | **Rejected**, in the API and in the storage layer. |
| **Status unconfirmed** | Adapter stops calling; `status_stale_after` elapses | `status_unknown`; asset leaves usable counts. |
| PAR deficit | Zone has 7 pumps, PAR is 10 | PAR deficit alert with neutral wording and a recommendation. |
| Forecast shortage | Demand 13, usable inventory 9 | Indicator 0.31, band Moderate, demand and supply printed. Not a probability. |
| Search UI | Query "P-042" | Map marker and detail drawer appear, showing location, band and availability separately. |

## 8. Key Risks During Implementation

| Risk | Mitigation |
|---|---|
| Scope creep into real hardware/ML training | Keep MVP API-driven and simulator-backed. |
| Over-complicated UI | Build nurse search first; analytics later. |
| Fusion hard to debug | Store confidence breakdown and evidence links. |
| Alert spam | Add dedupe keys, severity and cooldown windows. |
| Demo instability | Use deterministic seed data and replayable scenarios. |
| Availability inferred from location | Separate write path; storage trigger rejects any other source; unconfirmed status decays to `status_unknown` and leaves usable counts. |
| Silent sensor read as negative evidence | `camera_silent` scenario with a recorded expected output; assert negatively that no state change derives from row absence. |
| Scores read as probabilities | Band words in the UI, inputs printed beside every figure, "not a probability" stated wherever the value appears. |
| Uncalibrated WCL presented as room-level accuracy | Record the calibration constants as site-simulated; claim zone-level only; surface residuals. |
| Accusatory alert copy erodes ward trust | Prohibited-term check at write time; unit-level reporting only; no individual attribution. |

## 9. Final MVP Release Checklist

- [ ] One-command local startup.
- [ ] Database seeds successfully.
- [ ] OpenAPI docs reachable and matching implemented routes.
- [ ] Camera simulator posts events to `/api/v1/events/camera`.
- [ ] BLE simulator posts batches to `/api/v1/events/ble`.
- [ ] Asset location state updates through the fusion engine.
- [ ] `camera_silent` verified: no asset marked missing, no state change.
- [ ] Operational status settable only via `/api/v1/assets/{asset_id}/operational-status`, with history.
- [ ] Negative test confirms the ingestion path cannot set availability.
- [ ] Staleness sweep verified: unconfirmed assets leave usable counts.
- [ ] Nurse map search works, showing location, band and availability separately.
- [ ] Conflict scenario visible with a named reason.
- [ ] PAR alert visible and actionable, in neutral wording.
- [ ] Forecast indicator visible with its band and inputs, not as a probability.
- [ ] No user-facing string contains "hoarding".
- [ ] Audit log records user actions.
- [ ] Retention jobs scheduled per [[05_BACKEND_SCHEMA]] §11.
- [ ] README and demo script complete, with limitations stated in the demo itself.
- [ ] **Every quantitative claim in the pitch and overview traces to a recorded measurement, or is labelled a target in the same words used in §3.2 of [[FloorTrack_AI_Detailed_Solution (3)]].**
