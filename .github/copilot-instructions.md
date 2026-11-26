# FloorTrack AI: standing rules
Software-only MVP: one floor, infusion pumps, simulated sensors. Real fusion, inventory/PAR, status workflow, alerts, dashboard.

Authority order: docs/canonical/02_TRD.md > 03_DATA_MODEL.md > 01_PRD.md > 04_UI_UX.md > 05_IMPLEMENTATION_PLAN.md.

Invariants that must never break:
1. Location and availability are separate. Availability is written ONLY via POST /api/v1/assets/{id}/operational-status with source `user` (actor+reason+timestamp) or `workflow_adapter` (adapter name+reason+timestamp). Sensors, simulator, ble and bulk_import are rejected.
2. Single-gateway or empty BLE batch is stored but creates no position/state change.
3. Camera silence creates no asset state change.
4. sensor_disagreement is set only by the conflict path, coexists with any band, and the UI shows it first.
5. Device status derives only from last_heartbeat_at, never from detections.
6. Confidence is an uncalibrated score shown as band words, never a probability. Forecast stores calibrated=false.
7. Seed inserts only status_unknown; usable assets are confirmed via the real endpoint.
8. Vocabulary: surplus, deficit, imbalance, recommended transfer. Never hoarder/negligent.

Working rules:
- Do only the step I name. No new features, no refactors outside the step.
- Before editing, list the files you will touch and wait if anything is ambiguous.
- Any change that could touch an invariant needs a negative test.
- After editing, run the verification command and paste the real output. If you did not run it, say UNTESTED.
- Never delete or alter the demo database. Tests run only against floortrack_test.