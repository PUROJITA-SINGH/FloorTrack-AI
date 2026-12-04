# FloorTrack AI - Status report

**As of:** 2026-12-04  
**Scope:** D1 documentation reconciliation prepared from the supplied archive view. This is an interim handoff, not the final Definition of Done and not an E1 sign-off.

## Source and commit evidence

The supplied attachment was `floortrack.md`, a flattened Markdown file, not a raw ZIP. It contains two text views (`floortrack-repo-extracted` and `floortrack-zip-extracted`); the 177 file sections in each view were identical. No `.git` directory, `.env`, `.venv`, `node_modules`, or raw binary files were included. Consequently, `git status` and `git log` cannot establish the current HEAD, working-tree changes, or whether D1 was committed. The latest proof commit IDs below are artifact metadata only; they must not be treated as the latest Git commits.

The newest included proof artifacts are:

- `results/proof_20261204T035421Z_3cf727b.json`: **PASS**, 8/8 scenarios, started `2026-12-04T03:54:21Z`, recorded commit `3cf727b`.
- `results/proof_20261204T033319Z_a978c69.json`: **PASS**, 8/8 scenarios, started `2026-12-04T03:33:19Z`, recorded commit `a978c69`.

These are historical recorded proof runs. The proof script was not rerun for this handoff.

## Verification in the archive-only Linux workspace

| Check | Result | Evidence / limit |
|---|---|---|
| Git status and log | **NOT VERIFIED** | `git status --short` and `git log -5 --oneline` reported that the extracted folder is not a Git repository. |
| Pytest collection | **PASS - collection only** | `pytest --collect-only -q` collected 264 items: 256 backend and 8 simulator tests. This is not a test pass count. |
| Full pytest run | **NOT VERIFIED** | With `TEST_DATABASE_URL` explicitly naming `floortrack_test`, pytest reported `8 passed, 2 warnings, 256 errors`; backend fixtures could not connect to `127.0.0.1:5432` (`Connection refused`). The database was not reachable, so no schema reset occurred. The 8 simulator tests passed. |
| Frontend tests | **NOT VERIFIED for the original repository** | Under Node 22.12.0, Vitest reported 71 passed and 1 failed of 72. The failure is the FloorMap warning-marker text in the flattened source (`âš `); the upload is not a raw ZIP, so this result cannot establish whether the original checkout passes. No test was changed or weakened. |
| Frontend lint | **NOT VERIFIED for the original repository** | Exit code 0, one `no-irregular-whitespace` warning on the same serialized marker in `FloorMap.test.tsx`. |
| Frontend build | **PASS on the extracted text view; NOT VERIFIED on the original repository** | `npm run build` exited 0 with TypeScript and Vite. |
| Runner syntax | **PASS on the extracted text view** | `python -m py_compile run.py` exited 0. This does not start the application. |
| Docker Compose | **NOT VERIFIED** | Docker is not installed in this workspace. |
| Live database / proof script | **NOT VERIFIED / NOT RUN** | `pg_isready` found no PostgreSQL server on `127.0.0.1:5432`. The clean-rebuild proof was not run and no result file was created. |
| E1 demo rehearsals | **NOT VERIFIED / NOT RUN** | Stopwatch runs, screenshots, and a fallback screen recording require the operator and a clean disposable database. |

**Measured handoff environment output:** Python 3.13.18, Node 20.20.2, and npm 10.8.2. `npm ci` completed but warned that the locked Vitest 5 package requires a newer Node engine; the frontend commands were therefore rerun using Node 22.12.0. The flattened source still prevented a clean frontend test/lint verification.

## Recorded project state (historical, from `docs/PROGRESS.md`)

- The progress log records Gates A and B and C1-C8 as completed in prior runs. It reports a historical 264-test pytest pass and 72 frontend tests passing, but does not attach a commit ID to that exact full test run. Those figures are **NOT VERIFIED for this handoff**.
- The current collection count is 264 total, not 264 backend-only: 256 backend items plus 8 simulator items.
- The latest included proof records independently show two 8/8 proof runs at commits `a978c69` and `3cf727b`.
- The progress log records that all seeded sensors show Offline until heartbeats arrive because the scenario definitions send no heartbeats. This is expected liveness behavior, not an asset-missing signal.
- The inventory-page stuck-loading report was not reproduced in the logged Linux checks; the cause on the Windows machine remains unconfirmed.

## D1 documentation reconciliation

Prepared changes update `README.md`, `docs/DEMO_SCRIPT.md`, `docs/THRESHOLDS.md`, `docs/STATUS_REPORT.md`, `run.py`, `NOTES.md`, and the D1 entry in `docs/PROGRESS.md`. The historical SQLite/144-test summary in `docs/COMPLETION_PLAN.md` is labelled as a superseded baseline. No feature or test was changed. The corrected confidence documentation distinguishes the canonical TRD weights from implementation assumptions, records the 0.10 conflict penalty, and explains the synthetic P-004 medium result (about 0.66; frozen-time recomputation 0.6625).

D1 is **prepared but not applied or committed to the user's Windows checkout**. The archive-only verification blockers above remain.

## Open items and known limits

- **A4/A5 audit: OPEN.** The negative-test-by-test mapping to file, function, and asserted behavior is unfinished.
- **Fusion race regression: OPEN.** The requested regression test for the same-asset fusion race fix is still outstanding.
- **E1: NOT VERIFIED.** Two clean-copy rehearsals, stopwatch timings, screenshots, and a fallback screen recording remain manual tasks.
- **Windows and Docker: NOT VERIFIED in this handoff.** Earlier dated Windows/Docker results remain in `docs/PROGRESS.md`; they were not repeated here.
- **Competitor search: NOT VERIFIED.** No dated search scope or reviewed-source record is present, so no competitor capability comparison is claimed.
- **Prototype boundary:** software-only; synthetic sensor inputs; one seeded floor and infusion pumps; zone-level only; confidence uncalibrated; forecast `calibrated=false`; shared-token access is not production authentication; no real hospital data; no clinical use.

## Operator actions still required

1. Apply and review the D1 file updates in the actual working tree without overwriting unrelated local changes.
2. On Windows, run the guarded pytest suite with `TEST_DATABASE_URL` targeting only `floortrack_test`, then run frontend tests, lint, and build under a Node version allowed by the lockfile.
3. If those checks pass, run `scripts/prove_clean_rebuild.py` only against `floortrack_proof`; review and commit its new result record locally.
4. For E1, use two clean disposable copies. Manually time each full run, capture screenshots, make a fallback screen recording, and note deviations. Do not reset `floortrack` without explicit approval.

## Windows verification, 2026-12-05 (supersedes the NOT VERIFIED rows above)
Run on the Windows checkout at commit a8c8776 with the D1 files applied but not yet committed.
- run.py: started backend and frontend; /zones, /assets, /inventory, /inventory/recommendations, /alerts, /forecast and /sensors returned 200; Ctrl+C stopped both.
- pytest (TEST_DATABASE_URL = floortrack_test): 264 passed, 1 warning (Starlette httpx deprecation).
- npm test: 72 passed (8 files). npm run lint: 0 warnings, 0 errors. npm run build: success.
- prove_clean_rebuild.py: RESULT PASS (8/8 scenarios), 18 write routes refused missing and wrong tokens.
- Still NOT VERIFIED: E1 rehearsals (stopwatch, screenshots, fallback recording), A4/A5 test-by-test audit, fusion race regression test, inventory stuck-loading cause.
