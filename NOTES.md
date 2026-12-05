# FloorTrack AI - Engineering notes and audit snapshot

This file is a navigation aid, not a specification or a claim that every gate is currently verified. For behavior, the canonical authority order is `docs/canonical/02_TRD.md` (TRD), `03_DATA_MODEL.md`, `01_PRD.md`, `04_UI_UX.md`, and `05_IMPLEMENTATION_PLAN.md`.

## Recorded project state

The current state, the Definition of Done table and what each check did not cover are in `docs/STATUS_REPORT.md`; dated evidence is in `docs/PROGRESS.md` and `results/`. Records describe the commit they name, not the current state of a developer machine.

## Invariant-to-code map

The references below identify implementation and test files. The test-by-test audit is in `docs/TEST_AUDIT.md`.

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

## Open items and known limits

- **Inventory page stuck loading: NOT REPRODUCED.** The cause of the original Windows report is unconfirmed.
- **Sensor Health Offline state:** expected on the clean seed until a heartbeat arrives. Scenario definitions do not send heartbeats. Offline describes device liveness only; it does not mark an asset missing.
- **E1 and Docker:** each has the limits listed in `docs/STATUS_REPORT.md`.

## Scope and claims discipline

The canonical PRD/TRD define a software-only prototype with synthetic camera/BLE data and zone-level output; they do not permit room-level/sub-metre accuracy claims or clinical use. The seed/proof record documents one demo floor and infusion pumps as demo data, not hospital observations. Confidence is uncalibrated; forecast returns `calibrated=false`; one shared prototype token is not production authentication. No real hospital data or clinical use is represented. The configured sensors show Offline until heartbeats are supplied. Related-work wording, with its search scope and date, is in `docs/STATUS_REPORT.md`.

Never infer availability from location, BLE, camera detections, a simulator, or a bulk import. The seed inserts only `status_unknown`; only the operational-status workflow records a usable status.
