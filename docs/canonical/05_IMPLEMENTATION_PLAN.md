# Implementation Plan — FloorTrack AI

**Revision:** 2.0 · **Date:** 2026-10-08 · **MVP: one floor, infusion pumps**

## Phase 0 — foundation

Create backend/frontend/simulators/docs structure, Docker Compose, PostgreSQL migrations, environment example, linting, tests and CI. Exit: clean machine starts services and health checks pass.

## Phase 1 — vertical slice

Implement schema and deterministic seed data; camera, BLE and heartbeat endpoints; identity resolution; WCL; confidence formula; fusion decisions; asset read API; one SVG map. Exit: replayed agreement, conflict, single-gateway and silence scenarios pass automated tests.

## Phase 2 — availability and inventory

Implement operational-status endpoint, provenance trigger, status history, expiry sweep, usable-count queries, PAR alerts and audit actions. Exit: direct database negative tests and atomic-history tests pass.

## Phase 3 — UI and forecasting

Implement map/detail/inventory/forecast/sensor-health screens, transparent shortfall indicator, evidence display and error states. Exit: UI smoke tests verify conflict precedence, separate availability, stale status and offline sensor behavior.

## Phase 4 — validation and submission

Run deterministic replay scenarios, record results with commit IDs, verify OpenAPI against live routes, verify clean PostgreSQL setup, review research citations, regenerate DOCX deliverables, and rehearse the demo. Exit: every claim in submission material is measured, cited, or marked `[T]`.

## Required automated scenarios

- valid and malformed camera/BLE/heartbeat payloads
- duplicate event idempotency
- unknown identifier
- two-gateway agreement
- single-gateway and empty BLE batch
- camera/BLE non-adjacent conflict at both high and low scores
- camera silence with no state mutation
- heartbeat without detection and offline heartbeat timeout
- invalid status provenance, including direct `bulk_import` rejection
- status expiry and usable-count exclusion
- deterministic repeatability
- forecast zero-demand and shortage cases

## Explicit deferrals

Real detector inference, real gateway adapters, AoA/phase ranging, ML models, multi-floor production support, live hospital integrations and clinical validation are deferred until the MVP gates pass.
