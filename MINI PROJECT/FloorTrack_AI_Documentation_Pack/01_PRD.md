# Product Requirements Document (PRD) — FloorTrack AI

**Project:** FloorTrack AI  
**Category:** Software-only hospital asset intelligence prototype  
**Version:** 1.2  
**Date:** 2026-09-05  
**Revised:** 2026-10-06  
**Prepared for:** Product, engineering, design and implementation teams  

> Scope principle: Build the intelligence layer for real. Simulate the physical sensors honestly. Do not simulate software decision-making.

> **Canonical contract.** Technical contracts live in [[02_TRD]]: API paths (§5), event payloads (§5.2–§5.3), confidence formula and bands (§4.5.3), shortage risk indicator (§4.8.2), location/availability separation (§4.6.1) and staff-trust requirements (§7.2). This document states product intent; where it appears to specify a technical detail, the TRD wins.

---

## 1. Executive Summary

FloorTrack AI is a software platform for hospital asset tracking, inventory balancing and predictive shortage management. It ingests simulated camera detection events and simulated Bluetooth Low Energy telemetry through real production-style APIs, fuses the evidence into a confidence-aware asset location, and presents staff with a searchable live floor map. The product addresses a common hospital operations problem: equipment exists inside the facility, but staff cannot quickly find it, causing wasted search time, phantom shortages, equipment hoarding and unnecessary purchases or rentals.

The MVP is intentionally software-only. Physical cameras, BLE tags, ESP32 gateways and hospital systems are represented by simulators that post the same JSON contracts future hardware would use. The dashboard, fusion engine, asset state management, PAR-level logic, shortage prediction, alerts and OpenAPI endpoints are built as real application components.

### 1.1 The one distinction the product rests on

**Where an asset was last seen is not the same question as whether it can be used.** Every design decision below follows from keeping those apart.

- Location comes from sensors, and it is always uncertain, so it always carries a confidence score, a freshness timestamp and an explanation.
- Availability comes from a person or a workflow system, and it is never inferred from location.

Collapsing them produces the two failure modes this product exists to avoid. Infer availability from location, and a stale reading or a wrong zone becomes a wrong PAR count and a redistribution order built on it. Infer location from availability, and "the pump is not available" quietly becomes "the pump is somewhere", which is exactly the confident-looking wrong answer the confidence machinery was built to prevent.

The second is the failure mode that matters in a hospital.

## 2. Problem Statement

Hospitals routinely lose operational visibility of movable medical equipment such as infusion pumps, wheelchairs, telemetry monitors, specialty beds and bladder scanners. Nurses often spend substantial time searching rooms, corridors and storage areas. Departments may hold extra devices to avoid future shortages, which creates inaccurate inventory assumptions across the facility. Traditional RTLS systems can be expensive, proprietary and difficult to install, while single-source systems such as only BLE or only cameras fail under real hospital conditions such as signal bleeding, metal interference, camera occlusion and changed floor layouts.

## 3. Product Vision

Create a low-cost, open, explainable hospital asset intelligence layer that helps staff find equipment in seconds, identifies inventory imbalance without blaming units, predicts shortages before they become urgent, and integrates with communication and maintenance tools through documented APIs.

## 4. Goals and Non-Goals

### 4.1 Goals

| ID | Goal | Success signal |
|---|---|---|
| G1 | Reduce equipment search friction | A user can search by asset ID or type and see the latest room/zone, confidence and explanation in under 5 seconds. |
| G2 | Improve trust in imperfect sensor data | The system shows confidence, freshness and sensor disagreement instead of silently guessing. |
| G3 | Provide operational inventory visibility | Ward-level counts, PAR status and imbalance indicators are available from the dashboard. |
| G4 | Automate shortage and redistribution workflows | Alerts are generated when a ward drops below PAR or a future shortage risk is detected. |
| G5 | Remain software-only for prototype | The complete demo runs locally with simulated camera, BLE and demand inputs. |
| G6 | Support future integration | REST APIs and OpenAPI 3.1 documentation expose event ingestion and asset-state outputs. |

### 4.2 Non-Goals

- Purchasing, installing, wiring or maintaining real cameras, BLE tags, gateways, RFID stickers or edge devices.
- Guaranteeing centimeter-level clinical positioning in the prototype.
- Replacing a hospital CMMS, EHR, nurse call system or inventory ERP.
- Sending raw video frames to the central backend; only processed metadata is accepted.
- Making clinical treatment decisions.
- **Determining whether an asset is available.** The system reads and reports availability; a person or a workflow system sets it. See §1.1 and FR-017.
- **Detecting that an asset is missing from the absence of a sensor event.** A camera that did not see an asset tells us the camera did not see it, which is not the same thing. Absence of evidence is not evidence of absence, and the product will not manufacture a "missing" state from silence.
- **Monitoring staff.** No individual attribution, no per-person movement record, no performance use of movement data. See ST-1 to ST-8 in [[02_TRD]] §7.2.

## 5. Target Users and Personas

| Persona | Primary job | Pain points | Product value |
|---|---|---|---|
| Floor Nurse | Find usable equipment quickly during a shift | Manual searching, unreliable storage locations, no time for barcode scanning | One search box with nearest asset, room, confidence and route hint. |
| Unit Supervisor | Maintain safe ward inventory | Whiteboards, hoarding, no facility-wide view | PAR dashboard, imbalance score, transfer recommendations. |
| Biomedical Engineer | Locate assets for preventive maintenance | Missed maintenance windows and difficult asset retrieval | Asset history, current location, maintenance due flag and CMMS webhook. |
| Operations/Admin | Control capital waste and rentals | Phantom shortages and low utilization | Utilization analytics, shortage forecasts and audit reports. |
| IT/Integration Owner | Connect systems safely | Proprietary vendor lock-in, security concerns | OpenAPI contracts, role-based access, audit logs and local deployment option. |

## 6. Key Use Cases

### UC1 — Search for an asset

1. User opens the floor map.
2. User searches for “IV pump”, “P-042” or scans/enters an asset identifier.
3. System returns matching assets ranked by proximity, availability and confidence.
4. User selects one asset.
5. Map highlights the asset zone, latest evidence time, confidence score and explanation.

### UC2 — Resolve camera/BLE conflict

1. BLE signals suggest Pump P-042 is in Ward 4A.
2. A camera doorway event recently saw P-042 entering Storage S2.
3. Fusion engine checks recency, camera confidence, BLE quality and zone adjacency.
4. If conflict is meaningful, `decision_status` is set to “sensor_disagreement”. This does not depend on how high the confidence score is, and `confidence_band` is still stored as computed — a conflict can coexist with a high band.
5. Dashboard shows the uncertainty and the recommended verification action, and does **not** replace that message with the confidence band's message.

### UC3 — PAR-level shortage alert

1. System computes active available pump count per ward.
2. Ward 4A count drops below PAR threshold.
3. System identifies nearby surplus ward or storage zone.
4. Alert is logged and optionally sent to Slack/Teams/webhook.
5. Supervisor marks action as accepted, dismissed or completed.

### UC4 — Predict 24–48 hour shortage risk

1. Admission, procedure and historical utilization inputs are loaded or simulated.
2. Demand model estimates future need by asset type and zone.
3. System compares forecast demand to usable inventory.
4. Shortage risk and explanation are shown on dashboard.

### UC5 — Maintenance retrieval

1. Biomedical engineer filters assets due for preventive maintenance.
2. System lists last known room, confidence, last movement, battery/tag health and availability.
3. Engineer exports list or sends work order to CMMS adapter.

### UC6 — Confirm or change availability (new in v1.1)

1. A nurse retrieves a pump and opens its detail, or a supervisor works the PAR table.
2. The system shows location and availability as two separate fields, each with its own source and timestamp.
3. The user sets availability (`in_use`, `available`, `cleaning`, `maintenance`, `out_of_service`) with a reason.
4. The change is recorded against the actor in `asset_status_history` and `audit_logs`.
5. Inventory counts for the zone recompute from the new status, with the location untouched.
6. If no confirming update arrives before `status_stale_after`, the status degrades to `status_unknown` and the asset drops out of usable counts rather than persisting as `available`.

This flow is deliberately dull. It is a form that writes a field, and it exists because the alternative is a system that guesses at availability from a sensor and turns the guess into a stock number.

### UC7 — Operate with reduced coverage (new in v1.1)

1. A gateway or camera stops sending heartbeats.
2. The system raises a coverage alert naming the device and its **last heartbeat time**, and marks it `degraded` then `offline`.
3. Zones that depended on that device are marked as reduced-coverage; confidence scores there decay through staleness rather than being held steady.
4. No asset is marked missing, unaccounted for or non-compliant on the basis of the gap.

The distinction that makes step 1 testable: a device that keeps sending heartbeats but stops detecting assets is **not** in this use case. It is healthy and idle, and the system says so. Liveness is judged on heartbeats alone ([[02_TRD]] §4.9); detection history is reported separately as a coverage fact.

## 7. Product Scope

### 7.1 MVP In Scope

- Asset registry with asset type, ID, status, home zone and metadata.
- Camera event ingestion endpoint accepting processed detections, asset IDs, camera IDs, zones and confidence.
- BLE event ingestion endpoint accepting tag IDs, gateway IDs, RSSI, optional phase/AoA fields and timestamps.
- Device heartbeat endpoint carrying no asset information, so liveness is provable without any inference about assets.
- Event validation, normalization, deduplication and canonical identity resolution.
- Zone-first localization using Weighted Centroid Localization where BLE data exists.
- Confidence-aware camera/BLE fusion rules.
- Current asset state and asset movement history.
- Searchable web dashboard with floor map, filters, confidence and sensor health indicators.
- Inventory by ward, PAR thresholds, imbalance scoring and redistribution suggestions.
- Simple predictive shortage engine using seeded demand inputs.
- Alert log plus webhook-ready Slack/Teams/CMMS adapters.
- Simulation runners for BLE, camera and demand data.
- OpenAPI 3.1 documentation.

### 7.2 Future Scope

- Live edge camera inference integration.
- Real BLE gateway adapter and MQTT ingestion.
- Fingerprint-based ML model and XGBoost smoothing.
- Role-specific mobile app.
- Route guidance and pathfinding across floor plans.
- Multi-hospital tenancy and enterprise SSO.
- Advanced forecasting using hospital-specific historical data.

## 8. Functional Requirements

| ID | Requirement | Priority | Acceptance criteria |
|---|---|---|---|
| FR-001 | Ingest camera events | Must | Valid JSON camera events are accepted, normalized and stored; invalid payloads return clear validation errors. |
| FR-002 | Ingest BLE telemetry | Must | BLE readings from at least **two** distinct gateways produce a zone-level location estimate and signal quality score; a single-gateway reading is stored as evidence and produces no position. Three or more is the working target. |
| FR-003 | Canonical identity resolution | Must | Camera asset IDs and BLE tag IDs map to one canonical asset record. |
| FR-004 | Deduplicate event streams | Must | Duplicate events within configured idempotency windows do not create duplicate state transitions. |
| FR-005 | Fusion engine | Must | The engine outputs zone, x/y coordinate, confidence, evidence list and explanation. |
| FR-006 | Sensor disagreement detection | Must | Meaningful BLE-camera conflicts are flagged rather than hidden. |
| FR-007 | Asset search | Must | Users can search by ID, type, status or zone and retrieve results quickly. |
| FR-008 | Floor map visualization | Must | Assets appear on an SVG/digital floor plan with status and confidence indicators. |
| FR-009 | Inventory counts | Must | Dashboard shows counts by asset type and zone, with available/in-use/maintenance breakdown. |
| FR-010 | PAR monitoring | Must | System creates alerts when current usable count falls below configured PAR. |
| FR-011 | Redistribution recommendations | Should | System suggests source and destination zones based on surplus/deficit and distance. |
| FR-012 | Predictive shortage | Should | System computes a risk score for 18–48 hour future shortage windows. |
| FR-013 | Alert dispatching | Should | Alerts are logged and can be sent to mock or real webhook endpoints. |
| FR-014 | Audit trail | Must | State changes, manual overrides and dispatched actions are recorded. |
| FR-015 | Simulation playback | Must | Demo data can feed real APIs without bypassing application logic. |
| FR-016 | OpenAPI 3.1 | Must | API contracts are documented for ingestion, asset state and alerts. |
| FR-017 | Operational status write path | Must | Availability is set only through `POST /api/v1/assets/{asset_id}/operational-status`, by an authenticated user or workflow adapter, with a reason. The sensor ingestion path cannot set it. |
| FR-018 | Availability provenance | Must | Every availability value exposes its source and timestamp, and an unconfirmed value renders as "not confirmed", never as a status word. |
| FR-019 | Stale availability | Must | An availability value with no confirming update within `status_stale_after` becomes `status_unknown` and is excluded from usable counts and transfer suggestions. |
| FR-020 | Camera absence is not an event | Must | No API accepts, and no screen displays, a state derived from the absence of a camera detection. A device that stops reporting produces a coverage alert, never an asset-level conclusion. |
| FR-021 | Confidence is presented as a score | Must | Sensor-derived values render as band words with the raw score labelled "uncalibrated". No surface states a probability of location or of shortage. |
| FR-022 | Coverage transparency | Must | Admins and supervisors can see which cameras and gateways are silent, and what they last reported. |
| FR-023 | No individual attribution | Must | No view, export or API response identifies who moved an asset, and no user-facing string contains "hoarding". |
| FR-024 | Human confirmation before action | Must | Redistribution and work-order actions require an explicit accept by an authorised user, recorded in `audit_logs`. |
| FR-025 | Device liveness is separate from detection | Must | Devices report a heartbeat distinct from asset detections. A device is `active`, `degraded` or `offline` according to its heartbeat age alone. A healthy camera with no detections in 24h is `active`, not `offline`. |
| FR-026 | A heartbeat carries no asset | Must | The heartbeat payload has no asset identifier and no zone. Accepting one creates no event row, no location estimate and no asset state change. |
| FR-027 | Seed data cannot assert availability | Must | An import registers assets as `status_unknown`. Any `available` value requires a named user or workflow adapter with a reason, including in demo data. |

## 9. Non-Functional Requirements

| Category | Requirement |
|---|---|
| Performance | API p95 response under 300 ms for ingestion in local prototype; dashboard search response under 1 second for seeded data. |
| Latency | Asset state updated within 2 seconds after receiving a simulated event batch. |
| Reliability | Idempotent ingestion and recoverable event processing. |
| Security | Role-based access, token-ready API boundary, no raw camera images stored by default. |
| Privacy | Store metadata only: asset ID, class, bounding box metadata, camera ID, timestamp and confidence. |
| Explainability | Every fused state includes reason code, confidence components and evidence references. |
| Maintainability | Modular services with tests around localization, fusion, alerts and forecasts. |
| Portability | Runs locally via Docker Compose or equivalent scripts. |
| Observability | Health endpoints, structured logs and sensor-health dashboard. |

## 10. Product Metrics

Every metric below is measured on **seeded scenarios on one machine**, unless the row says otherwise. That is a software-behaviour metric, not a hospital-performance metric, and the dashboard must label it as such.

| Metric | Definition | MVP target | What it actually measures |
|---|---|---|---|
| Search completion time | Time from search query to useful location result | Under 5 seconds in demo | UI responsiveness. Not nurse productivity. |
| Confidence score behaviour | Score increases on agreement, degrades on conflict and staleness | Holds across all seeded scenarios | That the formula responds to evidence. Not that the score is calibrated. |
| Disagreement detection recall | Seeded conflicts that are flagged with a reason | 100% of injected conflicts | Implementation correctness against seeded labels. |
| False-alert rate | Non-conflict scenarios flagged as conflict | Reported, with a target under 10% | Whether the conflict rule is too trigger-happy. |
| PAR alert correctness | Seeded below-PAR conditions that trigger alert | 100% of configured test cases | Inventory arithmetic. |
| Availability write-path integrity | Attempts to set `operational_status` via ingestion | 0 succeed | That the separation in §1.1 holds. |
| Absence-invariance | Asset state changes caused only by missing camera detections | 0 | That camera silence cannot move an asset. |
| Dashboard freshness | Time between event and UI visible state | Under 2 seconds in local demo | Pipeline latency. |
| API validity | OpenAPI schema coverage for endpoints | 100% MVP endpoints documented | Documentation completeness. |

Metrics deliberately **not** in this table, because the prototype cannot measure them and listing them would invite the claim: search-time reduction in minutes, cost savings, rental reduction, fleet reduction, room-level accuracy in a hospital, forecast precision against real admissions, payback period. These belong to a controlled pilot. See §3.2.1 of [[FloorTrack_AI_Detailed_Solution (3)]].

## 11. Constraints and Assumptions

- Prototype uses seeded floor plans, zones, assets, gateways and event playback.
- Accuracy is stated as room/zone-level for MVP, not centimeter-level.
- **BLE accuracy is site-specific and unproven in the prototype.** `path_loss_exponent`, gateway coordinates and zone polygons are fitted per deployment from walk-test data. Without that survey the only defensible statement is "zone-level estimate from N gateways". Do not present WCL output as room-level accuracy.
- **Camera AI outputs are simulated as metadata events; model training is not required for MVP.** A camera event is a positive observation only. Detection recall under real hospital occlusion is unknown to this project.
- BLE phase/AoA fields are optional adapters; RSSI and WCL are sufficient for baseline demo.
- Slack/Teams/CMMS integrations can run as mock webhook logs if credentials are not available.
- Hospital user research claims in demo should be framed as hypotheses unless locally measured.
- **Availability is provided by the user or an integration, not by the sensors.** The prototype seeds it; a deployment wires it to a cleaning system, nurse-call system or a confirmation step in the UI.
- **Seed data cannot be presented as an operational measurement.** Seeded assets default to `status_unknown` availability, so the demo shows "not confirmed" rather than a fabricated count of available equipment.

## 12. Release Definition

The MVP is releasable when the application can start locally, seed demo data, run BLE and camera simulators, update asset locations through the fusion engine, display searchable assets on the map, trigger PAR and shortage alerts, and expose OpenAPI documentation with repeatable test cases.

## 13. Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Sensor claims appear unrealistic | Reduces trust | Use zone-first language and confidence explanations. |
| UI overloads nurses | Low adoption | Design nurse view around one search action. |
| Simulators bypass real logic | Weak demonstration | Simulators must call same ingestion APIs as future hardware. |
| BLE RSSI is noisy | Wrong location | Use WCL, confidence reduction, freshness decay and camera validation. |
| BLE parameters uncalibrated | Zone estimate looks better than it is | Require a site survey before any accuracy claim; report fit residuals. |
| Camera occlusion | Missed visual evidence | BLE remains primary continuous signal; camera used as high-confidence checkpoint. |
| Camera silence misread as "missing asset" | Staff-blame incident, loss of clinical trust | Never derive state from absence; report coverage gaps instead (FR-020, ST-7). |
| Availability inferred from location | Wrong PAR counts and transfers | Separate write path, provenance on every value, staleness degradation (FR-017 to FR-019). |
| Seed script marks assets available, demo reads as a real count | An unconfirmed number presented as an operational measurement | Import registers assets as `status_unknown`; `bulk_import` is rejected by the provenance trigger, and demo availability is confirmed through the real endpoint with a named author (FR-027). |
| Healthy idle camera flagged offline | False alarm, and pressure to suppress real ones | Separate heartbeat from detection; `status` derives from heartbeat only (FR-025, FR-026). |
| Movement data used to monitor staff | Clinical cooperation collapses | No individual attribution, unit-level reporting only, retention limits, stated no-punitive-use rule (ST-1 to ST-8). |
| Confidence read as probability | Over-trust in a wrong location | Band words in the UI, raw score labelled uncalibrated (FR-021). |
| Alert fatigue | Users ignore alerts | Severity levels, deduplication and suppression windows. |
| Targets drift into claims | Credibility loss on scrutiny | Every unmeasured figure labelled target or scenario estimate; §9.1 in [[02_TRD]]. |
