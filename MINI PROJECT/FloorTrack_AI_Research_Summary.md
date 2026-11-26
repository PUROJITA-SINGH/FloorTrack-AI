# FloorTrack AI — Research Summary

**Project:** FloorTrack AI — Hospital Asset Intelligence & Inventory Management  
**Category:** Software · Healthcare Technology · IoT  
**Version:** 1.1  
**Date:** 2026-09-05  
**Document purpose:** Condense the technical foundations, the design rationale behind each choice, and the claims the prototype is and is not allowed to make.  
**Detailed source analysis:** [[RESEARCH PAPERS]] (25 sources, indexed in §1). **Full design:** [[FloorTrack_AI_Detailed_Solution (3)]].

---

# 1. Project Context

FloorTrack AI is a software-only hospital asset intelligence prototype focused on real-time asset tracking, inventory balancing and predictive shortage management in hospital environments. It fuses two imperfect sensor modalities — camera detections and BLE radio telemetry — into a single confidence-aware asset location, then turns that location into operational decisions: find, balance, predict, act.

## 1.1 The Problem

Hospitals routinely lose operational visibility of movable medical equipment such as infusion pumps, wheelchairs, telemetry monitors, specialty beds and bladder scanners.

| Symptom | Consequence |
|---|---|
| Staff cannot find equipment quickly | Wasted clinical time, delayed care |
| Departments hold devices in reserve against future shortage | Inaccurate inventory assumptions facility-wide |
| "Phantom shortages" drive purchasing | Over-procurement and rental cost |
| No single source of truth | Capital waste decisions made without evidence |

## 1.2 Why Single-Source Systems Fail

| Single source | How it fails in a hospital |
|---|---|
| **BLE / RSSI only** | Multipath and shadow fading from concrete, elevators and machinery; signal bleeding across rooms and floors; accuracy degrades sharply where receiver density is sparse |
| **Camera / vision only** | Line-of-sight occlusion — sheets, curtains, closed cabinets; look-alike packaging causes class confusion; small or distant objects missed |
| **Barcode / RFID scanning only** | Requires staff to stop and scan; compliance collapses under workload; no continuous position |
| **Legacy RTLS (UWB / ceiling readers)** | Accurate but capital-intensive, proprietary and slow to deploy |

## 1.3 The Gap This Project Targets

No existing system in the sources combines **all** of the following in one workflow:

1. Two independent evidence pipelines fused rather than one pipeline trusting itself
2. Confidence and freshness reported on every location
3. Disagreement surfaced as a designed `sensor_disagreement` review state rather than a silent wrong answer
4. Zone-level accuracy claimed honestly, without false precision
5. Neutral, non-accusatory redistribution language
6. No state of any kind derived from the absence of a sensor event
7. Availability recorded separately from location, with an attributed source and an expiry

---

# 2. Technical Foundations

## 2.1 Localization Techniques

| Technique | Role in this system | Honest limitation |
|---|---|---|
| **Weighted Centroid Localization (WCL)** | Primary zone estimator from RSSI | Degrades in sparse-receiver zones; error can exceed 2 m |
| **Signal fingerprint classification** | Improves zone discrimination over time | Needs multi-date collection to avoid overfitting one furniture layout |
| **Phase-based / AoA ranging** | Optional adapter, validated against a gateway's declared capabilities | Needs phase or angle data that commodity receivers and the demo do not provide — **adapter interface only, and no accuracy figure is claimed from it** |
| **Bluetooth AoA / BLE 5.1 direction finding** | Documented future path to finer-than-zone accuracy | Needs antenna arrays; not in the prototype |
| **Sensor fusion with motion (IMU/PDR)** | Documented future path through low-density zones | Requires tags with IMUs — not in the prototype. Low density is reported as reduced coverage, never as a missing asset |

**Design consequence:** the system outputs a **zone**, and reports how much it trusts that zone. It does not present a centimetre coordinate it cannot defend, and it never reports room-level accuracy.

## 2.2 Computer Vision for Asset Recognition

**Nothing in this table runs in the prototype.** The camera pipeline is a **simulator** that emits the same JSON event shape a detector would — category, serial string, bounding box, timestamp. These components are named because the cited literature uses them, and their reported performance belongs to that literature, not to this system.

| Component | Role in a future deployment | Honest limitation |
|---|---|---|
| **Lightweight YOLO-family class detectors** | Asset category detection at chokepoints | Reported edge-validated, not hospital-validated, and not trained here |
| **Character-level OCR** | Reading printed asset IDs | Requires legible, front-facing labels; the 130+ FPS figure quoted in other documents is that work's result on their hardware |
| **Detector variants with routing attention (BiFormer-style)** | Separating look-alike packages under occlusion | Reported to tolerate up to ~48% occlusion in lab/pharmacy settings, not corridors — **not claimed here** |
| **Display-reading CNN** | Retrofitting "dumb" devices to emit telemetry | Out of scope for the prototype |

## 2.3 Machine Learning Approaches

| Approach | Use | Status and guardrail |
|---|---|---|
| **XGBoost smoothing** | Filter RSSI noise, mitigate device heterogeneity | **Optional, outside the minimum build.** If used, it must be a real calculation with recorded outputs, never a hardcoded branch — and it must never remove the visible confidence band |
| **XGBoost classification** | Decide whether camera and BLE evidence agree | **Optional, outside the minimum build.** The minimum build uses deterministic rules with human-readable reasons |
| **Confidence scoring** | Weighted, transparent score per location: `0.35*ble_quality + 0.30*camera_confidence + 0.15*identity_confidence + 0.10*temporal_alignment + 0.10*zone_consistency - conflict_penalty - stale_penalty`, clamped 0–1 | Canonical in [[02_TRD]] §4.5.3, with each term defined in §4.5.3.1 and the missing-input policy in §4.5.3.2. It is an **uncalibrated score, not a probability** — research shows machine confidence correlates only weakly with true accuracy, so it is never reported as "95% sure". Never collapse it to a bare boolean |
| **Transparent formula forecasting** | Demand-based shortage indicator over usable counts | Stated horizon and assumptions, with `calibrated = false` stored beside it; not a black-box ML claim |

---

# 3. Design Rationale

| Decision | Rationale | Alternative rejected because |
|---|---|---|
| **Software-only, simulate sensors honestly** | Lets every algorithmic claim be tested on one machine; focuses effort on the intelligence layer | Mocking the decision logic would make the prototype unfalsifiable |
| **Zone-first output** | Zone accuracy is what hospital operations actually need; false precision is worse than honest coarseness | Centimetre claims would be indefensible with the available data |
| **Two independent pipelines, fused** | Disagreement between modalities is itself the signal; a single self-trusting pipeline hides its own errors | Sequential processing bakes one modality's errors into the other |
| **`sensor_disagreement` as a designed state** | Research shows machine confidence correlates only weakly with true accuracy; the system must be honest | Forced binary PASS/FAIL would manufacture confident wrong answers |
| **Evidence retained for every decision** | Any recommendation must be replayable and auditable | Black-box scores cannot be defended to a biomedical engineer |
| **Neutral imbalance language** | The goal is operational balancing, not staff surveillance | Accusatory framing destroys clinical adoption regardless of accuracy |
| **Absence is not evidence** | A silent camera is not evidence about any asset; the only outputs of silence are a coverage figure and decaying confidence | Absence-derived state produces alerts staff cannot reproduce, and they stop opening the dashboard |
| **Location and availability are separate facts** | A confident location never implies an asset is free; `operational_status` is written only by a user or workflow adapter, with provenance and expiry | Inferring availability from location turns a stale zone into a wrong PAR count and a transfer built on it |
| **No raw video storage** | Patient and staff privacy; only processed metadata is needed downstream | Retaining frames creates a security and compliance burden with no product value |
| **OpenAPI 3.1 + versioned event schema** | Hardware neutrality and no vendor lock-in | Proprietary contracts would block the ESP32/low-cost path entirely |

---

# 4. Evidence Discipline

## 4.1 What the Prototype Must Not Claim

These outcomes require a controlled hospital pilot and verified financial data. They are **not** results of this project:

- 90% lower total cost of ownership
- 20% reduction in rental costs
- 30 or more minutes saved per shift
- 15–30% reduction in equipment fleet size
- Room-level or sub-metre accuracy in a live hospital
- A sub-two-minute search time
- A guaranteed payback period
- Any accuracy figure for the confidence score, which is **uncalibrated by design** — it is a transparent weighting of evidence, not a probability of being right

## 4.2 How to Speak About Numbers

| Claim type | How to present it |
|---|---|
| Measured in this prototype | State it plainly, with the test that produced it |
| Literature-derived | Cite the source, and note the conditions it was measured under — lab, corridor or ward are not interchangeable |
| Scenario estimate | Label it explicitly as a model output with its assumptions shown |
| Target not yet measured | Mark it as a target, with the measurement planned |

A recurring failure in the source literature worth naming: **a sub-metre result in a controlled lab does not become a sub-metre result in a hospital.** Concrete, elevators, metal equipment and staff movement are not edge cases there, they are the environment. Where a figure comes from favourable conditions, this project either cites it with those conditions attached or does not use it.

Full evidence rules and the parameterised TCO model are in §3.2 of [[FloorTrack_AI_Detailed_Solution (3)]]. The build contracts — endpoints, the confidence formula and bands, the shortage indicator, retention — are canonical in [[02_TRD]] and [[05_BACKEND_SCHEMA]].

---

# 5. Key Differentiators

- **Honest simulation with real software logic** — sensors are simulated; fusion, confidence, alerts and forecasting are real code
- **Explicit confidence and disagreement reporting** — the system says when it does not know, and never derives state from silence
- **Location and availability kept apart** — availability is user- or adapter-owned, attributed and expiring, so a stale zone can never become a wrong inventory count
- **Neutral redistribution focus** — balancing advice, not blame
- **Evidence-centric audit trail** — every location change is replayable from stored inputs
- **Designed for explainability to clinical staff** — a nurse gets an answer plus a reason, not a dashboard

---

# 6. Related Documents

| Document | Contents |
|---|---|
| [[RESEARCH PAPERS]] | 25 annotated sources, indexed; research synthesis in §12 |
| [[FloorTrack_AI_Detailed_Solution (3)]] | Full design (§0–§22), validation methodology, evidence rules |
| [[FloorTrack_AI_Solution_Architecture]] | Condensed architecture and design principles |
| [[SOLUTION 1 - IDEA PHASE -1]] | Idea-phase record: honest limitations and mitigation strategies |
| [[Documentation]] | Project overview, role, scope, hardware assumptions, functional requirements |
