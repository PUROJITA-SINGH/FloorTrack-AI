# FloorTrack AI — Timeline & Gate Checklist (3-Week Runway)

**Project:** FloorTrack AI — Hospital Asset Intelligence & Inventory Management  
**Category:** Software · Healthcare Technology · IoT  
**Version:** 1.2  
**Date:** 2026-09-05  
**Revised:** 2026-10-06  
**Document purpose:** Day-by-day build plan with explicit week-1 risk gates. Mirrors the gate structure used in the SIH 2 project documentation.

**Runway:** 3 weeks (21 days) — this is the **T1** runway of the scope ladder in §18.3 of [[FloorTrack_AI_Detailed_Solution (3)]]. A 36-hour T0 demo and a 4-week T2 pilot-ready build exist in other documents; they are not this plan, and work here does not silently inherit their claims.  
**MVP scope for this runway:** **one floor, one asset type** (infusion pumps). Multi-floor and multi-type coverage is T2.  
**Scope principle:** T1 critical path first, stretch items only when the core is green, final days are a protected buffer.  
**Roles:** BE = Backend · FE = Frontend · ML = Localization/fusion models · SIM = Simulators & datasets · INT = Integrations & docs · QA = Integration testing & demo ownership

**Canonical contracts.** Endpoint paths and payloads are defined in [[02_TRD]] §5. The executable schema is [[05_BACKEND_SCHEMA]]. This plan schedules work; it does not redefine interfaces.

**v1.0 → v1.1 — Revision log:**

| # | Review finding | Change |
|---|---|---|
| 1 | Original file was written in a non-UTF-8 encoding, corrupting the arrow and box characters | Rewritten as UTF-8 |
| 2 | No document metadata, roles or definition of done | Metadata, role key and gate criteria added |
| 3 | No explicit risk gates — every task looked equally committed | Week-1 gates made explicit with pass criteria and a failure action |
| 4 | Gate 1 checked `/events/vision` and `/events/ble`, paths that exist nowhere in the specification | Corrected to `/api/v1/events/camera` and `/api/v1/events/ble`, plus the operational-status write path |
| 5 | Gate 2 required "XGBoost smoothing is a real calculation" in week 1 | Removed from the week-1 gate. XGBoost is optional and outside T1; the gate now tests the canonical confidence formula instead |
| 6 | Scope implied multiple floors and asset types from day 1 | Narrowed to one floor and infusion pumps; wider coverage is T2 |
| 7 | No gate covered the location/availability separation or camera silence | Gate 6 and Gate 7 added, both of which fail loudly rather than silently |
| 8 | Nothing tested that sensor silence cannot produce a state change | Added to Gate 7 and to the risk register as R7 |

**v1.1 → v1.2 — Revision log:**

| # | Review finding | Change |
|---|---|---|
| 1 | Day 2 seeded assets with `bulk_import` as a status source, which could produce `available` rows with no author | Import now registers assets as `status_unknown`; availability is confirmed afterwards through the real endpoint. `bulk_import` is rejected by the provenance trigger |
| 2 | Gate 6 did not test the `bulk_import` rejection, and an API-only test would pass with the trigger missing | Added a direct-to-database negative test to Gate 6 |
| 3 | Sensor liveness was implied to come from detection activity, so a healthy idle camera would read as offline | Heartbeat signal added; Gate 7 now requires `status` to derive from the heartbeat only, plus three new liveness tests |
| 4 | No gate tested the single-gateway no-position rule | Added to Gate 3 and to the risk register as R13 |
| 5 | Line 37 offered "PostgreSQL or SQLite" for the demo | PostgreSQL only; the canonical schema's `jsonb`, `timestamptz` and trigger function do not exist in SQLite |

---

# 0. Baseline — before Day 1

- [ ] Confirm the six roles and each person's committed hours per week
- [ ] Repository + branch structure + Docker Compose skeleton created
- [ ] Seeded floor plan (SVG + zone JSON) agreed — every later task depends on it
- [ ] Public datasets downloaded and staged locally: UJIIndoorLoc / TUJI1 (radio), a COCO-format image set (vision)
- [ ] FastAPI + Pydantic + PostgreSQL verified installable on the demo machine. PostgreSQL only — the canonical schema's `jsonb`, `timestamptz` and provenance trigger do not exist in SQLite, and a weakened stand-in would not exercise the constraint
- [ ] Decide and record the **honesty rules** from §3.2 of [[FloorTrack_AI_Detailed_Solution (3)]] — what the prototype may and may not claim
- [ ] Confirm the MVP scope in writing: **floor 1, infusion pumps only**, with everything else explicitly deferred to T2
- [ ] Record the WCL calibration constants actually in use (`tx_power`, path-loss exponent, gateway coordinates) and label them as site-simulated

---

# WEEK 1 — Prove the riskiest unknowns

**Goal:** every gate below passes by the end of the week. Failures must surface here, not in week 3.

### Gate 1 — Ingestion contract (end of Day 3)
- [ ] `POST /api/v1/events/camera` and `POST /api/v1/events/ble` accept the documented payloads from [[02_TRD]] §5.2 and §5.3, and `POST /api/v1/sensors/{sensor_id}/heartbeat` accepts the payload from §5.4
- [ ] The heartbeat endpoint is proven to write **no** row to `camera_events`, `ble_events`, `location_estimates` or `asset_current_state`, while advancing `last_heartbeat_at` and leaving `last_seen_at` untouched
- [ ] Malformed payloads are rejected with a useful error, not silently dropped
- [ ] Both simulators and (future) real hardware post the identical schema
- [ ] BLE arrives as a batch: one tag per request, all hearing gateways in `readings[]`. A single-gateway payload is **accepted and stored as evidence but produces no position** — not rejected, because a real per-gateway deployment posts single-entry batches continuously. The gate is "no position without two or more distinct gateways" ([[02_TRD]] §5.3)
- [ ] An empty `readings[]` array is accepted and produces no position and no status change
- [ ] A single-gateway event is proven to write **no** `location_estimates` row and **no** `asset_current_state` change — a test that only checks it returns 2xx is not sufficient
- [ ] There is no endpoint, field or event type that can express "the asset was not seen" — a search for one returns nothing

### Gate 2 — Localization returns a zone, not a guess (end of Day 4)
- [ ] WCL produces a zone assignment plus a confidence value from replayed radio data
- [ ] The canonical confidence formula from [[02_TRD]] §4.5.3 is the real calculation, with all five evidence terms and both penalties, each implemented exactly as §4.5.3.1 defines it — including the four `ble_quality` sub-scores
- [ ] Confidence output carries a band word (`high` / `medium` / `low` / `stale`), and is nowhere described as a probability
- [ ] Signal quality and staleness are exposed in the output
- [ ] Two runs over identical evidence rows produce an identical score to two decimal places
- [ ] A single-modality decision never reaches `high_confidence` — verified in the camera-only and BLE-only scenarios
- [ ] A single-gateway reading yields `ble_quality = 0` and therefore no point at all — not a low-confidence point ([[02_TRD]] §4.5.3.1)
- [ ] A conflicting decision still stores its computed `confidence_band`, and the UI renders the conflict treatment rather than the band treatment ([[02_TRD]] §4.5.2 precedence rule)

### Gate 3 — Fusion detects disagreement (end of Day 5) — **highest risk**
- [ ] Camera/BLE agreement raises confidence
- [ ] Injected conflict produces the `sensor_disagreement` state ([[04_APPFLOW_PROJECTFLOW]] §5.1) with a named reason — referred to as `REVIEW` elsewhere in this document, which is the same state under the old label
- [ ] `decision_status = sensor_disagreement` is set only by the conflict path, never derived from the score band — checked by a case where the conflicting score is high enough to fall in `high` ([[02_TRD]] §4.5.2)
- [ ] No conflict is ever resolved silently — a wrong confident answer is a failure, not a pass
- [ ] A camera event that nothing corroborates produces "needs review", never an automatic zone change

### Gate 4 — Identity resolution (end of Day 6)
- [ ] Tag UUID, printed serial and QR all resolve to one canonical asset
- [ ] An unknown identifier produces an explicit "unknown asset" state

### Gate 5 — Reproducibility (end of Day 7)
- [ ] Random seed, inputs and outputs stored for every run
- [ ] A second run with the same seed produces identical results

### Gate 6 — Location and availability are separate (end of Day 7)
- [ ] `POST /api/v1/assets/{asset_id}/operational-status` is the only path that sets availability, and it requires a source and a reason
- [ ] The ingestion endpoints cannot set availability; a direct write with source `sensor`, `simulator`, `ble`, `bulk_import` or nothing is rejected by the storage trigger
- [ ] Seeded assets are registered as `status_unknown`, and every `available` row in the demo came through the real endpoint with a named actor and reason — no `available` value exists that a seed script asserted
- [ ] The `bulk_import` rejection is proven **against the database directly**, not only through the API, because an API-only test passes even with the trigger removed
- [ ] Every status change leaves an `asset_status_history` row in the same transaction
- [ ] Location, confidence band and operational status render as three distinct fields on the asset record
- [ ] An asset whose status has passed `status_stale_after` shows `status_unknown` and is excluded from usable counts and transfer suggestions

### Gate 7 — Sensor silence produces no state (end of Day 7)
- [ ] The `camera_silent` scenario leaves asset location, confidence band and operational status unchanged
- [ ] A healthy camera that reports nothing produces a coverage figure and a staleness indicator, not a missing-asset alert
- [ ] Asserted negatively: there is no code path from "no camera event" to any state transition
- [ ] Heartbeats are implemented as a separate signal (`last_heartbeat_at`, `heartbeat_timeout_s`), and sensor `status` is derived from the heartbeat and never from `last_seen_at`
- [ ] A camera posting heartbeats but no detections for longer than `heartbeat_timeout_s` is still `active`, with no alert raised
- [ ] Stopping both signals past `2 * heartbeat_timeout_s` yields `offline`, a `sensor_offline` alert naming the device and its last heartbeat time, and no asset anywhere marked missing or non-compliant
- [ ] A heartbeat writes no row to `camera_events`, `ble_events`, `location_estimates` or `asset_current_state`

### Day-by-day

| Day | Focus | Owner | Tasks |
|---|---|---|---|
| 1 | Kickoff + skeleton | QA, BE | Scope freeze against T1 (one floor, infusion pumps), roles, hour slots, repo + Compose up |
| 2 | Schema + seed data | BE, SIM | Floor plan zones, asset type, PAR levels, demand events; assets seeded as `status_unknown` and confirmed afterwards through the real endpoint |
| 3 | Ingestion | BE, SIM | Camera + BLE endpoints, batch validation, dataset players started |
| 4 | Localization | ML | RSSI conditioning, WCL, canonical confidence formula, band assignment, signal-quality metrics |
| 5 | Fusion | ML, BE | Cross-modal verification loop, conflict taxonomy, explanation strings |
| 6 | Identity + state | BE | Canonical asset resolution, current state, location history |
| 7 | **Week-1 gate review** | All | Walk all seven gates; re-cut scope; write the plan for week 2 |

**Mid-gate re-cut:** after the gate review, re-cut stretch items. Anything not green is descoped, not carried silently.

**Gates 6 and 7 are not optional extras.** They exist because the two most damaging failures in a system like this are invisible: availability quietly inheriting from location, and a silent sensor being read as evidence. Both produce output that looks correct on a demo and is wrong in a ward.

---

# WEEK 2 — Build the critical path end to end

**Goal:** a working end-to-end run on replayed data, with the inventory and forecasting layers producing real output.

| Day | Focus | Owner | Tasks |
|---|---|---|---|
| 8 | Availability workflow | BE | Operational-status endpoint, staleness sweep, status history read API |
| 9 | Inventory + PAR | BE | Zone counts by availability value, PAR comparison, shortage alerts |
| 10 | Imbalance scoring | BE | Neutral imbalance score, transferable-asset ranking, recommendation text |
| 11 | Forecasting | BE | Demand model, `shortage_risk_indicator`, explainable output, declared horizon |
| 12 | APIs + WebSocket | BE, INT | Lifecycle endpoints, live updates, OpenAPI 3.1 spec published |
| 13 | Dashboard | FE | SVG map, asset markers, search by ID/type, result card with zone, band word and availability |
| 14 | **Week-2 gate review** | All | End-to-end run on replayed data; verify no unexplained state changes |

### Week-2 gates

- [ ] An end-to-end run produces a location, a confidence band and an operational status, each from its own source
- [ ] Every state change is traceable to the events that caused it
- [ ] At least one injected conflict surfaces as `sensor_disagreement` with a reason, at any confidence band
- [ ] PAR breach generates an alert with the zone, the asset type and the count
- [ ] The dashboard never displays a location without its confidence band and freshness
- [ ] The dashboard never shows an availability value without its source and confirming timestamp
- [ ] The shortage indicator prints demand, usable inventory and the band; no surface renders it as a percentage-of-likelihood
- [ ] No user-facing string contains "hoarding", and no view identifies an individual

---

# WEEK 3 — Validate, integrate, demo

**Goal:** evidence-backed demonstration plus the documented handoff.

| Day | Focus | Owner | Tasks |
|---|---|---|---|
| 15 | Validation harness | ML, QA | Implement the five hypotheses from §3.3 of [[FloorTrack_AI_Detailed_Solution (3)]] |
| 16 | Scenario testing | QA | 20+ examples per conflict scenario; confusion matrix; false-alert rate; `camera_silent` and `status_never_confirmed` included |
| 17 | Integrations | INT | Mock Slack/Teams webhook, mock CMMS work-order contract, audit log, alert prohibited-term check |
| 18 | Privacy + reliability | BE | Confirm no raw-video/patient fields accepted; retention jobs scheduled; degraded-path behaviour |
| 19 | Documentation | INT | OpenAPI examples, repository README, honest limitations section |
| 20 | Demo rehearsal | QA | Full walkthrough against the judge script in §19 of the detailed solution, including the sensor-silence demo |
| 21 | **Final review** | All | Verify success metrics, confirm every claim traces to a measurement or is flagged as a target |

### Week-3 gates

- [ ] All five hypotheses produce a written result, including the ones that did not confirm
- [ ] Unmeasured claims are labelled **target** or **scenario estimate** everywhere they appear
- [ ] The demo runs from a clean machine with no manual setup steps
- [ ] Known limitations are stated in the demo itself, not buried in an appendix
- [ ] Every quantitative claim in the pitch and overview traces to a recorded test result or is marked as a target, in the same words used in §3.2 of [[FloorTrack_AI_Detailed_Solution (3)]]

---

# 4. Risk Register

| # | Risk | Likelihood | Gate that catches it | Fallback if it fails |
|---|---|---|---|---|
| R1 | Fusion silently produces wrong locations | High | Gate 3 | Ship zone-only output with `sensor_disagreement` on any disagreement regardless of band; disable auto-advance |
| R2 | Radio replay data does not resemble hospital data | Medium | Gate 2 | Widen the temporal window, lower confidence, state the limitation explicitly |
| R3 | Forecasting looks convincing but is unvalidated | High | Week-3 hypothesis run | Present as a transparent formula model with the assumption list on screen |
| R4 | Scope creep into hardware | Medium | Scope freeze, Day 1 | Physical layer stays a simulator interface; adapters documented, not built |
| R5 | Dashboard implies more certainty than exists | Medium | Week-2 gate | Confidence and freshness become mandatory fields on every marker |
| R6 | Simulator and real hardware contracts diverge | Medium | Gate 1 | Version the event schema; conformance test before any hardware claim |
| R7 | A silent sensor is read as negative evidence, producing false missing-asset alerts | Medium | Gate 7 | Coverage figure only; assert negatively that no state change derives from row absence. Ward trust is lost within a week of unexplained alerts |
| R8 | Availability is inferred from location, inflating inventory counts | High | Gate 6 | Storage trigger rejects any source outside `user` / `workflow_adapter`; unconfirmed status decays to `status_unknown` |
| R9 | Confidence or shortage scores read as probabilities | Medium | Week-2 and Week-3 gates | Band words in the UI, inputs printed beside the figure, "not a probability" stated wherever the value appears |
| R10 | Uncalibrated WCL output presented as room-level accuracy | Medium | Gate 2 | Site-simulated constants labelled; zone-level claims only; fit residuals surfaced |
| R11 | A healthy idle camera is flagged offline, and the false alarms get suppressed until real ones are hidden too | Medium | Gate 7 | Heartbeat and detection kept as separate signals; `status` derives from the heartbeat only; the two timestamps are shown as separate columns |
| R12 | Seed data presents an unconfirmed count as an operational measurement | Medium | Gate 6 | Import registers assets as `status_unknown`; `bulk_import` rejected by the trigger; demo availability confirmed through the real endpoint with a named author |
| R13 | Single-gateway readings produce confident-looking wrong positions | Medium | Gate 3 | `ble_quality` is 0 below two distinct gateways; the reading is stored as evidence and no position is written |

---

# 5. Definition of Done

The project is demonstrable when all of the following hold:

- [ ] The full pipeline runs on one machine with no physical hardware
- [ ] Every location output carries a confidence band, freshness and an explanation
- [ ] Sensor disagreement is detected and surfaced, never silently resolved
- [ ] Sensor silence produces a coverage figure and no state change
- [ ] Device liveness is provable from heartbeats alone, and no "last seen" value is used for both purposes
- [ ] Location and availability are separate fields, each with its own source and timestamp
- [ ] No `available` value anywhere in the demo lacks a named human or adapter behind it
- [ ] All five hypotheses have a written result, confirm or deny
- [ ] OpenAPI 3.1 documentation is published and matches the implemented routes
- [ ] Every quantitative claim is either measured in this prototype or explicitly marked as a target
- [ ] Known limitations are stated in the demo itself
- [ ] MVP scope held at one floor and one asset type, or the overrun is declared rather than absorbed
