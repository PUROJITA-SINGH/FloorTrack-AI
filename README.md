# FloorTrack AI

FloorTrack AI is a software-only hospital asset-tracking prototype. It uses a FastAPI API, PostgreSQL, a React/Vite interface, and synthetic camera/BLE inputs. It is not a clinical system.

## Authority and evidence

For behavior conflicts, follow this order: `docs/canonical/02_TRD.md` (TRD), `03_DATA_MODEL.md`, `01_PRD.md`, `04_UI_UX.md`, then `05_IMPLEMENTATION_PLAN.md`. The TRD is authoritative.

The research policy is in `docs/canonical/06_RESEARCH_AND_EVIDENCE.md`:

- **Measured** claims need a named test, date, inputs, outputs, and commit.
- **[T]** means a target, not an achieved result.
- **Assumption** means a simulated input or implementation choice, not a measured hospital outcome.
- **Unverified** means evidence is missing or the check was not run.

No market, utilization, search-time, cost-saving, accuracy, or competitor-performance claim is made here. Related-work wording, with its scope and date, is in `docs/STATUS_REPORT.md`. `docs/STATUS_REPORT.md` holds the current evidence status, the Definition of Done table and what was not checked.

## Scope and prototype limits

The seed creates one demo floor, six zones, thirteen infusion pumps, four BLE gateways, three cameras, three PAR thresholds, and ten demand events. **[Measured software seed check]** The proof records in `results/` record the seed check and 8 proof scenarios; each file names its date and commit. These are synthetic demo records, not observations from a hospital.

The seed leaves every pump `status_unknown`. Sensors, simulators, BLE ingestion, and bulk imports never set operational availability; the seed inserts only `status_unknown`. Only `POST /api/v1/assets/{asset_id}/operational-status` can record a status confirmation, with source, actor or adapter, reason, and history.

The prototype provides zone-level estimates only. It does not claim room-level or sub-metre accuracy. Confidence is an uncalibrated evidence score, not a probability. The forecast is a deterministic shortfall indicator with `calibrated=false`, not a probability. There is no real hardware, real hospital data, clinical validation, clinical use, or production authentication.

## Screenshots

Taken by the project owner on Windows on 2026-12-05 at commit `58fd06d`, during an untimed practice run of `docs/DEMO_SCRIPT.md`. All data is synthetic. There is no current screenshot of the floor map.

**An unconfirmed pump: location unknown, availability not confirmed**

![Unconfirmed asset](docs/screenshots/01-asset-unconfirmed.png)

**Sensor Health with no heartbeats received** (5 of the 7 devices are in view)

![Sensor health](docs/screenshots/02-sensor-health.png)

**Camera and BLE disagree; the location is not moved to the BLE zone**

![Sensor disagreement](docs/screenshots/03-sensor-disagreement.png)

**Availability confirmed by a named user**

![Confirm availability](docs/screenshots/04-confirm-availability.png)

**Located by camera, never confirmed**

![Never confirmed](docs/screenshots/05-never-confirmed.png)

**Inventory against PAR**

![Inventory](docs/screenshots/06-inventory-par.png)

![Open alerts](docs/screenshots/07-alerts.png)

**Shortage indicator, not a probability**

![Forecast](docs/screenshots/08-forecast.png)

**Scenario output: silence, disagreement, never confirmed**

![Scenario output](docs/screenshots/09-scenario-output.png)

## Behavior at a glance

- Camera observations and BLE batches enter through public API routes. A position needs readings from at least two distinct gateways; an empty or single-gateway BLE batch is retained as evidence but creates no position.
- Camera silence does not create an asset state or mark an asset missing.
- A non-adjacent camera/BLE disagreement sets `sensor_disagreement`, keeps the computed confidence band, and does not silently adopt the conflicting zone.
- Sensor liveness is derived from heartbeat timestamps, separately from detection coverage. The seed has no heartbeat records, and the named demo scenarios send no heartbeats; therefore the Sensor Health page shows devices as Offline until a heartbeat is received. This is expected and does not mark any asset missing.
- The map, inventory, recommended transfers, and open alerts poll every 10 seconds; a request times out after 8 seconds. **[Assumption/configuration]** These are implementation settings in `frontend/src/polling.ts`, not measured service-level guarantees.
- All non-read API requests require `Authorization: Bearer <FLOORTRACK_API_TOKEN>`. One shared token is prototype-level access control only: it does not identify a person, has no roles or expiry, and is not production authentication.

For confidence and forecast formulas, implementation assumptions, and the P-004 example, see `docs/THRESHOLDS.md`.

## Prerequisites

- Python with the pinned packages in `backend/requirements.txt`.
- PostgreSQL for the local development path. The native backend reads `DATABASE_URL` from `backend/.env`; the provided example defaults to the local `floortrack` database and the tests are guarded to use only `floortrack_test`.
- Node.js matching the current Vitest engine range (`^22.12.0`, `^24.0.0`, or `>=26.0.0`), plus npm. The lockfile's Vitest 5 dependency does not support Node 20.
- Docker Compose is optional; it runs its own PostgreSQL service on host port 5433 by default.

## Windows PowerShell: local development

Run these commands from the repository root. If the virtual environment already exists, skip its creation.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Push-Location frontend
npm ci
Pop-Location
```

Create `backend/.env` only if it does not already exist, then edit it locally. Keep the file untracked. Confirm `DATABASE_URL` points to the intended demo database (`floortrack`) and set a non-empty `FLOORTRACK_API_TOKEN`. Do not paste the token into logs, screenshots, or chat.

```powershell
Copy-Item backend\.env.example backend\.env
notepad backend\.env
```

If `backend/.env` already exists, inspect it rather than overwriting it. The application startup applies Alembic migrations and runs the idempotent seed. It does not reset or drop an existing database.

Start both servers:

```powershell
.\.venv\Scripts\python.exe run.py
```

Open:

- Dashboard: <http://localhost:5173>
- API health: <http://localhost:8000/api/v1/health>
- Swagger UI: <http://localhost:8000/docs>
- OpenAPI: <http://localhost:8000/openapi.json>

Paste the same token into **Access token for changes** in the page. The page keeps it for that browser tab only. Press Ctrl+C in the runner window to stop both servers.

## Docker Compose

The Compose database is separate from the host PostgreSQL server and binds to `127.0.0.1:5433` by default. Compose reads the **root** `.env`; it does not use `backend/.env` for its token. For writes, set a non-empty `FLOORTRACK_API_TOKEN` in the root `.env` before starting the stack.

```powershell
Copy-Item .env.example .env
notepad .env
# Set FLOORTRACK_API_TOKEN in the editor; do not print or share its value.
docker compose up --build -d --wait
docker compose ps
```

Open the same UI and API URLs listed above. `docker compose down` stops the stack and keeps its database volume. Do not use `docker compose down -v` unless you intentionally want to remove that volume.

## Tests and proof

The pytest guard rejects any database other than PostgreSQL `floortrack_test`. Set `TEST_DATABASE_URL` to that database before running the suite; never point tests at `floortrack` or `floortrack_proof`.

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://floortrack:<password>@localhost:5432/floortrack_test"
.\.venv\Scripts\python.exe -m pytest -q
Remove-Item Env:TEST_DATABASE_URL

Push-Location frontend
npm run test
npm run lint
npm run build
Pop-Location
```

Replace `<password>` locally; do not share your `.env` files. The test suite includes backend and simulator tests. The last recorded pass counts and the checks that were not run are listed in `docs/STATUS_REPORT.md` and `docs/PROGRESS.md`.

After the suite, `scripts/record_scenario_runs.py` (same guard, `floortrack_proof` only) runs all 11 simulator scenarios and writes one record per scenario into `results/`. `docs/TEST_AUDIT.md` shows which invariants were checked by deliberately breaking the code.

The clean-rebuild proof is separate from pytest and resets only `floortrack_proof`:

```powershell
.\.venv\Scripts\python.exe scripts\prove_clean_rebuild.py
```

It writes a JSON record in `results/`. Do not run it with a different target; its guard accepts only the database named `floortrack_proof`.

## Demo database safety

`backend/scripts/reset_demo.py --confirm` resets the database named by `DATABASE_URL`. It refuses `floortrack_test`, but does not protect the demo database `floortrack`. Do not run it against `floortrack` unless you explicitly intend to erase and reseed that database. The demo script starts from a reset demo database, which erases everything in it; the normal `run.py` startup is not a reset. See `docs/DEMO_SCRIPT.md` for the controlled walkthrough.

## Main folders

- `backend/` - FastAPI app, PostgreSQL models/migrations, API and tests.
- `frontend/` - React/Vite UI, polling hook and Vitest tests.
- `simulators/` - synthetic HTTP-only event and scenario runners.
- `scripts/prove_clean_rebuild.py` - isolated clean-database proof for `floortrack_proof`.
- `docs/canonical/` - product, technical, data, UI and implementation authority documents.
- `docs/PROGRESS.md` - execution log; `docs/STATUS_REPORT.md` - evidence and open items.
