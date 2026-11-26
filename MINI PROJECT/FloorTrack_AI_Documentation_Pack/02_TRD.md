# Technical Requirements Document (TRD) — FloorTrack AI

**Project:** FloorTrack AI  
**Category:** Software-only hospital asset intelligence prototype  
**Version:** 1.2  
**Date:** 2026-09-05  
**Revised:** 2026-10-06  
**Prepared for:** Product, engineering, design and implementation teams  

> Scope principle: Build the intelligence layer for real. Simulate the physical sensors honestly. Do not simulate software decision-making.

> **Canonical contract notice.** This document is the single source of truth for the API paths (§5), the event payloads (§5.2, §5.3, §5.4), the confidence formula and bands (§4.5.3, with every term defined in §4.5.3.1), device liveness (§4.9), and the shortage risk indicator (§4.8.2). Where another FloorTrack AI document shows a different path, field name, formula or threshold, **this document wins** and the other document is out of date. Formulas here are implemented exactly as written; the worked examples in §4.5.3 and §4.8.3 are computed from them.

---

## 1. Technical Overview

The system is a modular web application consisting of data ingestion APIs, event normalization, localization, sensor fusion, asset state storage, workflow/alert logic, forecasting services, a dashboard frontend and simulation runners. The prototype must run without physical devices while preserving future hardware contracts.

## 2. Reference Architecture

```text
Simulated BLE CSV Player ─┐
                          ├─> Ingestion API ─> Event Normalizer ─> Event Store
Simulated Camera Player ──┘                         │
                                                    ▼
                                    Identity Resolution Service
                                                    │
                                                    ▼
                             Localization Engine + Floor Geofence Service
                                                    │
                                                    ▼
                                  FloorTrack AI Fusion Core
                                                    │
                 ┌──────────────────────────────────┼─────────────────────────────┐
                 ▼                                  ▼                             ▼
          Asset State Store                  Inventory Engine              Sensor Health
                 │                                  │                             │
                 ▼                                  ▼                             ▼
        Web Dashboard API              PAR/Redistribution Alerts       Admin Diagnostics
                 │                                  │
                 ▼                                  ▼
      React/Next.js UI + SVG Map       Slack/Teams/CMMS Webhook Adapter
```

## 3. Recommended Technology Stack

| Layer | Recommended technology | Notes |
|---|---|---|
| Frontend | React + TypeScript, Vite or Next.js | Search, floor map and dashboards. |
| Map rendering | Inline SVG floor plans, D3 optional | Simple, local, no external tiles required. |
| Backend API | Python FastAPI or Node/NestJS | FastAPI preferred for OpenAPI and algorithm modules. |
| Database | PostgreSQL | JSONB fields for flexible event evidence; PostGIS optional future upgrade. |
| Cache/realtime | Redis + WebSocket/SSE | Optional for MVP; polling is acceptable for demo. |
| Background jobs | Celery/RQ or FastAPI background tasks | Alert evaluation, forecast recomputation. |
| Simulation | Python runners reading CSV/JSON | Posts to real API contracts. |
| Auth | JWT-ready RBAC | MVP can seed demo users. |
| Testing | Pytest + Playwright | Unit, integration and UI smoke tests. |
| Packaging | Docker Compose | API, DB, frontend and simulators. |

## 4. Component Requirements

### 4.1 Ingestion API

- Accept camera and BLE events through versioned endpoints.
- Validate request bodies against schema.
- Attach ingestion timestamp and source metadata.
- Enforce idempotency with event_id or source_event_hash.
- Return normalized event ID and processing status.

### 4.2 Event Normalizer

- Convert external IDs to canonical IDs.
- Standardize timestamps to UTC.
- Clamp/validate confidence values to 0.0–1.0.
- Reject unknown camera/gateway/zone IDs unless configured for auto-registration.
- Preserve raw payload in controlled JSONB field for audit/debugging.

### 4.3 Identity Resolution

- Map BLE tag UUIDs, printed asset IDs, serial numbers and QR/barcode IDs to `asset_id`.
- Support merge and alias history to prevent data loss.
- Flag unresolved events for admin review.

### 4.4 Localization Engine

- **Require at least two distinct gateways before producing any position.** One gateway yields a distance estimate and a centroid that is trivially that gateway's own coordinates, which is not a location. See §5.3 for the accept-and-store rule for single-gateway batches.
- Compute BLE Weighted Centroid Localization from multiple gateway observations.
- Determine likely zone through floor geofence or nearest zone center.
- Compute signal quality as `ble_quality`, defined with its four sub-scores in §4.5.3.1. That section is canonical; this bullet only names the inputs.
- Return candidate locations, not only one final point.

**Calibration requirement.** `path_loss_exponent`, `tx_power` and the zone polygons are **site-specific**. WCL on uncalibrated parameters produces a zone estimate, not a measured position. Before any accuracy statement is made about a deployment, the site must be surveyed: gateway coordinates confirmed, a path-loss exponent fitted from walk-test data, and zone polygons drawn from the actual floor plan. Until that survey exists, the only defensible accuracy statement is "zone-level estimate from N gateways" with the fit residuals reported. Do not present WCL output as room-level accuracy without site test data.

Baseline WCL formula:

```text
weight_i = 1 / max(distance_estimate_i, epsilon)^p
x = sum(weight_i * gateway_x_i) / sum(weight_i)
y = sum(weight_i * gateway_y_i) / sum(weight_i)
```

For RSSI-only distance estimate:

```text
d = 10 ^ ((tx_power - rssi) / (10 * path_loss_exponent))
```

The server computes x/y, zone and signal quality. Clients post measurements only; see §5.3.

### 4.5 Fusion Core

#### 4.5.1 Evidence semantics

This is the rule that keeps the system honest, so it is stated first:

| Sensor | What an event proves | What it does **not** prove |
|---|---|---|
| **Camera** | A **positive observation**: the asset was visible in that camera's field of view, at that crossing, at that time. | It does **not** prove the asset did not pass when the camera saw nothing. A non-detection may mean occlusion (sheet, curtain, staff, door), being outside the field of view, too small or too distant to detect, or a missed classification. |
| **BLE** | A **constraint**: the tag was within radio range of the reporting gateways, with the measured signal strength. | It does **not** prove the asset is in the room whose zone received the strongest reading. Multipath, wall bleeding and gateway asymmetry all move the centroid. |

Consequences the implementation must honour:

1. **Absence of a camera event is never evidence of absence of transit.** The system must not infer "did not move", "stolen", "missed" or "left the floor" from missing camera detections. Missing camera data only lowers camera weight; it cannot move an asset or close a case.
2. **Camera events are only strong evidence at known crossings.** A camera configured as a doorway checkpoint with a direction of `enter` or `exit` anchors a zone transition. A `seen` event in an open corridor view confirms presence, not a transition.
3. **BLE-only zones are estimates.** They are labelled as such in the UI and in the explanation string.
4. **A disagreement flag is never resolved by silently preferring one sensor.** The conflict is recorded with both readings, and a human decides.

#### 4.5.2 Fusion output

Fusion output must include:

- canonical asset_id
- final zone_id
- x/y map coordinates
- confidence score
- confidence band
- `confidence_breakdown` — every input term and penalty as computed, so the score is hand-recomputable (§4.5.3.1)
- state reason code
- evidence event IDs
- `decision_status`, which **overrides** `confidence_band` when the evidence contradicts itself
- freshness timestamp
- human-readable explanation

`confidence_band` and `decision_status` are separate stored fields, and the relationship between them is a precedence rule, not a derivation:

| Condition | `confidence_band` | `decision_status` |
|---|---|---|
| No conflict | band from score | `high_confidence` / `medium_confidence` / `low_confidence` / `stale`, mirroring the band |
| Non-adjacent conflict, any score | band from score — still computed and stored | `sensor_disagreement` |

So a repeated cross-zone conflict can leave `confidence_band = medium` while `decision_status = sensor_disagreement`. The band answers *how good is this evidence*; the status answers *should the location be trusted without checking*. Collapsing them into one field forces the system to pick an answer to the second question using data intended only for the first, and the conflict gets dropped whenever the arithmetic happens to land in a reassuring band. The arithmetic for this case is in §4.5.4.

Decision table:

| BLE evidence | Camera evidence | Output behavior |
|---|---|---|
| Strong, fresh | Strong, same/adjacent zone | High confidence; update state. |
| Strong, fresh | Missing/stale | Medium confidence; BLE-derived state. |
| Weak/noisy | Strong, fresh | Camera checkpoint dominates; reduce continuous confidence. |
| Strong, fresh | Strong, conflicting non-adjacent zone | Mark sensor disagreement; do not overstate certainty. |
| Stale | Stale | Keep last known state with stale warning. |
| None | Strong | Camera-only update, lower confidence after time decay. |
| Strong | Weak/below threshold | BLE-derived state; camera stored as weak corroboration only. |
| None (0–1 gateway) | Any | No position. Reading is stored as evidence; no `location_estimates`, `asset_current_state` or `fusion_decisions` row (§5.3). |

The decision table selects behaviour; the formula in §4.5.3 assigns the number. They are deliberately separate, because a table that also tried to assign bands would have to restate every weight, and a second copy of a weighting is a second thing to get wrong. Where the table says "medium confidence", the band comes from the score — and the single-modality ceilings in §4.5.3.2 guarantee the table's intent and the formula's arithmetic agree.

#### 4.5.3 Confidence formula

```text
confidence = clamp(
  0.35 * ble_quality +
  0.30 * camera_confidence +
  0.15 * identity_confidence +
  0.10 * temporal_alignment +
  0.10 * zone_consistency -
  conflict_penalty -
  stale_penalty,
  0, 1
)
```

The formula is not implementable until each of the seven terms is defined, so they are specified here rather than left to the implementer. The weights sum to 1.00 before penalties, which is what keeps a missing-input policy from silently rescaling the score (see §4.5.3.2).

#### 4.5.3.1 Component definitions

All inputs are clamped to 0.00–1.00 before use, and each term is recorded in `fusion_decisions.confidence_breakdown` so any score can be recomputed by hand.

| Term | Definition |
|---|---|
| `ble_quality` | The four-term sub-score defined immediately below. Computed server-side from stored readings, **never** taken from a client field. |
| `camera_confidence` | `model.confidence` of the camera event in the temporal window, clamped to 0–1. If several, the **highest**-confidence event wins. 0.0 if no camera evidence is in the window. |
| `identity_confidence` | 1.0 for an exact identifier match on an active `asset_identifiers` row. 0.6 for an alias or fuzzy match. **0.0 if unresolved** — an unresolved identifier produces no fusion decision at all, per §4.3. |
| `temporal_alignment` | `max(0, 1 - abs(camera_time - ble_time) / temporal_window)` with `temporal_window` = 90s (§8.4). Exactly 1.0 within the same second; 0.0 once the two are 90s or more apart. 0.0 if only one modality is present. |
| `zone_consistency` | 1.0 same zone. 0.5 adjacent zones per `zones.adjacency_json`. 0.0 non-adjacent. 1.0 for single-modality evidence, where there is no conflict to score — see the note below. |
| `conflict_penalty` | 0.00 no conflict. 0.15 single non-adjacent disagreement. 0.30 repeated disagreement (2+ occurrences within 10 minutes). Always 0.00 for single-modality evidence. |
| `stale_penalty` | `0.05 * floor(age_minutes / 5)`, capped at 0.20, where `age` is time since the newest evidence in the window. Fresh evidence = 0. |

One choice in that table needs defending. `zone_consistency` scores 1.0 for single-modality evidence, where there is no second zone to be consistent *with*. Scoring it 0.0 would be defensible arithmetic but wrong in effect: the term exists to measure agreement, and with nothing to disagree with there is no disagreement. The single-modality ceiling is already enforced by the missing terms (§4.5.3.2), so setting this one to 0.0 would double-penalise the same absence — once through a real absent signal and once through a proxy for it.

**`ble_quality` in full.** This is the term implementations most often got wrong, because the earlier revision of this section said only "using gateway count, RSSI spread, freshness and optional phase/AoA" without ever saying how. It is a weighted sub-score:

```text
ble_quality = clamp(
  0.40 * gateway_count_score +
  0.30 * rssi_spread_score +
  0.20 * freshness_score +
  0.10 * capability_score,
  0, 1
)
```

| Sub-score | Definition | 0 when | 1 when |
|---|---|---|---|
| `gateway_count_score` | `min(distinct_gateways / 4, 1)` | no gateways at all (an empty `readings` array, which produces no position regardless) | 4 or more distinct gateways |
| `rssi_spread_score` | `1 - clamp((stdev_rssi - 5) / 15, 0, 1)` | stdev ≥ 20 dB | stdev ≤ 5 dB |
| `freshness_score` | `max(0, 1 - age_seconds / 60)` | 60s+ old | same second |
| `capability_score` | 1.0 if a phase/AoA reading was supplied by a gateway whose `capabilities` include it; otherwise 0.5 | never 0 in the MVP, because no MVP gateway has those capabilities | phase or AoA used |

`stdev_rssi` is the standard deviation of the RSSI readings **for the tag inside this event**, computed in dB, not of the gateway-reported rssi values pooled across tags or across the floor. Pooling is the easy mistake here: a building-wide RSSI distribution would return a plausible-looking spread score for every tag at once, and the term would stop discriminating between a tag sitting between two gateways and one drifting through a metal door. With a single reading in the event, the standard deviation is undefined; the sub-score is then set to 0 (worst spread), since there is no spread to reward.

`age_seconds` is measured from the **newest** reading in the event, not the oldest and not the event timestamp. An event whose newest reading is 2 seconds old is fresh even if its first reading was 30 seconds ago.

Two gateways do not score well, and that is correct. At exactly 2, `gateway_count_score = 0.50` contributes `0.20` of the `0.40` gateway weight, so a two-gateway position is capped well below a four-gateway one even with perfect spread and freshness. Two gateways is the minimum that yields an honest centroid, not the minimum that yields a good one, and the sub-score says so.

The forced-zero rule below two gateways is the important part, and it sits **outside** this sub-score rather than inside it. Left to the formula, one gateway would score `gateway_count_score = 0.25`, giving `ble_quality` somewhere around 0.15 with good RSSI and fresh data — a low-band *position* centred on that gateway's own coordinates, which is precisely the confident-looking wrong answer §4.5.1 exists to prevent. Below two distinct gateways `ble_quality` is defined as `0` and no `location_estimates` row is written (§5.3).

Note that `capability_score` is floored at 0.5 rather than 0 so that an RSSI-only deployment is not permanently penalised relative to one with phase hardware. It contributes at most 0.05 of the total, which is below the resolution the bands can express anyway.

#### 4.5.3.2 Missing sensor inputs

When one modality is absent, the term is **zero** and the reason is recorded. It is not omitted, because omitting a term would silently rescale the remaining weights and make a camera-only position score as highly as an agreeing one — the precise failure this weighting exists to prevent.

| Situation | Behaviour |
|---|---|
| BLE evidence absent (camera-only) | `ble_quality = 0` and `temporal_alignment = 0`. Maximum attainable is `0.30 + 0.15 + 0.10 = 0.55`, which is the bottom of the medium band, so the result can reach `medium_confidence` but **never** `high_confidence`. Matches the decision table row "None / Strong → camera-only update, lower confidence". |
| Camera evidence absent (BLE-only) | `camera_confidence = 0` and `temporal_alignment = 0`. Maximum attainable is `0.35 + 0.15 + 0.10 = 0.60`, also inside the medium band. Matches "Strong, fresh / Missing, stale → BLE-derived state". |
| Both absent | No fusion decision. Last known state is retained with a stale flag per §4.5.2. No score is written, because a score with no evidence in its window is not a measurement of anything. |
| Identity unresolved | No fusion decision (§4.3). Stored for admin review. |
| Unresolved event inside an otherwise valid window | Contributes **0** to `camera_confidence` and is listed in `fusion_evidence`. It never silently counts as neutral evidence. |

The two ceilings are a useful design check: a single-modality position cannot reach the high band, so "high confidence" always implies at least two independent sources agreeing. If an implementation ever produces a high-band score with one source, a term is being set incorrectly. That is the test.

It also means a single-modality result can never exceed 0.60 — well inside the medium band, and never `low`. That is deliberate. A camera that saw a pump cross a doorway at 0.91 confidence has good evidence; reporting it as *low* would be as dishonest as reporting it as *high*, and it would push staff toward ignoring the medium band entirely once they noticed it was doing the work of the high band.

**Determinism requirement.** Two implementations given the same evidence rows must produce the same score to two decimal places. This requires rounding `ble_quality` and each penalty to 2 decimals *before* the weighted sum, not after. Floating-point accumulation order otherwise makes cross-implementation comparison meaningless, which would defeat the purpose of publishing the formula.

**Canonical confidence bands.** These thresholds are the only bands used anywhere in the product. They set `confidence_band`, and — absent a conflict, per the precedence rule in §4.5.2 — they also set `decision_status` to the matching value.

| Score | `confidence_band` | `decision_status` (no conflict) | UI marker |
|---|---|---|---|
| 0.80–1.00 | high | `high_confidence` | Green, solid outline |
| 0.55–0.79 | medium | `medium_confidence` | Amber, dotted outline |
| 0.30–0.54 | low | `low_confidence` | Orange, warning icon |
| < 0.30 | stale | `stale` | Grey, clock icon |

The `< 0.30` row is written as `stale` in both fields rather than as two alternatives. A sub-0.30 score means the evidence is too old or too weak to act on, and leaving "or `unknown`" in a column the schema declares `not null` invites an implementer to invent a third value that nothing else in the system expects. The "unknown" state that genuinely needs distinguishing is *no score exists at all* (§4.5.3.2), which is the absence of a row, not a low value.

**A confidence score is not a probability.** It is an uncalibrated weighted index of evidence quality. It has not been fitted against ground-truth locations, so it must not be read as "88% chance the asset is in Ward 4A". Only after a deployment has collected labelled location observations may the score be calibrated against measured correctness, and only then may it be expressed as a probability. Until then:

- The UI shows the band (`High` / `Medium` / `Low`), not a bare percentage, wherever the number could be mistaken for a probability. Showing the raw score is allowed only when it is labelled "score".
- Documentation, dashboards and slides use the phrase *confidence score*, never *confidence* / *accuracy* / *chance*.

#### 4.5.4 Worked example

Evidence for P-042: three gateway readings (WCL zone `WARD_4A`, `ble_quality = 0.82`), a camera doorway `enter` into `WARD_4A` at `model.confidence = 0.91` (`camera_confidence = 0.91`), resolved printed ID (`identity_confidence = 1.0`), camera and BLE 8 seconds apart inside the 90s window (`temporal_alignment = 0.91`), same zone (`zone_consistency = 1.0`), no conflict and no staleness:

The `0.82` is itself computed, not assumed — three gateways (`0.75`), per-event RSSI stdev of 6 dB (`0.93`), newest reading 3 seconds old (`0.95`), RSSI-only (`0.50`): `0.40*0.75 + 0.30*0.93 + 0.20*0.95 + 0.10*0.50 = 0.30 + 0.279 + 0.19 + 0.05 = 0.819`, rounded to `0.82`. Every number in this example is reproducible from §4.5.3.1, and the unit test in §8.2 asserts the total, not the inputs.

```text
confidence = 0.35*0.82 + 0.30*0.91 + 0.15*1.0 + 0.10*0.91 + 0.10*1.0 - 0 - 0
           = 0.2870 + 0.2730 + 0.1500 + 0.0910 + 0.1000
           = 0.9010
```

`temporal_alignment` is `1 - 8/90 = 0.91`, not `1.0`. That matters for a reason worth being explicit about: rounding an eight-second gap up to "perfectly aligned" would overstate the agreement the score claims, and eight seconds is not a rounding error at a 90-second window. Small overstatement in every term is how an uncalibrated score starts behaving like a probability, which is the one thing §4.5.3 forbids.

`0.9010` falls in the `high_confidence` band (0.80–1.00), so `decision_status = high_confidence` and `reason_code = ble_camera_agree`.

Two checks belong with this example, because a formula that is only ever exercised on agreeing evidence has not been tested:

**Boundary check.** Single-modality ceilings (§4.5.3.2) — the same BLE evidence with no camera at all gives `0.35*0.82 + 0.30*0.00 + 0.15*1.0 + 0.10*0.00 + 0.10*1.0 = 0.5370`, the `medium_confidence` band. The same camera evidence with no BLE gives `0.35*0.00 + 0.30*0.91 + 0.15*1.0 + 0.10*0.00 + 0.10*1.0 = 0.5230`, also medium. Neither reaches 0.80, and neither can exceed 0.60, which is the intended property.

**Penalty check.** Add a single non-adjacent camera conflict: `0.9010 - 0.15 = 0.7510`, still `medium_confidence`. Repeat the conflict within ten minutes: `0.9010 - 0.30 = 0.6010`, which is **also still medium**. Worth stating plainly because the intuition runs the other way: a strong agreement score can absorb a repeated conflict penalty and stay in the medium band.

That is the case the precedence rule in §4.5.2 exists for. In the repeated-conflict row the band says "medium" while `decision_status` says "the sensors contradict each other repeatedly". A consumer that maps band → badge and ignores `decision_status` shows an amber "Medium" marker on an asset the system actively believes may be mis-located.

The conflict is not hidden by the band, either: `decision_status` is set to `sensor_disagreement` regardless of the numeric score (§4.5.2), the explanation names both readings, and the alert fires.

### 4.6 Asset Repository

- Store static asset metadata and dynamic state separately.
- Maintain movement history and evidence links.
- Support manual override with reason and expiry.
- Track lifecycle status: active, retired, lost.

#### 4.6.1 Location state and operational status are different things

The system tracks two independent facts per asset, and **one must never be inferred from the other**:

| Field | Question it answers | Who writes it |
|---|---|---|
| `location state` (zone, x/y, confidence, freshness) | *Where was it last seen?* | The fusion engine, from sensor evidence only. |
| `operational_status` (available, in_use, cleaning, maintenance, missing, out_of_service) | *Can it be used right now?* | A person or a workflow system. **Never the sensor pipeline.** |

**Hard rule: `operational_status` is never derived from location.** A pump tracked perfectly in Ward 4A may be in use at a bedside, in the wash bay, or out of service for a failed battery. Conversely an asset with `available` status may be in an unmonitored store room, with no location evidence at all. PAR counts, redistribution recommendations and transfer suggestions are all functions of `operational_status`; if the sensors were allowed to set it, a stale or wrong location would silently become a wrong inventory number.

Design requirements that follow from the rule:

- `operational_status` is written **only** through `POST /api/v1/assets/{asset_id}/operational-status`, by an authenticated user or an external workflow adapter (CMMS, nurse-call, cleaning system). This holds on insert as well as on update: an asset is registered as `status_unknown` and confirmed separately. An import path cannot produce an `available` row, so there is no such thing as an availability value in the database that nobody is accountable for.
- Every status change is recorded in `asset_status_history` with actor, timestamp and reason, and mirrored to `audit_logs`.
- Each status change carries a `status_source` (`user` or `workflow_adapter`) and a `stale_after` policy. If no confirming update arrives within that window, the status becomes `status_unknown` rather than silently persisting as `available`. An asset with `status_unknown` is **excluded from usable counts** and from transfer recommendations, because "we do not know" is not the same as "available".
- **Expiry is an attributed change, not an exception.** The scheduler that enforces `stale_after` writes the degraded status as the named workflow adapter `status-expiry-sweep` with reason "confirmation window elapsed", and records it in `asset_status_history` in the same transaction. Expiry withdraws evidence; it does not observe the asset, so it must not borrow a sensor's identity or bypass provenance. `bulk_import` is not a valid source at all: the provenance trigger in [[05_BACKEND_SCHEMA]] §9.2 rejects it on insert as well as on update, so an import registers assets as `status_unknown` and never marks one available. The sweep SQL and its reasoning are in [[05_BACKEND_SCHEMA]] §9.3.
- The UI must never imply that a high-confidence location means the asset is available. An asset detail always shows location **and** status as two separate labelled fields, with the status source visible when it is not user-entered.
- Sensor events may *prompt* a status question ("P-042 has not been seen leaving Ward 4A in 40 minutes, is it still in use?") but the resulting status question goes to a human or a workflow system; it is not an automated status change.

### 4.7 Inventory and Workflow Engine

- Calculate usable count by asset type and zone, counting only assets whose `operational_status` is a usable value (`available`, plus `in_use` where local policy permits).
- Assets in `status_unknown`, `cleaning`, `maintenance`, `out_of_service` or `missing` are never counted as usable, and never proposed as transferable.
- Compare counts against PAR thresholds.
- Generate alert records with severity, deduplication key and recommended action.
- Compute neutral imbalance score:

```text
imbalance = (current_usable - par_level) / max(par_level, 1)
```

- Suggest redistribution source zones with surplus, proximity and asset availability.
- Every suggested transfer requires human confirmation before it becomes an action. The system may recommend; it may not move equipment on its own.

### 4.8 Predictive Shortage Engine

#### 4.8.1 Demand forecast

```text
forecast_demand = base_demand + admission_factor + procedure_factor + historical_peak_factor
```

#### 4.8.2 Shortage risk indicator (canonical)

```text
shortage_risk_indicator = clamp(
  (forecast_demand - projected_usable_inventory) / max(forecast_demand, 1),
  0, 1
)
```

Where `projected_usable_inventory` is the count of assets expected to be *available* at the start of the window: usable now, minus assets due for cleaning or maintenance in that window, minus committed outbound transfers, plus confirmed inbound transfers.

**This is a normalised shortfall ratio, not a probability of shortage.** A value of 0.31 means "demand exceeds projected supply by 31% of demand". It does not mean "a 31% chance of a shortage". It is renamed `shortage_risk_indicator` in code and UI (never `risk_score` presented as a percentage-of-likelihood) until a deployment has enough labelled history to calibrate it.

Canonical bands:

| Indicator | Severity | UI |
|---|---|---|
| 0.00–0.24 | `low` | Green |
| 0.25–0.49 | `moderate` | Amber |
| 0.50–0.74 | `high` | Orange |
| 0.75–1.00 | `critical` | Red |

#### 4.8.3 Worked example

Ward 4A, next 24 hours: `forecast_demand = 13` infusion pumps, `projected_usable_inventory = 9` (2 further pumps are due for cleaning or maintenance inside the window).

```text
shortage_risk_indicator = (13 - 9) / max(13, 1)
                         = 4 / 13
                         = 0.3077   ->  31%
```

`0.3077` falls in the `moderate` band (0.25–0.49). The user-facing statement is:

> Ward 4A has a projected supply shortfall of 31% against expected demand over the next 24 hours (moderate shortage-risk indicator). Expected demand is 13 pumps, projected usable supply is 9, and 2 pumps are due for cleaning or maintenance inside the window.

The shortfall is 4 pumps. The explanation must state the pump count as the primary figure and the indicator as secondary, because the indicator is the less actionable of the two.

Requirements:

- Run on seeded demand events.
- Output risk indicator, forecast window, explanation and contributing factors.
- Avoid black-box claims in MVP.

### 4.9 Sensor Health — liveness is a separate signal from detection

`last_seen_at` on a camera or gateway means "last time this device produced an event **about an asset**". That is not the same as "this device is alive", and using one column for both questions is the defect this section fixes.

A healthy camera in a quiet corridor has detected nothing for an hour. Under a liveness rule read off `last_seen_at`, it is indistinguishable from a camera whose cable is unplugged — and the only available response to either is to raise something. Raising it for the first device invents an incident; suppressing it for the second hides a real one.

So a **heartbeat** is a distinct signal with its own endpoint, its own column and its own threshold:

| Signal | Endpoint | Column | Question it answers |
|---|---|---|---|
| Detection | `POST /api/v1/events/camera`, `POST /api/v1/events/ble` | `last_seen_at` | When did this device last observe an asset? |
| Liveness | `POST /api/v1/sensors/{sensor_id}/heartbeat` | `last_heartbeat_at` | Is this device powered, connected and processing? |

Requirements:

- A heartbeat carries `sensor_id`, `timestamp` and optionally a device-reported `health` payload. It carries **no asset identifier and no zone**, because it says nothing about any asset.
- **A heartbeat is not an event.** It is not stored in `camera_events` or `ble_events`, is not fused, produces no `location_estimates` row and cannot change any `asset_current_state`. Its only writes are to `last_heartbeat_at` and the derived sensor `status`.
- A sensor is `degraded` when `now() - last_heartbeat_at > heartbeat_timeout` and `offline` when it exceeds `2 * heartbeat_timeout`. `heartbeat_timeout` is per-device configuration; MVP defaults are 300s for gateways and 900s for cameras, the asymmetry being deliberate because a camera legitimately sees less often than a gateway.
- **`status` is derived from the heartbeat, never from `last_seen_at`.** A camera that has detected nothing this week and heartbeated 30 seconds ago is `active`. This is stated as a rule because it is the part that gets implemented wrongly.
- The two signals are reported independently and both states are legitimate: `active` with no detections in 24h is "working, nothing to report"; `offline` with a detection 5 minutes ago is "was working until 5 minutes ago".
- Neither signal produces an asset movement or a missing state. `sensor_offline` alerts describe the **device and its last heartbeat**; they never name an asset or imply one is unaccounted for. §4.5.1 and ST-7 apply unchanged to both signals.
- Heartbeats obey the same auth, timestamp validation and replay-window rules as events, so a replaying sensor cannot keep a dead device looking alive.

The honest limitation: a heartbeat proves the device is running its software, not that its lens is unobstructed or its clock is right. A camera that has been physically covered still heartbeats. This is why the Admin screen labels the column **device liveness** and never "detection health".

### 4.10 Dashboard Frontend

- Use role-aware navigation: Nurse Map, Supervisor Inventory, Biomedical Maintenance, Admin Data Health.
- Show confidence and freshness visibly.
- Provide search, filters and details panel.
- Use neutral wording such as “surplus”, “deficit”, “imbalance” and “recommended transfer”; avoid “hoarding” in user-facing labels.

### 4.11 Integrations

- Webhook adapter for Slack/Teams-style messages.
- CMMS adapter endpoint for work order creation payloads.
- OpenAPI 3.1 specification generated from backend routes.
- Mock integration log when credentials are unavailable.

## 5. API Requirements

### 5.1 Core Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | /api/v1/events/camera | Ingest one processed camera detection. |
| POST | /api/v1/events/ble | Ingest one BLE telemetry batch (one tag, all gateways that heard it). |
| POST | /api/v1/sensors/{sensor_id}/heartbeat | Report that a device is alive. **Not an event**; carries no asset ID and cannot change asset state (§4.9). |
| GET | /api/v1/sensors | Device list with **separate** `last_heartbeat_at` and `last_seen_at`, plus the derived `status`. Never a single ambiguous "last seen" field. |
| GET | /api/v1/assets | Search/filter assets. |
| GET | /api/v1/assets/{asset_id} | Retrieve asset metadata, current location state and operational status. |
| POST | /api/v1/assets/{asset_id}/operational-status | Set operational status from a user or workflow adapter. The **only** write path for operational status. |
| GET | /api/v1/assets/{asset_id}/history | Retrieve event-backed location history. |
| GET | /api/v1/assets/{asset_id}/status-history | Retrieve who set the operational status, when, and why. |
| GET | /api/v1/floors/{floor_id} | Retrieve floor zones and map geometry. |
| GET | /api/v1/inventory/status | Ward/type PAR status. |
| GET | /api/v1/alerts | Alert list and statuses. |
| POST | /api/v1/alerts/{alert_id}/actions | Accept/dismiss/complete alert action. |
| POST | /api/v1/simulators/run | Start demo playback job. |
| GET | /api/v1/health | Service health. |

### 5.2 Camera Event Payload

One event = one positive observation of one asset by one camera.

```json
{
  "event_id": "cam_evt_0001",
  "timestamp": "2026-09-05T08:30:00Z",
  "camera_id": "CAM_DOOR_4A_01",
  "zone_id": "WARD_4A",
  "direction": "enter",
  "asset_identifier": "P-042",
  "asset_type": "infusion_pump",
  "bbox": {"x": 0.42, "y": 0.31, "w": 0.12, "h": 0.18},
  "model": {"name": "simulated-yolo", "confidence": 0.91},
  "display_state": {"battery_pct": 78, "alarm_active": false}
}
```

Field notes:

- `camera_id` must be registered. An unknown camera is quarantined, not auto-created.
- `zone_id` is the zone the camera observes, resolved from the camera record rather than trusted from the client.
- `direction` is `enter`, `exit` or `seen`. Only `enter` / `exit` from a camera whose `view_type` is `doorway` anchor a zone transition; `seen` confirms presence only.
- `model.confidence` is the **detector's** confidence in its own detection. It is not the fusion confidence.
- `bbox` is normalised to the frame (0.0–1.0), retained as metadata for review.
- There is deliberately **no** `from_zone` / `to_zone` pair. The transition is derived server-side from the asset's last fused zone and the camera's `direction_map`. A client that wants to assert a transition must be a registered camera whose mapping agrees; a client-supplied transition would let any caller rewrite history.
- There is deliberately **no** field for "asset not seen". Absence is not reportable as an event, per §4.5.1.

### 5.3 BLE Event Payload

One event = one tag, heard by one or more gateways, at one moment.

```json
{
  "event_id": "ble_evt_0001",
  "timestamp": "2026-09-05T08:30:01Z",
  "tag_id": "TAG-P-042",
  "readings": [
    {"gateway_id": "GW_4A_1", "rssi": -58},
    {"gateway_id": "GW_4A_2", "rssi": -64},
    {"gateway_id": "GW_COR_1", "rssi": -77}
  ],
  "battery_mv": 2940
}
```

Field notes:

- **The payload is a batch of readings, not a single reading.** WCL needs several gateways to produce a centroid; a single-gateway payload produces no position at all. A gateway pushing its own reading posts one event per tag with a single-entry `readings` array, and several such events fuse on the server. That is the permitted single-reading case.
  - **Single-gateway payloads are accepted and stored, and they produce no position.** This is the canonical rule and it supersedes the v1.0 wording in this section, which said a single reading "yields a `low_confidence` estimate". A single reading does not yield an estimate of any confidence; it yields no estimate, because WCL with one gateway has one weight and therefore a centroid that is simply that gateway's own coordinates. Accepting the reading is required, because a real deployment where each gateway pushes its own per-tag readings produces single-entry batches continuously, and rejecting them would break that deployment and throw away real evidence. What is forbidden is a position.
  - **The single reading is retained as evidence and used for two things only:** it updates the gateway's `last_seen_at` detection-health timestamp (§4.9), and it contributes to the per-tag `readings` accumulation that produces the next multi-gateway batch. It must not write `location_estimates`, must not write `asset_current_state`, and must not produce a `fusion_decisions` row.
  - **Position requires a `ble_event` with at least 2 distinct `gateway_id` entries.** Two gateways give the minimum honest centroid, which is a coarse zone-level estimate; three or more is the working target. A fusion decision over one gateway is impossible because the formula's `ble_quality` term is defined as zero below two gateways (§4.5.3.1), so the gate is enforced by the formula rather than by a separate code path.
  - **Storage is not rejection.** `validation_status` for a single-gateway event is `valid`, with `readings_count = 1` recorded, so it is auditable and so a replay does not treat it as malformed. Rejection is reserved for genuinely malformed input (§6).
- **`readings` may be empty.** An empty array is accepted and recorded as "tag heard by no configured gateway", which lowers BLE weight to zero and never fabricates a position.
- The server computes `estimated_x`, `estimated_y`, `signal_quality` and `zone`. Clients **must not** submit them. A client-supplied coordinate would move the trust boundary out of the fusion engine, which is the component we are actually claiming to have built. If a hardware vendor has computed its own estimate, it belongs in a separate `vendor_estimate` field that is stored as evidence and never used as the fused position.
- `phase` and `aoa` are optional per-reading additions, accepted only if the named gateway's `capabilities` list includes them; otherwise stored as `null` rather than silently dropped.
- `battery_mv` drives tag-health alerts. It is tag telemetry, not asset status.

### 5.4 Heartbeat Payload

```json
{
  "sensor_id": "CAM_DOOR_4A_01",
  "sensor_kind": "camera",
  "timestamp": "2026-09-05T08:30:00Z",
  "health": {"firmware": "2.4.1", "queue_depth": 0}
}
```

- `sensor_id` must be registered; an unknown sensor is rejected, exactly as an unknown camera is quarantined.
- There is deliberately **no `asset_identifier`, no `zone_id` and no `bbox`**. A heartbeat cannot reference an asset, which is what makes it structurally incapable of producing asset state.
- It is not idempotent by `event_id`, because it carries none. Replay protection comes from the timestamp window: a heartbeat older than the replay window is rejected the same way a late event is.
- Accepted response is `202 Accepted` with `{"status": "active", "last_heartbeat_at": ...}`.

## 6. Data Quality and Validation Rules

| Rule | Handling |
|---|---|
| Event timestamp too far in future | Reject with validation error. |
| Event older than replay window | Accept as historical if simulator mode enabled; otherwise warn. |
| Unknown asset identifier | Store unresolved event and create admin review item. |
| Duplicate event_id | Return previous normalized event ID without reprocessing. |
| BLE event with 1 distinct gateway | **Accept and store.** No position, no `location_estimates` row, no state change. Retained as evidence and for gateway detection health. |
| BLE event with 0 distinct gateways | Accept and store as "tag heard by no configured gateway". BLE weight zero. No position, no state change. |
| BLE event with 2+ distinct gateways | Accept; produce a zone-level position estimate. Two gateways is the minimum; three or more is the target. |
| Camera confidence below threshold | Store evidence but do not dominate fusion. |
| Non-adjacent sensor conflict | Mark disagreement. |
| Heartbeat for an unregistered sensor | Reject, same as an event from an unknown device. |
| Heartbeat timestamp outside the replay window | Reject. A heartbeat carries no `event_id`, so the timestamp is the only replay guard. |
| Heartbeat containing an asset identifier or zone | Accept the heartbeat, ignore the asset fields, and **create no asset state from them**. A heartbeat may not reference an asset (§4.9). Rejecting the whole payload is the wrong response: the device is misconfigured, and throwing away a working liveness signal because of an extra field means a genuinely dead device then goes unreported too. |
| Heartbeat with no asset reference, well-formed | Accept with `202`. Updates `last_heartbeat_at` and the derived `status`. Creates no event row, no estimate, no asset state change. |

The heartbeat validation exists because the two failure modes are asymmetric. A lost heartbeat costs us a liveness reading that recovers on the next beat; a heartbeat that quietly carried an asset would be a much worse defect, since it would let a device assert something about an asset without producing an auditable event.

## 7. Security and Privacy Requirements

### 7.1 Patient and video privacy

- No raw video frame storage in the central backend for MVP.
- No patient identifiers, patient wristbands or face recognition in any payload.
- Encrypt secrets through environment variables or secret manager in future deployment.
- Use HTTPS in deployed environments.

### 7.2 Staff trust requirements

Asset movement patterns are operationally sensitive. Even with no video and no patient identifiers, a system that records who moved which asset where, and when, can be turned into staff monitoring. That risk is real and it is a design constraint, not an afterthought.

| # | Requirement | Rationale |
|---|---|---|
| ST-1 | **Report at unit and zone level only.** Inventory, imbalance and shortage reports aggregate to zone, ward or facility. | Unit-level findings are needed to run a supply operation. Individual-level findings are not. |
| ST-2 | **No individual attribution in any output.** No per-person movement log, no per-person dwell time, no per-person alert, no leaderboard, no export column that identifies who moved an asset. `asset_location_history` records `asset_id`, not an actor. | The moment a movement record carries a person id, the dataset becomes a monitoring tool regardless of intent. |
| ST-3 | **Location and availability are separate fields** (§4.6.1), and availability requires human or workflow confirmation. | Removes the system's ability to infer that an asset's absence means a person is not doing their job. |
| ST-4 | **Retention limits, stated concretely.** Raw event payloads: 30 days, then aggregate only. Location history at asset granularity (`asset_location_history`): 90 days; after that retain only daily zone-level presence counts. `fusion_decisions` and `fusion_evidence`: 13 months, then delete, so that a year-over-year comparison is possible without keeping per-movement detail indefinitely. Audit logs: 24 months. No raw video at any point. The authoritative restatement of this table is §11 of [[05_BACKEND_SCHEMA]]; the two must not diverge. | Generic "time-limited depending on policy" is not a retention rule. The periods are written here so they can be implemented and audited. |
| ST-5 | **No punitive use.** Imbalance and dwell-time outputs are explicitly labelled for operational balancing and must not be used for individual performance evaluation. This is stated in the UI and in the onboarding text for the Supervisor role. | A neutral label does not stay neutral if the number can be used against a person. |
| ST-6 | **Human confirmation before action.** No redistribution, no work order and no status change is executed automatically by the system. Recommendations require an explicit accept from an authorised user, recorded in `audit_logs`. | Keeps a possibly wrong inference from becoming a real-world consequence for a person or a ward. |
| ST-7 | **Visible coverage gaps.** The system reports what it cannot see (offline gateways, cameras with no recent events, assets with no evidence for N hours) rather than presenting a partial picture as complete. | An honest gap report is the antidote to an inference that "nothing was detected, so nothing happened". |
| ST-8 | **Advisory framing in all copy.** Imbalance alerts use surplus / deficit / recommended transfer. "Hoarding" is a claim about a person's intent and must not appear in user-facing labels, alert titles, exports or API responses. | See [[RESEARCH PAPERS]] §11 sources on how surveillance framing suppresses clinical cooperation. |

### 7.3 Roles and audit

- Role permissions:
  - Nurse: asset search and map view.
  - Supervisor: inventory, alerts and redistribution actions.
  - Biomedical: maintenance filters and work orders.
  - Admin: configuration, simulators, sensor health and audit logs.
- Audit manual overrides, operational-status changes, alert actions and configuration changes.
- A user acting on their own unit's data is not an approval. Redistribution actions affecting another unit require a supervisor role.

## 8. Performance Targets

| Function | Target |
|---|---|
| Ingest single event | p95 under 300 ms locally. |
| Process BLE batch | Under 1 second for 100 readings. |
| Fusion state update | Under 2 seconds after event acceptance. |
| Search assets | Under 1 second for 10,000 seeded assets. |
| Dashboard refresh | 1–5 second polling or WebSocket push. |
| Forecast recompute | Under 10 seconds for prototype seeded data. |

## 9. Testing Requirements

- Unit tests for WCL, RSSI distance approximation, confidence formula and fusion decision table.
- Unit tests for the §4.5.3 and §4.8.3 worked examples, so the documented arithmetic cannot silently drift from the code.
- API contract tests for valid and invalid payloads, including: unknown camera, unknown gateway, empty `readings`, single-entry `readings`, and a client that submits `estimated_x` / `signal_quality` (must be rejected or stored as vendor evidence, never used as the fused position).
- **Single-gateway BLE test, asserting all four behaviours at once.** A `readings` array with one `gateway_id` must: (1) return `202 Accepted`, not `4xx`; (2) persist a `ble_events` row with `validation_status = 'valid'` and a `ble_readings` child row; (3) create **no** `location_estimates` row and **no** `asset_current_state` change; and (4) update the gateway's detection health. A test that only checks for absence of a crash passes a broken implementation. The negative assertion is `(3)`.
- Negative tests proving camera absence is never treated as evidence of transit.
- Tests proving `operational_status` cannot be written by the ingestion path, and that a `status_unknown` asset is excluded from usable counts and transfer suggestions. One of these must attempt the write directly against the database with `source = 'bulk_import'` and assert the trigger rejects it, because the API-level test would pass even if the trigger were missing.
- **Heartbeat isolation test, asserting four things at once.** A well-formed heartbeat must: (1) return `202`; (2) advance `last_heartbeat_at` while leaving `last_seen_at` untouched; (3) create **no** row in `camera_events`, `ble_events`, `location_estimates` or `asset_current_state`; and (4) leave `status` at `active` once the new heartbeat is within `heartbeat_timeout_s`.
- **Liveness-versus-detection test.** Stop posting detections from a camera but keep its heartbeats current for longer than `heartbeat_timeout_s`. Assert the camera is still `active` and no alert was raised. This is the test that fails if someone reverts `status` to being derived from `last_seen_at`.
- **Offline test.** Stop both signals and advance past `2 * heartbeat_timeout_s`. Assert `offline`, a `sensor_offline` alert naming the device and its last heartbeat time, and that no asset anywhere was marked missing or non-compliant.
- Heartbeat validation tests: unregistered `sensor_id` rejected, timestamp outside the replay window rejected, and a payload containing `asset_identifier` accepted with `202` while creating no asset state of any kind.
- Integration tests where simulators post events and asset state changes.
- Scenario tests for camera-only, BLE-only, agreement, disagreement and stale evidence.
- UI smoke tests for search, map highlight, alert list and inventory status.
- Seeded validation report showing expected vs actual outcomes.

### 9.1 How to word validation output

The test suite runs against **seeded scenarios on one machine**. That is a legitimate result and it is not the same thing as hospital accuracy. Every result string produced by the validation harness must carry the qualifier, in this exact form:

```text
Software validation on seeded scenarios, not measured hospital performance.
n = <scenario count>, seed = <seed>, date = <run date>
```

Prohibited result phrasings, and why:

| Do not write | Write instead |
|---|---|
| "Conflict detection caught every injected anomaly" (as a past result, with no log) | "Acceptance target: all injected conflicts are flagged with a reason. Status: measured, n = X, see `validation_report.json`." |
| "Confidence scoring behaved exactly as designed" | "Confidence score moved in the expected direction across the seeded agreement/conflict/stale scenarios. This verifies the formula, not calibration." |
| "Shortage forecasting produced early warnings" | "The forecast engine produced a risk indicator on N seeded demand surges. Indicator is uncalibrated; it is not a probability." |
| "X% accuracy" | "X% of seeded scenarios resolved to the seeded zone. Seeded zones are inputs to the simulation, not observations of a hospital." |
| "Under Y minutes search time saved" | "Simulated search-time delta against a declared synthetic baseline. Not a measurement of nurse productivity." |

The rule: if a number did not come out of a test run whose log is in the repository, it is a target or a scenario estimate and must be labelled as one.

## 10. Deployment Requirements

- Local developer mode: frontend, API and database run with one command.
- Demo mode: seed database and start simulators with deterministic scenario selection.
- Production-ready path: containerized services, Postgres persistence, authentication, logging and environment-based configuration.

## 11. Observability Requirements

- `/health` endpoint with API, DB and worker status.
- Structured logs with correlation IDs and event IDs.
- Sensor health metrics: last **heartbeat** per device (the liveness signal), last **detection** per device (the coverage signal), event rate, unresolved ID count, disagreement count. These are reported as two separate metrics because they answer different questions; a single "last seen" gauge collapses them and makes a busy device look healthy and an idle one look broken.
- Alert delivery status and retry count.

## 12. Acceptance Criteria

The TRD is satisfied when all MVP services run locally, ingestion endpoints follow documented schemas, fusion state is reproducible from stored evidence, dashboard state matches backend state, alerts are generated from real inventory logic, and tests validate the key happy-path and conflict scenarios.

Additional criteria added in v1.1:

- The confidence bands in §4.5.3 and the shortage indicator bands in §4.8.2 are the only thresholds in the codebase, and no other document contradicts them.
- `operational_status` has exactly one write path (§4.6.1), is never set from sensor evidence, and every change is attributable to an actor and a reason.
- A missing camera detection provably cannot change an asset's location, status or alert state (§4.5.1).
- Retention periods in §7.2 ST-4 are implemented as scheduled jobs, not only written in this document.
- No UI surface renders a confidence value as a percentage-of-likelihood, and no user-facing string contains "hoarding".
- Every validation number emitted by the harness carries the qualifier in §9.1.

Additional criteria added in v1.2:

- Every term in the confidence formula is implemented as defined in §4.5.3.1, with no unspecified component left to the implementer. `ble_quality` in particular is computed from its four sub-scores, and is exactly `0` below two distinct gateways.
- Two implementations given the same evidence rows produce the same confidence to two decimal places (§4.5.3.2). Rounding happens per term before the weighted sum.
- A single-modality fusion decision never reaches the `high_confidence` band. A high-band score implies at least two independent sources, and the test suite asserts it.
- A heartbeat creates no event row, no location estimate and no asset state change, and a `sensor_offline` alert names a device and its last heartbeat time without implying anything about an asset.
- `status` for cameras and gateways is derived from `last_heartbeat_at` only. A camera with fresh heartbeats and no detections in 24 hours reports `active`.
- No write of any kind sets `operational_status` with `source = 'bulk_import'`. Verified against the database directly, not only through the API.
- `decision_status = sensor_disagreement` is set only by the conflict path, never derived from the score band, and `confidence_band` is still stored on every conflicting decision (§4.5.2). A test asserts that a decision with `sensor_disagreement` and a comfortable band renders the conflict treatment in the UI rather than the band treatment.
- The 26-table DDL in [[05_BACKEND_SCHEMA]] §9 executes top to bottom on a clean PostgreSQL database. The schema is PostgreSQL-only; there is no SQLite variant.
