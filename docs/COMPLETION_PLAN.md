# FloorTrack AI: completion plan to "100% finished"

> **Historical plan.** It describes the project as it stood before the work began. For the current state see `docs/STATUS_REPORT.md`.

## Executive summary

"100% complete" means a new engineer can clone the repo, run one proof script, and watch the system go through the full cycle on **PostgreSQL**. That cycle is drop, migrate, seed, confirm availability through the real endpoint, run the scenarios and assert the results through the API. They can then start the stack with Docker Compose and play the conflict, PAR, shortage and silence scenarios in the UI. The location, availability and coverage views must be honest. Every TRD invariant must be enforced by the database or by a test, and every number in the README, STATUS_REPORT and pitch must be tagged measured, target or literature.

It does not mean real hardware, room-level accuracy, calibrated scores, production auth or multi-floor support.

**Where you are:** 144 SQLite tests pass, the 30 routes match the saved OpenAPI, and the six core scenarios work through the API. Against the definition, you still fail on PostgreSQL, migrations, Compose, the sensor-health page, results records, STATUS_REPORT and the confidence-formula mismatch. The largest single risk is the SQLite→PostgreSQL move, so it goes first.

## Corrections to the existing plan (apply before starting)

| # | Issue | Correction |
|---|---|---|
| 1 | **File-name mismatch.** Your prompt cites `05_BACKEND_SCHEMA.md`, `03_UI_UX_DESIGN.md` and `04_APPFLOW…`. The canonical set actually has `03_DATA_MODEL.md`, `04_UI_UX.md` and `05_IMPLEMENTATION_PLAN.md`. | Treat the README authority order as binding: TRD, then DATA_MODEL, then PRD, UI_UX and PLAN. Fix the references in the plan and prompt. |
| 2 | **Confidence vocabulary and weights.** Code uses camera/BLE/agreement/freshness/coverage at 0.25/0.25/0.20/0.15/0.15. TRD uses `ble_quality`, `camera_confidence`, `identity_confidence`, `temporal_alignment` and `zone_consistency` at 0.35/0.30/0.15/0.10/0.10, minus conflict and stale penalties. | The TRD wins. Change the code and `THRESHOLDS.md`, not the TRD. |
| 3 | **Band thresholds.** The TRD names four bands (`high`/`medium`/`low`/`stale`) but gives no cut-offs. | Decide once: keep 0.80/0.55/0.30 and record them in the TRD as a labelled decision. Add the rule that a single-modality decision can never be `high`, plus a test. |
| 4 | **BackgroundTasks / session lifetime.** A request-scoped DB session closes when the response returns. | The expiry sweep and any deferred work open their **own** session per run. Never reuse the request session. Use a lifespan task with clean cancellation on shutdown. |
| 5 | **Migration ordering.** | Order: extensions (e.g. `pgcrypto`) → enums/CHECKs → tables in FK order → indexes → provenance trigger **last** → seed. Seed runs after the trigger exists, so it proves the trigger accepts `status_unknown`. |
| 6 | **Provenance trigger strictness.** It must fire on `BEFORE INSERT OR UPDATE`, not just INSERT, or an UPDATE bypass slips through. | It allows only `user` (needs actor, reason, timestamp) and `workflow_adapter` (needs non-empty adapter name, reason, timestamp). It rejects `bulk_import`, `sensor`, `simulator`, `ble` and null/unknown sources. `status_unknown` is the only value permitted without provenance. |
| 7 | **Status-expiry adapter.** | It runs as the named `status-expiry-sweep` adapter, writes history and audit in the same transaction, and is idempotent. |
| 8 | **Open decisions.** Eight are listed in `08_GLOSSARY_AND_OPEN_GAPS.md`. | Close the ones the gates need in step A1 (below). Defer the rest explicitly as known limits. |
| 9 | **Repo hygiene.** `.gitignore` has a stray `.envMINI PROJECT/` entry and `MINI PROJECT/` is untracked. | Fix in step A1. |

---

## Gate A: Trustworthy tests

### A1. Close decisions and tidy the repo (0.5 day)
- **Goal:** Make the minimum decisions that block implementation.
- **Decide and record in the canonical docs (one line each):**
  - usable statuses (suggest only `available`, and only within the confirmation window)
  - manual `missing`: not permitted in the MVP, and listed as a known limit
  - concurrent status updates: last-write-wins, with every write kept in history
  - auth: shared token, documented as prototype-level
  - retention: documented only, no deletion job
  - forecast demand: seeded demand events, no cancellation handling
  - live updates: polling (WebSocket is optional T2)
  - confidence weights and bands, per corrections 2 and 3
- **Files:** `02_TRD.md`, `08_GLOSSARY_AND_OPEN_GAPS.md`, `.gitignore`
- **Accept:** The open-decisions list is closed or explicitly deferred. `.gitignore` is clean and `MINI PROJECT/` is either committed or ignored on purpose.

### A2. Move to PostgreSQL with migrations (1–1.5 days)
- **Goal:** Replace SQLite with PostgreSQL via Alembic, with the full table set from the data model.
- **Files:** `backend/app/database.py`, `config.py`, new `backend/alembic/**`, `requirements.txt`, models
- **Accept:**
  - Migrations run on an empty PostgreSQL database.
  - UUID keys, `timestamptz` and JSONB are in place.
  - Unique idempotency keys exist.
  - `confidence_band` and `decision_status` have CHECK constraints.
  - `camera_events` has no `not_seen`-style column.
  - The provenance trigger from correction 6 is created last.
- **Invariant protection (negative tests):** Direct SQL `INSERT` and `UPDATE` with `bulk_import`, `sensor`, `simulator` and `ble` sources all fail.
- **Verify:** `alembic upgrade head` on a blank DB, then the provenance-rejection tests.

### A3. Isolated test database (0.5 day)
- **Goal:** Tests run only against `floortrack_test`.
- **Files:** `backend/tests/conftest.py`, `pytest.ini`, `.env.example`
- **Accept:** The DB name comes from an env var. `conftest.py` aborts if the name is anything other than `floortrack_test` (the demo and proof DBs are untouchable). The whole existing suite is green on PostgreSQL.
- **Verify:** `pytest -q` passes. Pointing the env var at a different DB name makes the suite refuse to start.

### A4. Align the confidence engine with the TRD (0.5–1 day)
- **Goal:** Implement the TRD formula, terms, penalties and bands, with all terms stored per decision.
- **Files:** `backend/app/services/confidence.py`, fusion service, `docs/THRESHOLDS.md`, existing confidence tests
- **Accept:**
  - Identical evidence gives identical scores.
  - Single-modality cannot be `high`.
  - A non-adjacent conflict gives `sensor_disagreement` and still stores the computed band.
  - The score is never labelled a probability.
- **Negative tests:** conflict at a high score and at a low score both yield `sensor_disagreement`.
- **Verify:** `pytest backend/tests/test_confidence.py`.

### A5. Missing invariant and edge tests (1 day)
- **Goal:** Close the test gaps from the definition of done.
- **Tests to add:**
  - fusion conflict end to end through HTTP
  - UPDATE-bypass of provenance
  - BLE-only decision
  - single-gateway and empty-BLE batch via HTTP (no estimate, no state change)
  - a never-confirmed asset excluded from usable counts
  - camera silence mutates nothing
  - heartbeat mutates nothing, and a healthy idle camera stays `active`
  - atomic status history
  - idempotent expiry
  - forecast zero-demand
  - "Negligent Ward" (accusatory vocabulary) rejected
  - ingestion endpoints cannot write availability
- **Accept:** Every invariant in the brief has at least one negative test.
- **Verify:** `pytest -q` is green, with a count increase recorded.

### A6. Frontend vitest (0.5 day)
- **Goal:** Add basic frontend tests for the conflict chip, band display and forecast display.
- **Files:** `frontend/src/**`, vitest config
- **Accept:**
  - `sensor_disagreement` renders before any band styling.
  - Bands show as words with the uncalibrated score.
  - The forecast shows `calibrated=false` and shortfall units, with no percentage.
  - `status_unknown` looks distinct from `available`.
- **Verify:** `npm test`, `npm run lint` and `npm run build`.

### A7. Simulator tests (0.5 day)
- **Goal:** Cover the simulators in the full test run.
- **Accept:** `pytest` from a fresh clone covers both backend and simulators.
- **Verify:** Fresh clone, install, `pytest`, green.

**Gate A exit:** `pytest` and `npm test` are green from a fresh clone on PostgreSQL, and the guard refuses non-test databases.

---

## Gate B: Clean-database proof

### B1. Docker Compose (0.5 day)
- **Goal:** One command starts PostgreSQL, the backend and the frontend.
- **Files:** `docker-compose.yml`, Dockerfiles, `.env.example`
- **Accept:** A clean machine starts everything. Ports in `.env.example` match the real ones. Health checks pass.

### B2. Proof script (1 day)
- **Goal:** One script does drop → recreate → migrate → seed → confirm via the real endpoint → run all core scenarios → assert through the API.
- **Files:** new `scripts/prove_clean_rebuild.*`, `backend/scripts/seed.py`, `confirm_assets.py`, `simulators/run_scenario.py`
- **Scenarios asserted:** agreement, conflict, tag failure (camera-only), camera silent, unknown asset, status never confirmed, status expiry, single-gateway.
- **Accept:**
  - The script targets a dedicated proof DB with its own name guard.
  - Seed inserts only `status_unknown`.
  - Confirmation goes through `POST /assets/{id}/operational-status`.
  - Exit code is non-zero on any failed assertion.
  - Output is written to `results/` with date and commit ID.
- **Verify:** Run it twice in a row from scratch. Both runs pass.

**Gate B exit, then freeze features.** Only bug fixes and the C/D/E items continue.

---

## Gate C: Remaining gaps

### C1. Scheduled status-expiry sweep (0.5 day)
- **Goal:** Lifespan background loop, with the interval set by an env var.
- **Files:** `backend/app/main.py`, `routers/admin.py`, sweep service
- **Accept:**
  - It uses its own session per run (correction 4) and runs as `status-expiry-sweep`.
  - It cancels cleanly on shutdown.
  - Manual and scheduled runs produce identical results.
- **Negative test:** an expired status becomes `status_unknown` and drops out of usable counts, with no location change.
- **Verify:** Set a short interval, confirm an asset, wait, and the asset expires without a manual call.

### C2. Replace 501 stubs with cheap required endpoints (0.5–1 day)
- **Goal:** Implement `GET /sensors`, `GET /health`, status-history and any other remaining stubs.
- **Accept:** No 501 routes remain. Responses are typed. The `GET /sensors` response keeps `heartbeat_status`, `last_heartbeat_at`, `last_detection_at` and timeout as **separate** fields.
- **Negative test:** a device with fresh detections but a stale heartbeat reports degraded or offline, and no asset changes state.

### C3. Sensor Health page (0.5 day)
- **Files:** `frontend/src/pages/SensorHealthPage.tsx`
- **Accept:** The page shows heartbeat status and detection coverage separately, with explicit empty, error and offline copy. An offline sensor never labels an asset missing.

### C4. Minimal history view (0.5 day, in scope because UI/UX requires it)
- **Goal:** Show status history from the C2 endpoint inside the asset detail drawer, with no new route.
- **Accept:** Each entry shows source, actor or adapter, reason and time. If you drop this step, record it as a known limit instead.

### C5. Imbalance and transfer recommendations (0.5–1 day)
- **Goal:** Neutral surplus/deficit and recommended-transfer logic based on usable counts versus PAR.
- **Accept:** Vocabulary is `surplus`, `deficit`, `imbalance` and `recommended transfer`. Nothing in the UI or API says "hoarder" or "negligent". Recommendations are drafts only, with no automatic redistribution.
- **Negative test:** unknown-status assets never count toward surplus.

### C6. Shared-token auth on write endpoints (0.5 day)
- **Accept:** All four write endpoints and the admin sweep need the token. Simulators send it. Missing or wrong token returns 401. It is documented as prototype-level only.

### C7. OpenAPI hardening (0.5 day)
- **Accept:** Real title and version, typed response models, and the live route set equals the saved `docs/openapi.json` (compare the two route sets again as you did before).

### C8. Live updates (0.5 day)
- **Goal:** Documented polling for the first demo, which is the lower-risk choice. WebSocket is optional T2.
- **Accept:** The map, inventory and alerts refresh within a stated interval. Investigate the inventory page's earlier stuck-loading state and confirm it loads reliably.

**Gate C exit:** `pytest`, `npm test` and the proof script all stay green after every step.

---

## Gate D: Claims and docs

### D1. Reconcile documentation (1 day)
- **Files:** `README.md`, `docs/DEMO_SCRIPT.md`, new `docs/STATUS_REPORT.md`, `THRESHOLDS.md`, `.env.example`, `results/`
- **Accept:**
  - The README no longer claims SQLite.
  - `DEMO_SCRIPT.md` matches a real run.
  - Every number is tagged measured (with test name and commit), target `[T]`, or literature.
  - The known-limits section covers: software-only, simulated sensors, zone-level only, uncalibrated scores, `calibrated=false` forecasts, shared-token auth, no real hospital data, no clinical use, and the deferrals from step A1.
  - Competitor language reads "not found in the reviewed sources", with search scope and date.
  - `results/` holds a record for every scenario run.
- **Verify:** Grep the docs for untagged figures (market size, minutes saved, cost reduction, 12 cm), and for any statement describing YOLO, XGBoost, AoA or OCR as current capabilities.

---

## Gate E: Demo rehearsal

### E1. Two clean runs (0.5 day)
- **Accept:** Two full runs from a clean clone, each timed with a stopwatch and screenshotted, plus a fallback screen recording. Both follow `DEMO_SCRIPT.md` unchanged. Anything that deviates is fixed as a bug, with no new features.

---

## Effort summary

| Gate | Estimate |
|---|---|
| A | ~4.5–5.5 days |
| B | ~1.5 days |
| C | ~4–5 days |
| D | ~1 day |
| E | ~0.5 day |
| **Total** | **~11–13 working days** |

## Definition of Done checklist

- [ ] PostgreSQL is the only database, with Alembic migrations that run on a blank DB
- [ ] Provenance trigger fires on INSERT and UPDATE and rejects `bulk_import`, `sensor`, `simulator` and `ble`
- [ ] `conftest.py` refuses any DB other than `floortrack_test`
- [ ] Confidence formula, terms and bands match the TRD, and a single modality cannot reach `high`
- [ ] Every core invariant has a negative test (conflict, single-gateway, silence, heartbeat, provenance, availability separation, vocabulary)
- [ ] `pytest` (backend + simulators) and `npm test` are green from a fresh clone
- [ ] Docker Compose starts the stack, and `.env.example` ports match
- [ ] Proof script runs drop → migrate → seed → confirm → scenarios → API assertions, passes twice, and writes `results/` records
- [ ] Features frozen after Gates A and B
- [ ] Status-expiry sweep is scheduled, uses its own session, and runs as `status-expiry-sweep`
- [ ] No 501 stubs; `GET /sensors` and `GET /health` exist; status-history is available
- [ ] Sensor Health page shows heartbeat and detection separately
- [ ] Neutral imbalance and transfer recommendations are in place, with unknown-status assets excluded
- [ ] Shared-token auth on write endpoints, documented as prototype-level
- [ ] OpenAPI has a real title and version, typed responses, and matches live routes
- [ ] Live updates work via polling (or WebSocket), documented
- [ ] `DEMO_SCRIPT.md`, `STATUS_REPORT.md` and `README.md` match reality, with every number tagged and an honest known-limits section
- [ ] Demo run twice from a clean clone, timed, with screenshots and a fallback recording
