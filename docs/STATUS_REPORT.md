# FloorTrack AI - Status report

**As of:** 2026-12-05. **Code under review:** commit `86df54f` (A4/A5 audit, fusion race test, D1 follow-up and E1 rehearsal on top of `7a3679f`), records at `a0a1607`. The Docker check ran at `4cb5b84` and the owner's demo runs at `58fd06d`. Tests, frontend checks and the proof script were last run at `4d9974a` (documents only changed since `86df54f`).

Each row says where the check ran. "Windows" is the project owner's machine (PowerShell, PostgreSQL on port 5432). "Linux" is a sandbox with PostgreSQL 16. Nothing here is a hospital result: all inputs are synthetic.

## What is verified

| Check | Result | Where and evidence |
|---|---|---|
| Backend and simulator tests | **264 passed** at `3cf727b` (C8) and again with the D1 files | Windows, `docs/PROGRESS.md` |
| Same suite plus 7 new tests | **271 passed** (119 s) | Windows at `86df54f`; also Linux (`docs/TEST_AUDIT.md`) |
| Frontend tests, lint, build | **72 passed**, 0 lint warnings, build succeeds | Windows (C8 and D1) |
| Clean-database proof script | **8 of 8 scenarios PASS**, 18 write routes refuse a missing and a wrong token | Windows; records `results/proof_*.json` (latest `proof_20261205T054100Z_86df54f.json`) |
| All 11 simulator scenarios | **11 of 11 PASS** | Windows, `scripts/record_scenario_runs.py` at `86df54f`, record `results/scenarios_20261205T054030Z_86df54f.json`; also Linux |
| `run.py` starts both servers and the main API reads answer 200 | PASS | Windows, `docs/PROGRESS.md` (D1 check) |
| Demo script against a live stack, twice from fresh clones | **2 of 2 PASS**, identical screen values | Linux, headless Chromium, `results/e1/`, `docs/DEMO_SCRIPT.md` |
| Docker Compose stack with the nginx proxy, after the C gates | **PASS**, one run: 3 of 3 containers healthy, page and proxy 200, write without token 401 and with token 200 through the proxy, 2 simulator scenarios exit 0 against the containers | Windows, Docker 29.1.3, repository at `4cb5b84`, `docs/PROGRESS.md` (no record file in `results/`) |
| Demo walkthrough by a person (E1), steps 1 to 9 | **2 timed runs completed**: about 3 min (seconds not recorded; screen recording 3:04) and 3:39; no screen differences from the expected values reported apart from two script wording gaps, now corrected | Windows, owner's report at `58fd06d`, `docs/PROGRESS.md` (no record file in `results/`) |
| Latest full check: pytest, frontend tests, lint, build, proof script | **271 passed**, **72 passed**, lint 0 warnings and 0 errors, build succeeds, proof **8 of 8** | Windows at `4d9974a`, 2026-12-05; record `results/proof_20261205T070928Z_4d9974a.json` |
| Test audit A4/A5 | **Done**: 16 deliberate code breaks, 14 caught at once, 1 real gap fixed, 1 equivalent change re-checked | Linux, `docs/TEST_AUDIT.md` |
| Fusion race regression test | Fails 5 of 5 runs without the row lock, passes with it | Linux, `backend/tests/test_fusion_concurrency.py` |
| Docs grep: SQLite, untagged figures, YOLO/XGBoost/AoA/OCR as capabilities | Clean: remaining hits are negations or "deferred" | This step (README, NOTES, SCOPE, DEMO_SCRIPT, THRESHOLDS, canonical docs) |

## What is not verified

- **Limits of the E1 runs.** Times and observations are the owner's report; the screen recording is kept outside the repository and was not reviewed here. The timed runs had no screenshots; those in `docs/screenshots/` come from an earlier untimed run. Step 10 was not run.
- **Docker Compose** was checked once after the C gates (see the verified table). It was one run on one machine; only 2 of the 11 scenarios and the P-004 screen were run against the containers, and the proof script and the full test suite were not.
- **Inventory page "stuck loading"** seen once on Windows: not reproduced anywhere; the cause is unknown. Timeouts, a Retry button and 10-second polling are in place.
- **Related-work claims.** See below.
- **A few audit rows** (empty BLE batch, ingestion cannot write availability) have tests but were not broken on purpose.
- No current screenshot of the floor map is in `docs/screenshots/`.

## Related work (competitor wording)

In the 25 sources reviewed for this project (listed in `MINI PROJECT/RESEARCH PAPERS.md`, version 1.1 dated 2026-09-05), a system that combines optical camera detection with BLE gateway readings for zone-level hospital equipment tracking was **not found in the reviewed sources**. Scope limits: that is a statement about those 25 sources only, not about the market or the wider literature; no new search was run after 2026-09-05; the exact search dates and queries were not recorded; and some sources in that index are flagged unverified (the ⚠ rows). No claim is made that no such product or paper exists, and none is made about how any competitor performs.

## Limits of the prototype

Software only; sensors simulated; one seeded floor, six zones, 13 infusion pumps; zone-level only, with no room-level or sub-metre claim; confidence is an uncalibrated evidence score, not a probability; the forecast is `calibrated=false`; shared-token access is not production authentication (no user identity, roles, expiry or encryption); no real hospital data; no clinical use. Deferred from step A1: manual `missing` status not permitted, last-write-wins on concurrent status updates (every write kept in history), retention documented but no deletion job, WebSocket updates not built (polling every 10 seconds). Not polled: floor plan, Sensor Health and Forecast pages. Transfer drafts are not required to match a current recommendation. In the seeded demo no zone has a surplus, so the Recommended transfers list is empty (measured in both rehearsals); the transfer logic is covered by tests only.

## Definition of Done

| # | Item | Status | Evidence |
|---|---|---|---|
| 1 | PostgreSQL only, Alembic migrations on a blank database | PASS | proof script (drop, migrate 0002, seed) |
| 2 | Provenance trigger on INSERT and UPDATE rejects `bulk_import`, `sensor`, `simulator`, `ble` | PASS | `test_provenance.py`, audit |
| 3 | Test guard refuses any database but `floortrack_test` | PASS | exit code 4 seen on a fresh clone at gate A |
| 4 | Confidence matches the TRD; one modality cannot reach `high` | PASS | `test_confidence.py`, audit |
| 5 | Every core invariant has a negative test | PASS | `docs/TEST_AUDIT.md` (2 rows not broken on purpose) |
| 6 | pytest and npm test green from a fresh clone | PASS | Windows: pytest 271 at `86df54f`, npm test 72 at `3ab3410` (frontend unchanged since); Linux 271/72 |
| 7 | Docker Compose starts the stack; `.env.example` ports match | PASS (one run, Windows, `4cb5b84`) | `docs/PROGRESS.md` Docker check: all three containers healthy, host ports 5173, 8000 and 5433 as in `.env.example`, write routes through nginx refuse a missing token and accept the right one |
| 8 | Proof script passes twice and writes records | PASS | `results/proof_*.json` (many runs) |
| 9 | Features frozen after A and B | PASS | the C-gate work was planned in the completion plan; this step added tests, docs and scripts only |
| 10 | Status-expiry sweep scheduled, own session, runs as `status-expiry-sweep` | PASS | `test_status_sweep_scheduler.py` |
| 11 | No 501 stubs; `/sensors`, `/health`, status history exist | PASS | no 501 or NotImplemented in `backend/app` |
| 12 | Sensor Health page shows heartbeat and detection separately | PASS | vitest (11 tests) and the rehearsal screenshot |
| 13 | Neutral imbalance and transfer recommendations; unknown-status excluded | PASS | `test_recommendations.py`, `test_redistribution_drafts.py` |
| 14 | Shared-token auth, documented as prototype-level | PASS | `test_write_token.py`, proof script |
| 15 | OpenAPI title, version, typed responses, matches routes | PASS | `test_openapi.py`, `test_response_contract.py` |
| 16 | Live updates by polling, documented | PASS | `refresh.test.tsx`, README |
| 17 | DEMO_SCRIPT, STATUS_REPORT, README match reality; numbers tagged; honest limits | PASS | greps above; demo script followed in the E1 runs, with two wording gaps corrected afterwards |
| 18 | Demo run twice from clean clones, timed, screenshots, fallback recording | **PASS, with limits** | two timed runs by the owner on Windows (about 3 min; 3:39) and a screen recording of a full run; screenshots (`docs/screenshots/`) come from an untimed run, not the timed ones, so the plan's E1 wording "each ... screenshotted" is not met; the first timed run used a clone that had two interrupted attempts before it |

## Next steps for the owner

No Definition of Done item is waiting on a run. Optional: add a floor map screenshot, and take screenshots during a timed run if the stricter E1 wording must be met.
