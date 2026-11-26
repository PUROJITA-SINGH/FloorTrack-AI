# FloorTrack AI — Canonical Documentation Set

**Status:** Consolidated working set
**Revision:** 2.0
**Date:** 2026-10-08

This folder is the maintained documentation set for FloorTrack AI. The older files in the parent folder are retained as source/archive material and are not implementation authorities.

## Read in this order

1. `01_PRD.md` — product purpose, users, scope and acceptance goals
2. `02_TRD.md` — canonical API behavior, localization, fusion, liveness and forecasting rules
3. `03_DATA_MODEL.md` — PostgreSQL entities, status provenance and constraints
4. `04_UI_UX.md` — screens, labels and user-facing uncertainty rules
5. `05_IMPLEMENTATION_PLAN.md` — executable build order, gates and test evidence
6. `06_RESEARCH_AND_EVIDENCE.md` — verified sources, claim labels and open verification work
7. `07_SUBMISSION_CONTENT.md` — presentation content only; not an engineering specification
8. `08_GLOSSARY_AND_OPEN_GAPS.md` — terminology, unresolved decisions and known limitations

## Authority order

`02_TRD.md` is authoritative for API and behavior. `03_DATA_MODEL.md` is authoritative for database storage and constraints. `01_PRD.md` defines product intent. `04_UI_UX.md` defines user-facing presentation. `05_IMPLEMENTATION_PLAN.md` defines delivery order. Research and submission documents cannot override these contracts.

## Current product definition

FloorTrack AI is a deterministic, confidence-aware hospital asset intelligence prototype. It uses simulated camera and BLE events, real ingestion APIs, Weighted Centroid Localization, explainable rule-based fusion, inventory/PAR logic and a transparent shortage indicator. The MVP supports **one floor and infusion pumps only**. It produces **zone-level estimates**, not room-level or centimetre-level clinical positioning.

## Evidence status

No prototype performance result is currently accepted unless it appears in a dated test-results record linked to a commit. Literature/vendor figures are not project measurements. Targets are marked `[T]` and must not be spoken as achieved results.

## Deliberate non-goals

No live hospital integration, raw video storage, clinical decision-making, automatic redistribution, staff surveillance, room-level accuracy claim, or inferred missing-asset state from sensor silence.
