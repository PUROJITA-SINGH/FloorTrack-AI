# FloorTrack AI - Demo walkthrough

**Status:** This is a source-checked walkthrough, not a completed rehearsal. No stopwatch run, screenshots, or fallback recording are included in the current evidence. E1 still requires two clean-copy runs; see `docs/STATUS_REPORT.md`.

## Purpose and boundaries

Show the prototype's uncertainty-aware zone tracking, separation of location from availability, inventory views, forecast disclosure, and sensor-health display. Inputs are synthetic. Do not describe the demo as real hardware, room-level accuracy, calibrated confidence, or clinical use.

A clean seed contains one demo floor and thirteen infusion pumps. **[Measured seed check]** The latest included proof record is `results/proof_20261204T035421Z_3cf727b.json` (commit `3cf727b`); it records 13 seeded assets as `status_unknown` and an 8/8 proof result. These records are not hospital data.

## Preflight - Windows PowerShell

1. Use the local PostgreSQL path described in `README.md`. Check `backend/.env` before starting: `DATABASE_URL` must name the intended demo database and `FLOORTRACK_API_TOKEN` must be non-empty. Never print or share the token.
2. The standard startup applies migrations and seeds if the database is empty; it does not reset existing state.
3. If the demo database is not a clean copy, do not run `backend/scripts/reset_demo.py --confirm` against `floortrack` unless you explicitly intend to erase it. That script only refuses `floortrack_test`; it does not protect `floortrack`. For a clean rehearsal, point `backend/.env` at a disposable database copy first.
4. Have a stopwatch ready. For each E1 run, manually record start/end time, capture screenshots at the map, disagreement, status/history, inventory, and forecast views, and make a fallback screen recording. **These are manual tasks and have not been done for this handoff.**

## Start the app

From the repository root:

```powershell
.\.venv\Scripts\python.exe run.py
```

Wait for the services to start, then open:

- Map: <http://localhost:5173>
- Inventory: <http://localhost:5173/inventory>
- Forecast: <http://localhost:5173/forecast>
- Sensor Health: <http://localhost:5173/sensors>
- API health: <http://localhost:8000/api/v1/health>

Paste the same token configured in `backend/.env` into **Access token for changes** in the UI. Keep it out of screenshots and recordings.

## Walkthrough

### 1. Show the map and an unconfirmed asset

1. Search for `P-042` and open its detail drawer.
2. Point out that availability is `Not confirmed` (`status_unknown`) until a user or workflow adapter records it. A sensor location never means the pump is ready for use.
3. The clean seed has no location observations, so an asset may have no current zone until a scenario supplies positive evidence.

### 2. Explain Sensor Health

Open `/sensors`. On a clean seed the devices read Offline because no heartbeat has been received. The scenario definitions do not send heartbeats. Detection coverage and heartbeat status are separate; Offline does not label an asset missing and does not change availability.

### 3. Demonstrate silence

In a second PowerShell window, from the repository root:

```powershell
.\.venv\Scripts\python.exe simulators\run_scenario.py --scenario camera_silent
```

Explain that silence does not move an asset, change its confidence band, or update availability. The endpoint may update coverage metadata only. The simulator assertion compares the asset fields that must remain unchanged.

### 4. Demonstrate disagreement

```powershell
.\.venv\Scripts\python.exe simulators\run_scenario.py --scenario ble_signal_bleeding
```

Open the P-004 details. Show `sensor_disagreement`, the camera/BLE zone reports, and the retained confidence band. The included proof record reports P-004 as medium. A same-time recomputation from the configured synthetic inputs gives 0.6625 (about 0.66); this is an uncalibrated software score, not a probability or a measured location accuracy. Do not claim that the conflicting BLE zone was selected as the asset's location.

### 5. Show the availability workflow and history

In the asset drawer, confirm an asset as Available using a demo actor label and a short reason. This is the only demo step that intentionally writes availability. Show the source, actor, confirmation time, and status-history entry. Do not use real staff or patient information.

### 6. Show inventory and forecast

Open `/inventory` and point out the usable, in-use, maintenance, and unknown counts, the PAR balance, and any recommended transfers as drafts. `status_unknown` is excluded from usable counts.

Open `/forecast` and point out demand, usable supply, shortfall units, the band, and `calibrated=false`. The indicator is a deterministic shortfall ratio, not a probability.

### Optional: show a never-confirmed asset

This scenario locates P-009 but makes no availability write; it also checks that the unknown asset is excluded from usable inventory:

```powershell
.\.venv\Scripts\python.exe simulators\run_scenario.py --scenario status_never_confirmed
```

### Optional: show a shortage surge - run last, only on a disposable demo database

This scenario posts a demand event and changes the forecast data. It persists until the demo data is reset. Do not run it against `floortrack` unless you explicitly intend to change that database.

```powershell
.\.venv\Scripts\python.exe simulators\run_scenario.py --scenario shortage_surge
```

## Stop and record

Stop the runner with Ctrl+C. The command does not reset the database. Do not run a reset as cleanup unless you have confirmed the configured target and intend to erase it.

For E1, perform two full runs from clean copies. Manually time each run, save the screenshots, keep the fallback recording, and note any deviation from this script. No E1 rehearsal evidence is present in this handoff.
