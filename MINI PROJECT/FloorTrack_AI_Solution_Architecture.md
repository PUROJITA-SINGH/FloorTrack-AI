# FloorTrack AI — Hospital Asset Intelligence System
## Solution Architecture & Design (v1.1)

**Project:** FloorTrack AI (formerly "Aura-Fusion IPS")  
**Category:** Software · Healthcare Technology · IoT  
**Version:** 1.1  
**Date:** 2026-09-05  
**Document purpose:** Condensed architecture reference — end-to-end pipeline, component responsibilities, data model overview and the design principles that constrain every module.  
**Detail level:** Summary. The full design, research positioning and validation methodology live in [[FloorTrack_AI_Detailed_Solution (3)]].

**v1.0 → v1.1 — Revision log:**

| # | Review finding | Change |
|---|---|---|
| 1 | Original file was written in a non-UTF-8 encoding, corrupting em-dashes and the pipeline diagram | Rewritten as UTF-8; ASCII box-drawing used in the diagram |
| 2 | No document title, version or purpose | Metadata header + revision log added |
| 3 | No link to the full design document, so the summary read as the whole design | Cross-reference added; hierarchy between the two documents stated explicitly |
| 4 | Summary listed XGBoost smoothing and ML classification as part of the localization and fusion components, and described output as "zone/room-level" | Now WCL plus confidence, rules only in the minimum build, and zone-level output; optional ML is named as outside the minimum build |
| 5 | Condensed data model omitted `gateways`, `cameras`, `alert_actions` and `asset_status_history` | All present now, matching the 26 tables in [[05_BACKEND_SCHEMA]] |
| 6 | The two hard rules (no state from sensor silence, location ≠ availability) appeared nowhere in the architecture reference | Added as design principles and as §4.1 |
| 7 | No pointer to the canonical API contracts | Canonical endpoint list and pointer to [[02_TRD]] added |

> Scope principle: **Build the intelligence layer for real. Simulate the physical sensors honestly. Never simulate the software decision-making.**

---

# 1. Executive Summary

FloorTrack AI is a software platform for hospital asset tracking, inventory balancing and predictive shortage management. It ingests camera detection events and Bluetooth Low Energy telemetry through production-style APIs, fuses the evidence into a confidence-aware asset location, and presents staff with a searchable live floor map.

The MVP is intentionally software-only. Physical cameras, BLE tags, ESP32 gateways and hospital systems are represented by simulators that post the same JSON contracts future hardware would use. The dashboard, fusion engine, asset state management, PAR-level logic, shortage prediction, alerts and OpenAPI endpoints are built as real application components.

---

# 2. Core Solution Architecture

## 2.1 End-to-end pipeline

```text
 +------------+   +------------------+   +-------------------+   +------------------+
 | INGESTION  |-->| NORMALIZATION    |-->| LOCALIZATION      |-->| FUSION ENGINE    |
 | Camera+BLE |   | Validation &     |   | WCL + confidence  |   | Confidence-aware |
 | Events     |   | Deduplication    |   | Zone estimate     |   | Rule-based merge |
 +------------+   +------------------+   +-------------------+   +--------+---------+
                                                                            |
                                                                            v
 +------------------+   +-------------------+   +-------------------------+
 | ASSET STATE      |-->| INVENTORY / PAR   |-->| DASHBOARD & APIS        |
 | Repository       |   | Alerts & Forecast |   | Map, Search, Alerts     |
 +------------------+   +-------------------+   +-------------------------+
```

**Stage summary**

| # | Stage | Responsibility | Honest limit |
|---|---|---|---|
| 1 | Ingestion | Accept typed camera and BLE event payloads; reject malformed data | Does not run the detectors themselves |
| 2 | Normalization | Validate, deduplicate, align timestamps, resolve canonical asset identity | Cannot repair a bad sensor reading |
| 3 | Localization | Convert a batch of gateway readings into a zone with a confidence score | Zone-level only; not room-level and not centimetre-level |
| 4 | Fusion | Cross-validate camera crossings against BLE coordinates; emit confidence + conflict reasons | Never silently picks a winner when sensors disagree |
| 5 | Asset state | Maintain current location, status and full history per asset | Depends on upstream confidence; surfaces it |
| 6 | Inventory / Forecast | PAR comparisons, neutral imbalance scoring, demand-based shortage risk | Forecast horizon is declared, never implied |
| 7 | Dashboard / APIs | Live map, search, alerts, OpenAPI 3.1 surface | Read model; not the source of truth |

## 2.2 Key Components

| Component | Purpose | Technology |
|---|---|---|
| **Ingestion Layer** | Accept camera detection and BLE telemetry events | FastAPI REST endpoints (OpenAPI 3.1) |
| **Normalization** | Validate, deduplicate, and normalize incoming events | Pydantic schemas, timestamp alignment |
| **Localization Engine** | Convert a BLE reading batch into a zone plus confidence | Weighted Centroid Localization (WCL) over site-calibrated path loss |
| **Fusion Core** | Cross-validate multimodal evidence with confidence scoring | Deterministic rules; ML classification optional and outside the minimum build |
| **Asset Repository** | Maintain canonical asset state and location history | PostgreSQL |
| **Inventory / PAR Engine** | Ward-level tracking, imbalance detection, redistribution | Business logic layer |
| **Shortage Prediction** | Forecast demand-based shortages | Transparent formula model over demand events |
| **Dashboard / APIs** | Live searchable map and integrations | REST APIs, WebSocket updates |

## 2.3 Two Independent Pipelines, One Verdict

A deliberate design choice: semantic extraction and spatial verification run as **separate** pipelines whose outputs are fused, rather than one pipeline that trusts itself.

| Pipeline | Question it answers | Failure mode it owns |
|---|---|---|
| **Camera / vision** | What is this asset, and did it cross a chokepoint? | Occlusion, look-alike confusion, missed small objects |
| **BLE / radio** | Which zone is the tag closest to right now? | Multipath, wall bleeding, sparse receiver density |
| **Fusion** | Do the two agree, and how much do we trust that? | Neither — it reports the disagreement instead |

When the pipelines agree, confidence rises. When they conflict, the system emits a named review state (`sensor_disagreement`) with a specific reason — dead tag, signal bleeding, camera occlusion, unknown asset — and retains the last known zone under a stale flag. It does not pick a side silently, and it does not treat one camera's silence as supporting evidence.

---

# 3. Data Model Overview

The system separates static master data from dynamic operational state, so a new sensor type can be added without redesigning the core model.

| Layer | Entities | Rationale |
|---|---|---|
| **Master data** | `facilities`, `floors`, `zones`, `asset_types`, `assets`, `asset_identifiers`, `tags`, `gateways`, `cameras` | Stable reference data; changes rarely |
| **Event stream** | `camera_events`, `ble_events`, `ble_readings`, `demand_events` | Append-only evidence; the audit trail |
| **Derived state** | `location_estimates`, `fusion_decisions`, `fusion_evidence`, `asset_current_state`, `asset_location_history` | Reproducible decisions; every row traceable to the events that produced it |
| **Operations** | `par_levels`, `inventory_snapshots`, `alerts`, `alert_actions`, `forecast_snapshots` | Business-layer outputs |
| **Governance** | `users`, `asset_status_history`, `audit_logs` | Role-based access, availability provenance and change attribution |

Full column-level definitions are in [[05_BACKEND_SCHEMA]] and §16 of [[FloorTrack_AI_Detailed_Solution (3)]].

The canonical write surface is four endpoints — `POST /api/v1/events/camera`, `POST /api/v1/events/ble`, `POST /api/v1/sensors/{sensor_id}/heartbeat` and `POST /api/v1/assets/{asset_id}/operational-status` — with payload shapes, the confidence formula and the shortage indicator defined in [[02_TRD]]. This summary does not restate them, because a second copy of a contract is a second thing to get wrong.

---

# 4. Design Principles

| Principle | Implementation | Consequence for reviewers |
|---|---|---|
| **Software-only, honest simulation** | Simulators feed the real APIs with identical contracts; no decision logic in simulators | Every algorithmic claim is testable on one machine with no hardware |
| **Confidence-aware, explainable** | Every location estimate carries confidence, freshness, sensor disagreement and an evidence trail | A low-confidence answer is a legitimate output, not a failure |
| **Privacy-first** | No raw video frames stored; only processed metadata accepted | No facial recognition, no patient imagery in the data model |
| **Zone-first, not false precision** | Output resolves to a zone; sub-metre or room-level coordinates are never presented as clinical truth | Avoids overclaiming accuracy the prototype cannot deliver |
| **Neutral language** | Imbalance scoring is operational, never accusatory; no department is labelled a "hoarder" | Recommendations read as balancing advice, not blame |
| **Open standards** | OpenAPI 3.1 documented; modular, replaceable components | No vendor lock-in; adapters conform to a versioned event schema |
| **Auditability** | Fusion decisions and state changes logged with timestamps, and status changes carry an attributed actor | Any recommendation can be replayed from stored inputs |
| **Absence is not evidence** | Camera events are positive observations only; no column or event type can hold "not seen" | Sensor silence yields a coverage figure and decaying confidence, never a state change |
| **Liveness ≠ detection** | Devices heartbeat independently of anything they observe; `status` derives from `last_heartbeat_at` only | A camera in a quiet corridor stays `active`, and a genuinely dead one is still reported |
| **Location ≠ availability** | `operational_status` has its own write path, provenance and staleness policy | A stale or wrong zone can never become a wrong PAR count |

## 4.1 The rules that constrain everything above

These are the constraints most likely to be quietly violated by a later change, so they are stated here rather than left to convention. All are enforced in code and schema, and all are specified canonically in [[02_TRD]] §4.

1. **Sensor silence produces no state.** A camera that reports nothing, or a gateway that hears no tag, is not evidence about any asset. There is no field, table or flag for "not seen", so no code path can derive a location, a status or a missing-asset alert from the absence of rows. Silence produces a coverage figure for the affected zones and a confidence that decays with staleness — nothing else.
2. **Device liveness is a separate signal.** A heartbeat proves a device is running; it says nothing about any asset, and carries no asset identifier. A device is `active`, `degraded` or `offline` on heartbeat age alone, so a healthy camera with no detections for a day stays `active`. Conflating liveness with detection is how a quiet corridor gets reported as a fault.
3. **Location and availability are separate facts.** Location is written by sensor ingestion and is never authoritative about availability. `operational_status` is written only by a named user or workflow adapter through `POST /api/v1/assets/{asset_id}/operational-status`, defaults to `status_unknown`, and degrades to `status_unknown` when its confirmation window elapses. `status_unknown` is excluded from usable counts, because "we do not know" is not "available". An import registers assets but never confirms them.

---

# 5. Scope Doctrine

> **Build the intelligence layer for real. Simulate the physical sensors honestly. Never simulate the software decision-making.**

FloorTrack AI is a **software-only** project. The core product is the ingestion, normalization, localization, sensor-fusion, inventory, forecasting, dashboard and integration software. Physical cameras, BLE tags, gateways and hospital networks are external systems that may provide data in a future deployment.

The prototype must run on a single computer without any physical hardware. Simulated events must use the same API contracts that future hardware integrations will use.

Explicit in-scope / out-of-scope boundaries are in §2 of [[Documentation]] and its acceptance criteria in §2.5. Personal role boundaries are in §1.3 of the same document.
