# Product Requirements Document — FloorTrack AI

**Revision:** 2.0 · **Date:** 2026-10-08 · **Status:** Canonical product scope

## 1. Product

FloorTrack AI helps hospital staff find infusion pumps, understand usable inventory, and identify potential shortages. The prototype accepts simulated camera and BLE events through production-style APIs. Its software decision-making is real; physical sensors are not included.

## 2. Users

- **Floor nurse:** searches for a pump and sees its latest zone, freshness, confidence band and operational status.
- **Unit supervisor:** reviews usable counts, PAR deficits, surplus and recommended transfers.
- **Biomedical engineer:** finds assets requiring maintenance and reviews location evidence.
- **Operations/admin:** reviews facility-level inventory and forecast inputs without individual staff tracking.

## 3. MVP scope

**In scope:** one floor, infusion pumps, seeded zones and gateways, camera/BLE ingestion, identity resolution, WCL zone estimates, deterministic fusion, operational-status workflow, searchable SVG map, PAR counts, transparent shortage indicator, audit history, simulators, PostgreSQL and automated tests.

**Out of scope:** multi-floor/multi-asset production support, real camera inference, real BLE hardware, phase/AoA ranging, ML smoothing/classification, clinical decisions, raw video, live HIS/EHR/CMMS integration, mobile app and room-level accuracy.

## 4. Product rules

1. A location is a zone estimate with confidence band, freshness and evidence; it is never presented as a probability.
2. A single-gateway BLE batch is accepted as evidence but creates no position or state change.
3. Sensor disagreement is explicit and never silently resolved.
4. Sensor silence produces coverage/staleness information only; it cannot create a missing-asset state or move an asset.
5. Heartbeat liveness is independent of asset detections.
6. Location never implies availability. Availability is confirmed through the operational-status endpoint by a named user or workflow adapter.
7. `status_unknown` is excluded from usable inventory counts.
8. Every quantitative project claim is either measured, literature/vendor-derived, or labelled `[T]` target.

## 5. Acceptance goals

- A clean-machine demo runs from documented commands.
- Camera, BLE and heartbeat contracts reject malformed payloads clearly.
- Identical evidence produces deterministic scores.
- Conflict, silence, single-gateway, stale-status and offline-device scenarios have automated tests.
- Every available asset in the demo has a source, actor/adapter, reason and timestamp.
- The dashboard shows zone, confidence band/freshness and availability as separate fields.
- No user-facing text calls a score a probability or a department a hoarder.
