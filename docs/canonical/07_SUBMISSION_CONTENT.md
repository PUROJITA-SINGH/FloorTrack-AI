# Submission Content — FloorTrack AI

**Revision:** 2.0 · **Date:** 2026-10-08

FloorTrack AI is a software-only hospital asset intelligence prototype for one floor and infusion pumps. It accepts simulated camera and BLE evidence through real APIs, produces zone-level confidence-aware locations, surfaces sensor disagreement instead of silently guessing, and keeps availability separate from location.

## Safe claims

- The decision software is implemented and testable; physical sensors are simulated.
- The MVP uses deterministic WCL and rule-based fusion.
- Sensor silence does not produce a missing-asset state.
- Operational status requires a named user or workflow adapter.
- Forecast output is an uncalibrated shortfall indicator, not probability.

## Claims that must be labelled

Search-time savings, cost savings, fleet reduction, utilization improvement, market size, hospital accuracy, room-level precision and shortage warning lead time are literature figures, assumptions or `[T]` targets until a dated test or pilot supports them.

## Current limitations

No live hospital data, no raw-video processing, no clinical decision-making, no room-level accuracy, no production CMMS/HIS integration, no multi-floor commitment and no validated forecast calibration.

## Presentation rule

The deck must state what is simulated, what is implemented, what is measured, and what remains a target. It must not describe future YOLO, XGBoost, AoA, phase ranging or OCR adapters as current capabilities.
