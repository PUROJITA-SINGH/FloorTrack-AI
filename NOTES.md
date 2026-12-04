# FloorTrack AI - Engineering notes and audit snapshot

This file is a navigation aid, not a specification or a claim that every gate is currently verified. For behavior, the canonical authority order is `docs/canonical/02_TRD.md` (TRD), `03_DATA_MODEL.md`, `01_PRD.md`, `04_UI_UX.md`, and `05_IMPLEMENTATION_PLAN.md`.

## Recorded project state

`docs/PROGRESS.md` records Gates A and B and C1-C8 as completed in earlier runs. The latest included proof artifacts are `results/proof_20261204T033319Z_a978c69.json` and `results/proof_20261204T035421Z_3cf727b.json`; both record 8/8 proof scenarios. This only establishes what those files report, not the current state of a developer machine.

The D1 documentation files were reconciled in an archive-only workspace. The supplied artifact did not contain Git metadata, and this handoff could not run the database-backed suite or Docker. See `docs/STATUS_REPORT.md` and the D1 entry in `docs/PROGRESS.md` for exact outcomes. Do not treat the historical test counts in the progress log as a fresh pass.

## Invariant-to-code map

The references below identify implementation and test files. They are not a completed A4/A5 test audit.

| Invariant or behavior | Implementation | Test references in this snapshot |
|---|---|---|
| Camera silence does not change an asset | `backend/app/services/fusion.py`, `backend/app/routers/fusion.py` | `backend/tests/test_validation.py::test_camera_silent_no_state_change`; `simulators/tests/test_scenarios.py` |
| Empty or single-gateway BLE does not create a position | `backend/app/routers/events.py`, `backend/app/services/localization.py` | `backend/tests/test_ingestion.py::test_ble_single_gateway_http_fusion_does_not_change_location_state`; `backend/tests/test_validation.py::test_empty_ble_batch_is_stored_as_evidence_without_location_state` |
| Heartbeat liveness is separate from detection coverage and asset state | `backend/app/routers/sensors.py`, `backend/app/services/liveness.py` | `backend/tests/test_sensor_health.py`; `backend/tests/test_sensor_heartbeats.py`; `backend/tests/test_ingestion.py::test_heartbeat` |
| Availability is written through the operational-status route with provenance and history | `backend/app/routers/assets.py`, `backend/alembic/versions/`, `backend/app/models.py` | `backend/tests/test_assets.py`; `backend/tests/test_provenance.py`; `backend/tests/test_provenance_update_bypass.py`; `backend/tests/test_write_token.py` |
| Expired confirmations become unknown without moving location | `backend/app/services/status_sweep.py`, `backend/app/main.py` | `backend/tests/test_status_sweep.py`; `backend/tests/test_status_sweep_scheduler.py` |
| Confidence uses the TRD terms; a conflict keeps its band | `backend/app/services/confidence.py`, `backend/app/services/fusion.py` | `backend/tests/test_confidence.py`; `backend/tests/test_validation.py::test_camera_ble_conflict_high_score`; `backend/tests/test_validation.py::test_camera_ble_conflict_low_score` |
| Typed OpenAPI responses match handlers | `backend/app/schemas.py`, `backend/app/main.py`, `docs/openapi.json` | `backend/tests/test_openapi.py`; `backend/tests/test_response_contract.py` |
| Frontend polling keeps stale data on refresh failure | `frontend/src/polling.ts`, `frontend/src/pages/MapPage.tsx`, `frontend/src/pages/InventoryPage.tsx` | `frontend/src/refresh.test.tsx` |

An archive-only `pytest --collect-only -q` observed 256 backend test items plus 8 simulator test items (264 total). This is a collection count only, not a pass count, and the missing Git metadata means it has no commit ID. It is not 264 backend-only tests. All test names and counts must be checked against a full current test run before being reported as passing.

## Open audit and reproduction items

- **A4/A5 audit: OPEN.** The work log describes the added negative tests, but the requested test-by-test mapping to file/function and assertion behavior has not been completed. Do not mark the audit complete from this file.
- **Fusion same-asset race regression: OPEN.** The regression test requested for the existing race fix has not been added/verified in this handoff.
- **Inventory page stuck loading: NOT REPRODUCED.** The progress log records load checks on Linux; the original Windows report's cause remains unconfirmed.
- **Sensor Health Offline state:** expected on the clean seed until a heartbeat arrives. Scenario definitions do not send heartbeats. Offline describes device liveness only; it does not mark an asset missing.
- **E1: NOT VERIFIED.** Two clean-copy rehearsals, stopwatch timings, screenshots, and fallback screen recording remain manual work.
- **Docker/Windows in this handoff: NOT VERIFIED.** Historical checks in `docs/PROGRESS.md` are preserved with their dates; they were not repeated here.

## Scope and claims discipline

The canonical PRD/TRD define a software-only prototype with synthetic camera/BLE data and zone-level output; they do not permit room-level/sub-metre accuracy claims or clinical use. The seed/proof record documents one demo floor and infusion pumps as demo data, not hospital observations. Confidence is uncalibrated; forecast returns `calibrated=false`; one shared prototype token is not production authentication. No real hospital data or clinical use is represented. The configured sensors show Offline until heartbeats are supplied. No competitor capability claim is made because no dated competitor search record is present in the supplied artifact.

Never infer availability from location, BLE, camera detections, a simulator, or a bulk import. The seed inserts only `status_unknown`; only the operational-status workflow records a usable status.
