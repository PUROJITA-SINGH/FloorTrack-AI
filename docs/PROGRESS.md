# FloorTrack AI — Execution Progress

Checkpoint commit before audit fixes: `a243626`

## Verification After Handoff

- **A1 re-check:** The resolved decisions are recorded in the TRD and open-gaps document. `.gitignore` has no stray `.envMINI PROJECT/` entry; the `MINI PROJECT/` documentation pack is tracked. `backend/.env` and `backend/data/floortrack.db` are ignored.
- **A2 re-check:** A clean `floortrack_test` schema upgraded to Alembic head (`0002_status_confirmed_at`). Migration DDL defines PostgreSQL UUID, timezone-aware timestamps, JSONB, unique event/idempotency keys and the required confidence/decision CHECK constraints. `camera_events` has no absence/missing column. The provenance function is installed after tables and indexes with separate BEFORE INSERT and BEFORE UPDATE triggers. Direct-SQL negative tests cover INSERT and UPDATE attempts using `bulk_import`, `sensor`, `simulator` and `ble`.
- **A3 (isolated PostgreSQL tests):** `conftest.py` refuses a `floortrack` target with exit code 4 before connecting. The full suite passes against `floortrack_test`: **164 passed**. Three test fixtures now supply `status_confirmed_at` when constructing confirmed statuses, matching the database provenance invariant.
- **A4 re-check:** `confidence.py` implements the TRD weights, BLE sub-score, penalties, clamp and band cut-offs; deterministic, single-modality, adjacent-zone and high-/low-score conflict tests pass in the full suite. Conflict retains the computed band and emits `sensor_disagreement`; no probability terminology is used in the confidence API.
- **A5 (invariants and edge cases):** HTTP tests cover conflict, BLE-only, single-gateway and empty BLE batches, camera silence, heartbeat, status provenance/history, expiry, usable-count exclusion, forecast zero demand, prohibited vocabulary and ingestion/availability separation. Empty BLE batches are accepted and stored as evidence without location state. Heartbeat updates liveness only and preserves detection `last_seen_at`. Status expiry and alert actions persist audit records; expiry remains idempotent and preserves location. Full PostgreSQL suite: **164 passed**.

## Completed Steps

- **Pre-edit Verification**:
  - Verified PostgreSQL connectivity for `floortrack`, `floortrack_test`, and `floortrack_proof` as user `floortrack`.
  - Verified `conftest.py` test database guard refuses non-`floortrack_test` databases (exit code 4).
  - Verified `confidence.py` matches `docs/canonical/02_TRD.md` §3 (`0.35 * ble_quality + 0.30 * camera_confidence + 0.15 * identity_confidence + 0.10 * temporal_alignment + 0.10 * zone_consistency - conflict_penalty - stale_penalty`) with `freshness` included in `confidence_breakdown` metadata as specified in TRD §3 and `docs/THRESHOLDS.md`.
  - Verified OpenAPI parity: 29 unique path strings / 30 `(method, path)` operations match between live FastAPI and `docs/openapi.json`.
- **Gate A1 (Config, `.env`, DB init, repo hygiene)**:
  - Updated `backend/.env` (untracked) to PostgreSQL URLs.
  - Updated `backend/app/config.py` to load `backend/.env` with `override=False`.
  - Fixed `initialize_database()` in `backend/app/database.py` to resolve `backend/alembic.ini` (`parents[1]`) and `script_location`.
  - Updated stale known-gaps wording in `docs/canonical/08_GLOSSARY_AND_OPEN_GAPS.md`.
- **Gate A2 (Migration `0002`, models, seed, reset_demo)**:
  - Added `backend/alembic/versions/0002_status_confirmed_at_and_constraints.py` removing `server_default` from `assets.status_confirmed_at`, clearing `status_confirmed_at` on `status_unknown` rows, and updating `validate_asset_status_provenance()` to permit `status_unknown` rows with `status_confirmed_at IS NULL`.
  - Updated `backend/app/models.py` (`status_confirmed_at` nullable without default, `unique=True` on `Asset.code` and `Tag.tag_value`, removed `sqlite_where`, added `AlertAction` and `ForecastSnapshot`).
  - Updated `backend/scripts/seed.py` (`status_confirmed_at=None`, `status_stale_after=None`) and rewrote `backend/scripts/reset_demo.py` for PostgreSQL with mandatory `--confirm` flag and `floortrack_test` refusal guard.
  - Added `test_unconfirmed_status_unknown_asset_has_null_confirmed_at` in `backend/tests/test_provenance.py`.
- **Gate A6 (Frontend vitest)**:
  - Installed `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `jsdom` as frontend dev dependencies; `package-lock.json` updated.
  - Added `frontend/vitest.config.ts` (jsdom environment, globals, setupFiles) and `frontend/vitest.setup.ts` (`@testing-library/jest-dom/vitest`).
  - Added `frontend/src/components/AssetDetailDrawer.test.tsx`: conflict chip renders before band styling, band shown as word with uncalibrated score, `status_unknown` distinct from `available`.
  - Added `frontend/src/components/FloorMap.test.tsx`: conflict overlay (⚠) renders for `sensor_disagreement`, absent otherwise.
  - Added `frontend/src/pages/ForecastPage.test.tsx`: shows `calibrated=false`, shortfall units, no percentage, band as word.
  - `npm test`: **12 passed**. `npm run lint`: 0 warnings, 0 errors. `npm run build`: success.
- **Gate A7 (Simulator tests)**:
  - `pytest.ini` already includes `simulators/tests` in `testpaths`.
  - `pytest -q`: **164 passed** (backend + simulators).
  - Simulator tests cover BLE, camera, heartbeat simulators and all scenario definitions.
  - `pytest` from current clone covers both backend and simulators.

## Gate B verified on Windows, 2026-11-29
- Gate A exit (fresh clone, 0079a21): pytest 164 passed; npm test 12 passed; lint and build passed; non-test database refused (exit 4).
- B1: db, backend and frontend healthy; health ok; 13 assets; agreement scenario exit 0.
- B2: proof script passed 8/8 twice at b311783; records in results/.
- Open: A4/A5 test-by-test audit; no regression test for the fusion race; GET /api/v1/sensors returns 500 (step C2).

## C1 and C2, 2026-11-29
- C1: the backend lifespan runs `status-expiry-sweep` at startup and then every `STATUS_SWEEP_INTERVAL_SECONDS` (default 60), each run in its own session; a run in progress finishes before shutdown.
- C1 fix: concurrent sweeps wrote duplicate expiry history (24 rows for 13 assets in a live load check on the previous code, 13 after). The sweep now locks the rows it expires, which also stops it overwriting a confirmation made at the same moment.
- C2: `GET /api/v1/sensors` no longer returns 500. It returns `heartbeat_status`, `last_heartbeat_at`, `heartbeat_timeout_s`, `last_detection_at` and `coverage_zone_ids` separately; heartbeat status is computed at read time (offline if never received; degraded from one timeout; offline from two).
- C2 fixes: BLE batches now advance gateway `last_seen_at`; a delayed heartbeat no longer moves `last_heartbeat_at` backwards.
- C2: no 501 routes found in `backend/app`. `/health` and status-history already existed and are now typed. `docs/openapi.json` regenerated.
- Checked on Linux with PostgreSQL 16: pytest 183 passed; proof script 8/8 twice; npm test 12 passed; lint and build passed; live server with a short window and interval expired all 13 assets with no manual call.
- Not verified here: Windows, Docker.
- First Windows run: 182 passed, 1 failed. The delayed-heartbeat test compared timestamp text, which differs when the database time zone is not UTC (Asia/Calcutta); it now compares instants. Rechecked on Linux under UTC and Asia/Kolkata.
- Open: concurrent `GET /api/v1/inventory` requests can return 500 (duplicate PAR deficit alert insert; also reproduced on the previous code); A4/A5 test-by-test audit; no regression test for the fusion race.
- Windows verification of C1 and C2 (d59ebbb): pytest 183 passed; proof script 8/8; npm test 12 passed; record committed in 912214c.

## Inventory alert race and C3, 2026-11-29
- Fixed: concurrent inventory or alert reconciliation requests could return 500 on a duplicate PAR deficit alert insert. The insert now skips a row that another request has just created. The regression test failed with `IntegrityError` before the change.
- C3: the Sensor Health page shows heartbeat status, last heartbeat, timeout, last detection and coverage zones as separate values, with loading, empty, error, out-of-date and outage copy. It refreshes on request only; automatic updates belong to C8.
- No scenario in `simulators/scenarios/definitions.json` sends heartbeats, so devices show offline during scenarios unless heartbeats are posted separately.
- Checked on Linux with PostgreSQL 16: pytest 184 passed (UTC and Asia/Kolkata); npm test 23 passed; lint and build passed; proof script 8/8 twice; live server under concurrent load returned no request errors; page checked in Chromium with a real backend, including a failed refresh.
- Not verified: Windows, Docker.
- Open: A4/A5 test-by-test audit; no regression test for the fusion race.
- Windows verification of the alert fix and C3: pytest 184 passed; npm test 23 passed; lint and build passed; proof script 8/8 at `5d73b85` (record committed in `4657948`). Docker not verified.

## C4, 2026-11-29
- The asset details panel shows status history from the existing status-history endpoint, newest first, with status, time, source, actor or adapter, and reason. No new route. It has loading, empty, error and retry copy, and states that past entries are not the current status.
- The API stores the source name as the adapter name for updates made by a person; the panel does not show that placeholder.
- Removed an `act(...)` warning from the Sensor Health loading test.
- Checked on Linux: npm test 30 passed; lint and build passed; confirm then expiry shown correctly in Chromium with a real backend; pytest 184 passed (UTC and Asia/Kolkata); proof script 8/8 twice.
- Not verified: Windows.
- Windows verification of C4: pytest 184 passed; npm test 30 passed; lint and build passed; proof script 8/8 at `451d68f` (record committed in `aecb2bc`). One `act(...)` warning appeared in a history test. Docker not verified.

## C5, 2026-11-29
- Fixed: recommendations offered at most one unit from each surplus zone to each deficit zone. They now cover the whole surplus without taking a source below PAR, tracked per zone and asset type.
- Inventory rows include `surplus_count`. The page shows usable, in-use, maintenance and status-unknown counts, a surplus, deficit or at-PAR balance, an imbalance total, and the recommended transfer drafts from the API. It replaces a button that composed a transfer sentence without checking for a surplus.
- Fixed: open PAR deficit alerts kept the figures from when they were raised. They now follow the current usable count; acknowledged and dismissed alerts keep theirs. The page loads alerts after the inventory request that updates them.
- Fixed: the empty alert list claimed PAR was met in all zones, which is untrue when alerts are only acknowledged or dismissed.
- Adjusted the history test that raised the `act(...)` warning on Windows; the warning did not reproduce on Linux.
- Checked on Linux: pytest 197 passed (UTC and Asia/Kolkata); npm test 40 passed; lint and build passed; proof script 8/8 twice; `excess_inventory` scenario exit 0; concurrent inventory, reconcile and confirmation requests returned no errors; page checked in Chromium with a real backend.
- Not verified: Windows.
- Open: `POST /api/v1/inventory/redistributions` accepts any existing asset and zones, including a status-unknown asset or the same source and destination. The page does not create drafts.
- Windows verification of C5: pytest 197 passed; npm test 40 passed; lint and build passed; proof script 8/8 at `21805f3` (record committed in `49865d9`). Docker not verified.

## Draft check and C6, 2026-11-30
- Fixed: `POST /api/v1/inventory/redistributions` refuses the same source and destination (422), a blank creator (422), an asset not recorded in the source zone (409), and an asset without a current `available` status (409). Confirmation repeats the zone and status checks, so a draft that no longer holds stays a draft. A draft does not have to match a recommendation or keep the source at PAR.
- C6: every request except `GET`, `HEAD` and `OPTIONS` needs `Authorization: Bearer <FLOORTRACK_API_TOKEN>`. This covers the four TRD write endpoints, the admin sweep and the other 13 write routes, including `/events/ingest-and-fuse`, which would otherwise bypass the camera and BLE check. Missing or wrong token returns 401 before the body is read. With no token configured, all writes are refused.
- Simulators and `confirm_assets.py` read the token from the environment, then `backend/.env`. The proof script and tests use their own. The web page asks for it and keeps it for the browser tab only.
- Prototype-level only: one shared token, no user identity (actor names are self-declared), no roles or expiry, no transport encryption. Reads are open.
- Fixed: simulator and seed demand events used the local date while the forecast counts in UTC, so `shortage_surge` failed between 00:00 and 05:30 IST. Both now use the UTC date.
- Changed: a failed alert action now says that the update failed and keeps the list, instead of reporting a loading error.
- Checked on Linux with PostgreSQL 16: pytest 260 passed (UTC and Asia/Kolkata); npm test 56 passed; lint and build passed; proof script 8/8 twice, including 18 write routes refusing a missing and a wrong token; all 11 scenarios exit 0 against a live backend; page checked in Chromium through the Vite preview proxy.
- Not verified: Windows, Docker (including the nginx proxy).

## C6 Windows check and C7, 2026-12-04
- Windows verification of C6: pytest 260 passed; npm test 56 passed (one `act(...)` warning); lint and build passed; proof script 8/8 at `ad0fbcd` (record committed in `bdc2954`), including 18 write routes refusing a missing and a wrong token. Docker not verified.
- C7: the API document has the title "FloorTrack AI" and version "1.0.0". All 31 operations now declare typed success responses in `backend/app/schemas.py` (before: 5 of 31). The repeated-event reply (200, already received) is documented for the BLE and camera endpoints.
- The models refuse undeclared fields, so a handler that gains a field fails a test instead of the field being silently dropped. Stored JSON evidence (confidence breakdown, calibration, readings, detections) stays free-form.
- Response bodies are unchanged: during the full test run 343 responses were serialized through the new models and compared with the handlers' raw output, with 0 differences. Request bodies, error responses and security entries are unchanged.
- The old test that compared the app's routes with the saved document checked an empty list, so it could never fail. Replaced by tests that compare every method and path the app serves (hidden routes included) with `docs/openapi.json`, require the saved file to equal what the app generates, require every success response to be typed, and call every operation to check its real body against its model (`test_response_contract.py`).
- Each new check was shown to fail for: a route or a method missing from the saved file, a hidden undocumented route, an undeclared field in a handler's reply (including the two handlers that build their own response), and a removed model.
- Fixed: the `act(...)` warning in the fusion token test (the click now runs inside `act`); the warning could not be reproduced on Linux without forcing the timing, so Windows confirmation is pending.
- Checked on Linux: pytest 264 passed (UTC and Asia/Kolkata); npm test 56 passed with no warnings (three runs); lint and build passed; proof script 8/8 twice; a live backend serves 31 operations identical to `docs/openapi.json`.
- Not verified: Windows, Docker.

## C7 Windows check and C8, 2026-12-04
- Windows verification of C7: pytest 264 passed; npm test 56 passed with no warnings; lint and build passed; proof script 8/8 at `a978c69` (record committed in `33680ea`). Docker not verified.
- C8, polling: the map, the inventory table, the recommended transfers and the open alerts refresh every 10 seconds (`frontend/src/polling.ts`, stated in the README under Live Updates and in the TRD). Map and inventory pages show the interval and the time of the last update. Before: the map polled every 10 s, the alert list every 30 s, and the inventory loaded once.
- On the inventory page, alerts are requested again only after each inventory refresh finishes, because reading the inventory updates open PAR alerts. An alert dismissed while a refresh was on its way is not brought back by that refresh.
- Fixed: the map ignored changes to availability. It decided whether anything had changed from the asset's `updated_at` and `last_fusion_at`, which a status confirmation or expiry does not touch, so markers kept the old availability until the pump moved. It now compares everything it shows, except the freshness counter.
- Fixed: a failed refresh no longer replaces the data with an error. The page keeps what it has and says that the latest refresh failed and from when the data is. A page that never loaded shows an error with a Retry button and keeps trying.
- Inventory stuck loading: not reproduced. Checked on Linux with PostgreSQL 16: 50 page loads and 10 page switches in Chromium (dev server with React StrictMode, and the production build) all loaded; 420 mixed concurrent requests (reads, fusion, reconcile, sweep) returned no errors with a slowest time of 2.2 s; an open transaction holding row locks did not delay reads. The only way the page could stay on loading was a request that never answers, because requests had no timeout and the page loaded once. Every request now gives up after 8 seconds. With a request that never answers, Chromium showed the error and Retry at 8.4 to 8.8 s, and Retry then loaded the table. The cause of the earlier stuck state on the Windows machine is not confirmed.
- The floor plan (zones), Sensor Health and Forecast pages are not polled.
- Checked on Linux: npm test 72 passed (3 runs, no warnings); lint and build passed; pytest 264 passed (UTC and Asia/Kolkata); proof script 8/8 twice. Against a live backend in Chromium, a status change appeared on the map after 10.0 s, on the inventory after 9.9 to 10.0 s and a new alert after 9.9 s; with the backend unreachable the table stayed with a failure notice, which cleared after it returned.
- Each new check was shown to fail for: a different interval, no request timeout, a failed refresh dropping the data, stacked requests, a refresh bringing back a dismissed alert, and alerts not tied to the inventory refresh.
- Not verified: Windows, Docker (including the nginx proxy).
## D1 documentation reconciliation (2026-12-04; archive-only handoff)

- Supplied attachment was `floortrack.md`, a flattened Markdown bundle rather than a raw ZIP. It contained two identical 177-section text views (`floortrack-repo-extracted` and `floortrack-zip-extracted`). No `.git`, `.env`, `.venv`, `node_modules`, or raw binary files were supplied.
- `git status --short` and `git log -5 --oneline` from the extracted project both returned `fatal: not a git repository`. The newest proof commit IDs are artifact metadata only, not verified latest commits. The two newest included records are `results/proof_20261204T033319Z_a978c69.json` and `results/proof_20261204T035421Z_3cf727b.json`; both report PASS, 8/8.
- **Count correction:** with the snapshot's `pytest.ini`, `TEST_DATABASE_URL=<floortrack_test URL> .venv/bin/python -m pytest --collect-only -q` reported `264 tests collected in 1.18s`: 256 backend items and 8 simulator items. This is collection only, not a pass count; 264 is not backend-only.
- Full command `TEST_DATABASE_URL=<floortrack_test URL> .venv/bin/python -m pytest -q` exited 1 with `8 passed, 2 warnings, 256 errors in 106.09s`. The backend fixtures could not connect to `127.0.0.1:5432` (`Connection refused`). The URL named only `floortrack_test`; PostgreSQL was not reachable, so no schema reset occurred. Full backend tests are NOT VERIFIED here.
- `npm ci` exited 0 and added 144 packages. Node 20.20.2 produced engine warnings for the locked Vitest 5 packages; the following frontend checks used Node 22.12.0 through `npm exec --yes --package=node@22.12.0 -- ...`.
- `npm exec --yes --package=node@22.12.0 -- npm run test` exited 1: `71 passed, 1 failed` of 72. The failure is `FloorMap.test.tsx`'s conflict-marker text in the flattened bundle; the bundle shows the marker as mojibake. This does not establish the result on the original raw ZIP/Windows checkout. No test was altered, skipped, or weakened.
- `npm exec --yes --package=node@22.12.0 -- npm run lint` exited 0 with one `no-irregular-whitespace` warning on the same flattened marker in `FloorMap.test.tsx:45`.
- `npm exec --yes --package=node@22.12.0 -- npm run build` exited 0 (`tsc -b` and Vite 8.3.4 build succeeded) on the extracted text view.
- `.venv/bin/python -m py_compile run.py` exited 0. A frozen-time recomputation using the P-004 synthetic inputs returned confidence `0.6625`, band `medium`, decision `sensor_disagreement`, conflict penalty `0.1`; this is an illustrative synthetic calculation, not hardware measurement. The included proof record verifies the P-004 medium band, not that exact decimal.
- `pg_isready -h 127.0.0.1 -p 5432` reported no response; `docker --version` reported command not found. The clean-rebuild proof was therefore NOT RUN; no new `results/` record was created. No commit was possible (no Git metadata, and the test gates were not green).
- D1 edits prepared: `README.md`, `docs/DEMO_SCRIPT.md`, `docs/THRESHOLDS.md`, new `docs/STATUS_REPORT.md`, `run.py`, `NOTES.md`, this progress entry, and a historical-baseline clarification in `docs/COMPLETION_PLAN.md`. Changes are prepared in the extracted workspace only and are not applied to the user's Windows checkout.
- Historical C8 entries above report 264 pytest and 72 frontend tests passing, but the exact commit for that particular full run is not recorded. Treat those as historical, not a fresh pass. A4/A5 audit, same-asset fusion race regression test, E1 rehearsals, and investigation of the unreproduced inventory loading report remain open.


### D1 verified on Windows, 2026-12-05
D1 files applied to a8c8776. pytest 264 passed; npm test 72 passed; lint and build clean; run.py starts both servers; proof 8/8. E1, A4/A5 audit and the fusion race regression test remain open.

## A4/A5 audit, D1 follow-up and E1 rehearsal, 2026-12-05
- A4/A5: 16 deliberate code breaks against the invariants in the plan; 14 caught at once. One real gap: the single-modality "never high" cap is unreachable with the TRD weights (maximum 0.70), so the old test passed with or without it. Added 5 tests (bound and cap) and a no-"probability" wording test. One break (dropping the already-unknown filter in the expiry sweep) is an equivalent change; a stronger break was caught by 5 tests. Details in `docs/TEST_AUDIT.md`.
- Fusion race: new `backend/tests/test_fusion_concurrency.py` (8 threads, one asset). Without the asset row lock it fails 5 of 5 runs with a duplicate key error on `asset_current_state`; with it, it passes. Pytest 264 to 271 on Linux (PostgreSQL 16).
- D1 gaps closed: `docs/DEMO_SCRIPT.md` rewritten from a real run (values read from the screen, identical in two runs); `scripts/record_scenario_runs.py` writes one record per simulator scenario into `results/` (11 of 11 PASS on Linux; the Windows record is still to be run and committed); competitor wording with scope and date added to `docs/STATUS_REPORT.md`, which was rewritten (the archive-only caveats from the earlier handoff no longer apply and are replaced by the Windows results above).
- E1: `scripts/e1_rehearsal.py` follows the demo script in headless Chromium, times each step and saves screenshots and a recording. Two runs from fresh clones of `7a3679f` with a reset database both passed with identical values (steps in `results/e1/`). Not a stopwatch run by a person; the human timing, own screenshots and recording remain open, as do Docker after the C gates and a Windows run of the new tests.

### A4/A5, D1 follow-up and E1 rehearsal verified on Windows, 2026-12-05
- Patch applied to `7a3679f` and committed as `86df54f`. pytest 271 passed (the 7 new tests included). `scripts/record_scenario_runs.py`: 11 of 11 scenarios PASS, record `results/scenarios_20261205T054030Z_86df54f.json`. Proof script 8/8 at `86df54f`, record `results/proof_20261205T054100Z_86df54f.json`; both records committed in `a0a1607`.
- Still open: the human E1 runs (stopwatch, own screenshots, fallback recording) and Docker Compose after the C gates.

## Docker Compose check after the C gates, 2026-12-05
- Where: owner's Windows machine, Docker 29.1.3, Compose v2.40.3-desktop.1, repository at `4cb5b84` (the commit of the supplied bundle). Root `.env` created from `.env.example` with a random token (never printed).
- `docker compose up --build -d --wait`: build finished in 29.4 s (base images already cached for the backend); db, backend and frontend all reached Healthy (13.0 s, 12.9 s, 17.8 s as reported by Compose). `docker compose ps`: all three healthy; host ports 5433 (db), 8000 (backend) and 5173 (frontend) as in `.env.example`.
- Checks: page `http://localhost:5173` 200; `/api/v1/health` through the nginx proxy 200; backend `:8000/api/v1/health` 200; `POST /api/v1/fusion/run` through the proxy without a token 401 and with the token 200. The backend log shows both requests arriving from the frontend container.
- Simulators against the containers (token from the environment): `camera_silent` exit 0 and `ble_signal_bleeding` exit 0, each with expected output equal to actual output. Backend log: `POST /events/camera` 201, `POST /events/ble` 201, `POST /fusion/run` 200. The P-004 drawer in the browser showed the Sensor disagreement chip, MEDIUM, score 0.66, Camera Ward A, BLE Ward B (2 gateways), BLE quality 0.65, calibration site-simulated, location Ward A.
- That the browser and the simulators used the containers, not `run.py`: ports 5173 and 8000 were owned by one process, `com.docker.backend`, and the POST lines above are in the container log.
- Versions in the containers: PostgreSQL 18.7, Python 3.14.8; images `postgres:18-alpine` (floating tag, created 6 days earlier), `floortrack-backend` and `floortrack-frontend` built locally. The base images are not pinned by digest.
- DoD row 7 in `docs/STATUS_REPORT.md` changed from NOT VERIFIED to PASS for this one run. Not run against the containers: the other 9 scenarios, the proof script, pytest, `reset_demo.py` (it targets `backend/.env`, not the container database), and a second run after a rebuild.
- Incident: the guard in the first command block did not stop the pasted block, so the root `.env` was rewritten with a new random token. The earlier content of that file is unknown; the stack was started with the new token. The root `.env` is gitignored.
- No code changed. Still open: the human E1 runs (stopwatch, own screenshots, fallback recording).

## E1 demo runs by the owner, 2026-12-05
- Where: owner's Windows machine, clones at `58fd06d`, demo database reset before the runs. Times and observations are as the owner reported them.
- Practice run (clone `FloorTrack-run1`): not timed with a stopwatch (about 3 minutes by the owner's estimate), so it does not count. Screenshots were taken in this run. Steps 1 to 9 showed the expected values.
- Clone `FloorTrack-run2`, two interrupted attempts: (1) the page refused a change at step 5 because the pasted access token was missing or wrong (likely something else on the clipboard; not confirmed); (2) before the restart, the simulator got HTTP 401 because an environment variable left from the Docker check overrode `backend/.env`. Both came from the instructions given for the run, not from a code fault found.
- Timed run A (same clone, after the interruptions): about 3 min by phone stopwatch, seconds not recorded; screen recording 3:04, token not visible. No deviation reported.
- Timed run B (fresh clone `FloorTrack-run3`): `camera_silent` exit 0 before the start; 3:39, from the clock and the screen recording; all steps matched.
- Script wording corrected: step 2 shows a long dash for the empty score; step 8 now quotes the whole "No recommended transfers" sentence.
- Seen and checked in the code, not changed: the drawer's Location history showed "Low confidence" for P-004 while the current band was MEDIUM. Ingesting the camera event starts fusion on its own, which records the move to Ward A with that camera-only decision; a later disagreement records no move. Each history line carries the band of the decision that made the move. (Read from `events.py` and `fusion.py`; not re-run.)
- Not covered: step 10, and screenshots of the two timed runs.

## Tidy-up and screenshots, 2026-12-05
- E1 documents committed as `4d9974a`. On the owner's Windows machine at that commit: pytest 271 passed, vitest 72 passed, lint and build clean, proof script 8/8 (`results/proof_20261205T070928Z_4d9974a.json`).
- `docs/screenshots/` replaced with images from the owner's untimed practice run (`58fd06d`), cropped and combined; no floor map image was supplied. The older images, which predated the C gates, were removed.
- The owner also gave the file name of a screen recording, `Screen Recording 2026-12-05 122657.mp4`. It stays outside the repository and was not reviewed.
- Removed unused template files in `frontend/src/assets/`; replaced the template `frontend/README.md`; marked the completion plan as historical.
