# FloorTrack AI — Documentation Pack

**Project:** FloorTrack AI — Hospital Asset Intelligence & Inventory Management  
**Version:** 1.2  
**Generated:** 2026-09-05  
**Revised:** 2026-10-06  

> Scope principle: **Build the intelligence layer for real. Simulate the physical sensors honestly. Never simulate the software decision-making.**

---

## Pack Contents

Six core specification documents, each available in Markdown and Word DOCX:

| # | Document | Markdown | Word |
|---|---|---|---|
| 1 | Product Requirements Document | [[01_PRD]] | 01_PRD.docx |
| 2 | Technical Requirements Document | [[02_TRD]] | 02_TRD.docx |
| 3 | UI/UX Design Specification | [[03_UI_UX_DESIGN]] | 03_UI_UX_DESIGN.docx |
| 4 | App Flow & Project Flow | [[04_APPFLOW_PROJECTFLOW]] | 04_APPFLOW_PROJECTFLOW.docx |
| 5 | Backend Schema | [[05_BACKEND_SCHEMA]] | 05_BACKEND_SCHEMA.docx |
| 6 | Implementation Plan | [[06_IMPLEMENTATION_PLAN]] | 06_IMPLEMENTATION_PLAN.docx |

Plus one implementation-facing guide:

| Document | Purpose |
|---|---|
| [[Frontend Guide for AI Agents]] | Frontend build contract — components, data contracts and integration rules for coding agents |

---

## Related Documents (in the parent folder)

These sit one level up, in `MINI PROJECT/`, and complete the documentation set:

| Document | Purpose |
|---|---|
| [[FloorTrack_AI_Detailed_Solution (3)]] | Full technical design, research positioning, evidence discipline and validation methodology (§0–§22) |
| [[FloorTrack_AI_Solution_Architecture]] | Condensed architecture reference — pipeline, components, design principles |
| [[FloorTrack_AI_Timeline_Checklist]] | 3-week build plan, day-by-day tasks |
| [[FloorTrack_AI_PreScreening_Content]] | 7-slide submission/pitch content |
| [[FloorTrack_AI_Research_Summary]] | Technical foundations and design rationale |
| [[Documentation]] | Project overview, personal role, software scope, hardware assumptions, architecture, functional requirements |
| [[SOLUTION 1 - IDEA PHASE -1]] | Idea-phase design record — architecture, honest limitations, mitigations, cost comparison, Q&A bank, simulation plan |
| [[RESEARCH PAPERS]] | Annotated analysis of 25 sources (indexed in §1) |
| [[ppt]] | 12-slide pitch deck script |
| [[FloorTrack_AI_Synopsis]] | Synopsis (Word) |

---

## How to Read This Pack

1. **Start with** [[01_PRD]] — what the product is and why.
2. **Then** [[02_TRD]] — how it is built.
3. **Then** [[04_APPFLOW_PROJECTFLOW]] — how data moves through it.
4. **Then** [[05_BACKEND_SCHEMA]] — what is stored.
5. **Then** [[03_UI_UX_DESIGN]] — how staff see it.
6. **Then** [[06_IMPLEMENTATION_PLAN]] — the build order.

For the research grounding and the honesty constraints on unverified claims, read §3.2 of [[FloorTrack_AI_Detailed_Solution (3)]].

---

## Which Document Wins

The pack contains design reasoning, build contracts and a research record, and they are not all equally authoritative. When two of them disagree, this is the order:

1. **[[02_TRD]]** — canonical for endpoint paths (`POST /api/v1/events/camera`, `POST /api/v1/events/ble`, `POST /api/v1/assets/{asset_id}/operational-status`), payload shapes, the confidence formula and its bands, the shortage indicator, retention periods, and the rule that sensor silence produces no state.
2. **[[05_BACKEND_SCHEMA]]** — canonical for storage: the 26-table DDL, the `require_operational_status_provenance` trigger, and the status-expiry sweep in §9.3.
3. **[[01_PRD]], [[03_UI_UX_DESIGN]], [[04_APPFLOW_PROJECTFLOW]], [[06_IMPLEMENTATION_PLAN]]** — must not restate a contract differently from the two above. Where they summarise, they defer.
4. **Narrative and research documents** — [[FloorTrack_AI_Detailed_Solution (3)]], [[FloorTrack_AI_Solution_Architecture]], [[Documentation]], [[SOLUTION 1 - IDEA PHASE -1]], [[FloorTrack_AI_Research_Summary]], [[FloorTrack_AI_PreScreening_Content]], [[ppt]] — explain and justify. They carry figures, estimates and interview material, so a number in one of them is not a specification.

## Scope and Runway

- **Scope boundary:** one floor, one asset type (infusion pumps) for the MVP. Multi-floor and multi-type support is a later tier.
- **T0 — 36-hour demo.** Simulator plus decision software on one machine, zero hardware.
- **T1 — 3-week build.** The [[FloorTrack_AI_Timeline_Checklist]] is the T1 plan, with gate criteria per week.
- **T2 — 4-week pilot-ready build.** The [[06_IMPLEMENTATION_PLAN]] covers T2, including the operational-status workflow, staleness sweep and CMMS integration.
- Anything beyond T2 — real detectors, phase/AoA ranging, ML smoothing, multi-building expansion — is **future scope**, and no document in this set may present it as built or as a measured result.

## Claims Discipline

Every figure in this documentation set is one of three things, and each document says which:

| Tag | Meaning |
|---|---|
| Literature / vendor figure | Attributed to a source, with the conditions it was measured under. Lab results do not transfer to a hospital ward. |
| `[T]` target | A design or business target, not yet measured. |
| Measured in this prototype | Produced by a named test in this repository. |

The following are **not** results of this project and must not be stated as such: a 90% cost reduction, a sub-two-minute search time, room-level or sub-metre accuracy, a 12 cm position error, a fleet-size reduction, a payback period, and any probability attached to the confidence score. The confidence score is an **uncalibrated weighting of evidence**, not a probability, and the shortage indicator is a **normalized shortfall ratio** stored with `calibrated = false`.

Source verification is not complete. Rows marked ⚠ in §1 of [[RESEARCH PAPERS]] have a title, type or pointer that conflicts with their own URL; nothing from those rows should be cited until they are checked. The same applies to any figure in a narrative document that lacks a tag from the table above.

---

## Revision History

Every document in this set is at **v1.2** (2026-10-06). v1.1 was 2026-09-05. The v1.2 pass was a consistency and implementability review, not new scope: it resolved contradictions between documents, replaced undefined terms with definitions, and removed claims that were stated more strongly than the evidence supports. No prototype result changed, because none existed yet.

### What changed in v1.2

| Area | Change | Where |
|---|---|---|
| Single-gateway BLE | Established that one gateway produces a stored reading and **no position at all**, not a low-confidence position. `ble_quality` is defined as 0 below two gateways. | [[02_TRD]] §4.4, §4.5.3.1, §5.3; [[04_APPFLOW_PROJECTFLOW]] §3.2; [[06_IMPLEMENTATION_PLAN]] |
| Confidence formula | Every term defined: five evidence terms with their own sub-scores, both penalties with exact magnitudes, and a stated policy for absent modality evidence. Added single-modality ceilings and a determinism requirement. | [[02_TRD]] §4.5.3.1–§4.5.3.2 |
| Confidence band vs. conflict | Split `confidence_band` from `decision_status` and wrote down the precedence between them. `sensor_disagreement` **overrides** the band on any conflicting decision and is never inferred from the score, so a decision can carry a high band and a conflict status at once. Removed a fifth "Unknown" band that duplicated `stale`. | [[02_TRD]] §4.5.2, §4.5.3; [[05_BACKEND_SCHEMA]] §6.2, §6.4, §12; [[03_UI_UX_DESIGN]] §5, §9; [[04_APPFLOW_PROJECTFLOW]] §5.1; [[06_IMPLEMENTATION_PLAN]] M4; [[FloorTrack_AI_Timeline_Checklist]] Gates 2–3 |
| Sensor health | Split liveness from detection. Added `last_heartbeat_at`, a heartbeat endpoint, and a per-device timeout; `status` is now derived from the heartbeat and never from `last_seen_at`. | [[02_TRD]] §4.9, §5.1, §5.4; [[05_BACKEND_SCHEMA]] §4; [[03_UI_UX_DESIGN]] §4.5; [[04_APPFLOW_PROJECTFLOW]] §3.5 |
| Availability provenance | `bulk_import` removed as a valid status source. Import registers assets as `status_unknown`; every `available` row requires a named user or adapter. | [[02_TRD]] §4.7; [[05_BACKEND_SCHEMA]] §3.5, §6, §7.2, §9.2, §9.3; [[04_APPFLOW_PROJECTFLOW]] §3.3; [[06_IMPLEMENTATION_PLAN]] |
| Database platform | PostgreSQL confirmed as the only target; SQLite ruled out on `jsonb`, `timestamptz` and PL/pgSQL grounds. A clean-database verification procedure was added and has **not** been run. | [[05_BACKEND_SCHEMA]] header, §9.4 |
| Schema integrity | Fixed the 26-table list (it previously omitted `asset_status_history` and numbered `cameras` twice), and fixed the expiry sweep's column name, which did not exist in the schema. | [[05_BACKEND_SCHEMA]] §9.1, §9.3 |
| Shortage bands | Canonical bands adopted as `0.00–0.24 / 0.25–0.49 / 0.50–0.74 / 0.75–1.00`. Noncanonical cut-points removed. | [[02_TRD]] §4.8.2; [[FloorTrack_AI_Detailed_Solution (3)]] §12.4 |
| Claims | Qualified the "zero new infrastructure" and "nobody solves both" claims, and labelled the wireframe figures illustrative. | [[Documentation]] §1.4; [[FloorTrack_AI_PreScreening_Content]]; [[03_UI_UX_DESIGN]] §7.2 |
| Cross-references | Corrected the confidence-formula pointer in [[FloorTrack_AI_Research_Summary]] (§4.8 → §4.5.3). | [[FloorTrack_AI_Research_Summary]] |

### Open items carried into the next revision

- ⚠ rows in [[RESEARCH PAPERS]] §1 are still unverified. Do not cite them.
- The clean-database verification in [[05_BACKEND_SCHEMA]] §9.4 has never been executed; the DDL is unverified against a live PostgreSQL instance.
- [[Documentation]] contains pre-existing mojibake (mis-encoded `—` and `·` characters) from an earlier conversion. It renders wrong in several places and is unrelated to v1.2's content changes.
- The Word (`.docx`) copies of all six pack documents still reflect v1.1 and must be regenerated from Markdown.
- The band/status columns in [[05_BACKEND_SCHEMA]] §9 are bare `text` with no `check` constraint. The band-versus-conflict precedence rule is enforced by the fusion core only, so a future bulk loader or admin tool that writes `fusion_decisions` directly would need `check` constraints added first. Recorded in [[05_BACKEND_SCHEMA]] §12.