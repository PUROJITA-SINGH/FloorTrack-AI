# Test audit (steps A4 and A5)

**Date:** 2026-12-05. **Code:** commit `7a3679f` plus the tests added in this step.

Method: for each invariant in the brief, find the test that covers it, then **break the code on purpose** (a mutation) and run the relevant tests. A test that still passes after the break does not protect the invariant. 16 breaks were tried (each is one small edit, listed below; the break script was not kept in the repository).

## A4: confidence engine against the TRD

| Invariant | Test (file::name) | Code broken on purpose | Result |
|---|---|---|---|
| TRD weights (0.35 BLE ...) | `test_confidence.py::test_agreeing_camera_and_ble_use_trd_weights` | BLE weight 0.35 changed to 0.30 | caught |
| Identical evidence gives identical score | same test, plus `test_identical_inputs_and_evaluation_time_are_deterministic` | random jitter added to the score | caught |
| Conflict at a high score still gives `sensor_disagreement`, band kept | `test_high_score_non_adjacent_conflict_keeps_high_band` | disagreement only below 0.5; band forced to low | caught (both) |
| Conflict at a low score gives `sensor_disagreement` | `test_low_score_non_adjacent_conflict_still_disagrees` | (covered by the first row's break) | caught |
| Single modality cannot be `high` | `test_single_modality_cannot_receive_high_band` (old), new: `test_perfect_single_modality_evidence_stays_below_the_high_cut_off`, `test_single_modality_cap_holds_even_if_the_score_would_be_high` | cap removed | **old test did not catch it** (see below); new test catches it |
| Score never called a probability | new: `test_confidence_output_never_calls_the_score_a_probability`; UI: `AssetDetailDrawer.test.tsx` ("uncalibrated score") | not mutated | covered |

Finding: with the TRD weights a single modality cannot score above 0.70 (BLE only) or 0.65 (camera only), so the cap in `confidence.py` is never reached and the old test passed whether or not the cap existed. Added a test of the arithmetic bound and a test that forces a "high" band and checks the cap still lowers it.

## A5: invariants and edge cases

| Invariant | Test | Code broken on purpose | Result |
|---|---|---|---|
| Fusion conflict end to end: zone not advanced | `test_fusion.py::test_fusion_conflict_does_not_advance`, `test_ingestion.py::test_conflicting_camera_and_ble_expose_disagreement_reason` | zone updated even on conflict | caught |
| BLE-only decision | `test_fusion.py::test_ble_only_produces_position` | BLE-only position disabled | caught |
| Single gateway gives no position (HTTP) | `test_validation.py::test_single_gateway_no_position`, `test_ingestion.py::test_ble_single_gateway_http_fusion_does_not_change_location_state` | threshold lowered to one gateway | caught |
| Empty BLE batch stores evidence only | `test_validation.py::test_empty_ble_batch_is_stored_as_evidence_without_location_state`, `test_ingestion.py::test_ble_empty_readings_are_stored_without_changing_asset_state` | not mutated | covered by tests, not by a break |
| Never-confirmed asset not usable | `test_validation.py::test_usable_count_exclusion`, `test_status_expiry` | `status_unknown` counted as usable | caught |
| Camera silence mutates nothing | `test_fusion.py::test_run_fusion_returns_no_evidence_without_state_changes`, `test_validation.py::test_camera_silent_no_state_change` | silence reported as a state change | caught |
| Heartbeat mutates nothing | `test_sensor_heartbeats.py::test_camera_heartbeat_updates_status_without_creating_events`, `test_validation.py::test_heartbeat_no_detection` | heartbeat also sets `last_seen_at` | caught |
| Atomic status history | `test_assets.py::test_status_update_rolls_back_when_history_write_fails` | rollback removed | caught |
| Every status write has a history row | `test_assets.py::test_user_status_update_records_history_in_one_transaction` | history insert disabled | caught |
| Idempotent expiry | `test_status_sweep.py`, `test_status_sweep_scheduler.py::test_concurrent_sweeps_record_one_expiry` | first break (drop the "not already unknown" filter) changed nothing, because the sweep also clears the expiry time, so the filter is redundant; stronger break (filter dropped and expiry time kept) | first: not detectable (equivalent change); stronger: caught by 5 tests |
| Forecast with zero demand | `test_forecast.py::test_forecast_indicator_and_band`, `test_validation.py::test_forecast_zero_demand` | zero demand returns 1.0 | caught |
| "Negligent" wording rejected | `test_alert_validation.py::test_prohibited_terms_are_rejected` | "negligent" removed from the term list | caught |
| UPDATE cannot bypass provenance (database) | `test_provenance.py::test_direct_sql_update_rejects_untrusted_status_sources` and the parametrized `test_database_rejects_untrusted_status_sources` | UPDATE trigger narrowed to a different column | caught |
| Ingestion cannot write availability | `test_ingestion.py::test_ingestion_endpoints_reject_availability_writes` | not mutated | covered by test, not by a break |
| Concurrent fusion for one asset (race fixed at gate B) | **new** `test_fusion_concurrency.py` | asset row lock removed | caught, 5 of 5 runs (8 threads: IntegrityError on the second insert) |

## Result

- 14 of 16 breaks were caught at once. One miss was a real gap (single-modality cap), now closed. The other was an equivalent change, now checked with a stronger break.
- Two rows (empty BLE batch, ingestion cannot write availability) have tests but were not broken on purpose; they are marked as such.
- Tests added: 1 fusion race, 5 single-modality (2 bound, 2 cap, 1 two-modality control), 1 no-probability wording. Pytest count: 264 before, **271** after (measured on Linux, PostgreSQL 16).
- Not done: a break for every one of the ~270 tests; this audit covers the invariants named in the plan only.
