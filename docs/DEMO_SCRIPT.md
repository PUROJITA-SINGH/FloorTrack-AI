# FloorTrack AI - Demo walkthrough

**Status:** matches a real run. The steps below were run twice, one after the other, each from a fresh clone of commit `7a3679f` with a freshly reset demo database, in headless Chromium on Linux (`scripts/e1_rehearsal.py`). Every value quoted here was read from the screen in both runs and was identical; both runs and their timings are in `results/e1/`. That rehearsal was automated, so its timings (about 7 seconds of actions) are not a presenter's timing. The stopwatch run by a person, the screenshots on your own machine and the fallback recording still have to be made by hand (see the end).

## Purpose and boundaries

Show uncertainty-aware zone tracking, the separation of location from availability, the inventory views, the forecast disclosure and the sensor-health display. All inputs are synthetic. Do not describe the demo as real hardware, room-level accuracy, calibrated confidence or clinical use.

## Preflight (Windows PowerShell, from the repository root)

1. `backend/.env` must contain a `DATABASE_URL` for the demo database (`floortrack`) and a non-empty `FLOORTRACK_API_TOKEN`. Never print or share the token.
2. Start from a clean demo database. `floortrack` is the demo database, so resetting it is the normal way to get a clean run; it erases everything in it:

   ```powershell
   .\.venv\Scripts\python.exe backend\scripts\reset_demo.py --confirm
   ```

   (`reset_demo.py` refuses only `floortrack_test`; check `DATABASE_URL` before running it.) Do not skip this: `shortage_surge` and earlier confirmations stay in the database.
3. Start both servers and wait until the page opens:

   ```powershell
   .\.venv\Scripts\python.exe run.py
   ```

   Page <http://localhost:5173>, API health <http://localhost:8000/api/v1/health>. Measured on Linux: ready about 2 seconds after the command.
4. Open a second PowerShell window in the repository root for the scenario commands. Set the token there too (the simulators read it from the environment, then `backend/.env`).

## Walkthrough (expected values are from the real runs)

### 1. Open the map and enter the token
Open <http://localhost:5173>. The map shows six zones and the line "Refreshes every 10 seconds." Paste the token into **Access token for changes** and press **Use token**; the page says "Access token entered." Keep the token out of screenshots.

### 2. An unconfirmed pump: location and availability are separate
Search `P-042` and open it. Expected: **Zone unknown**, Confidence **STALE** with "Uncalibrated evidence score: -", and under Operational status **Unknown / Not confirmed**, "Reason: initial seed state". Say: a sensor can say where a pump is, never whether it is ready for patients.

### 3. Sensor Health
Open **Sensor health**. Expected: "Devices: 7 offline" (4 gateways and 3 cameras). No heartbeat has arrived and the scenarios send none, so Offline is the correct reading. It does not mark any asset missing and changes no location, band or status.

### 4. Silence produces no state
```powershell
.\.venv\Scripts\python.exe simulators\run_scenario.py --scenario camera_silent
```
Expected: exit code 0, `state_changed: False`, "location_confidence_and_availability_unchanged: true". Say: a quiet camera updates a coverage figure and nothing else.

### 5. Sensor disagreement
```powershell
.\.venv\Scripts\python.exe simulators\run_scenario.py --scenario ble_signal_bleeding
```
On the map press **Run fusion**; a marker for **P-004** appears in Ward A with a warning triangle. Search `P-004` and open it. Expected: red **Sensor disagreement** chip, band **MEDIUM**, "Uncalibrated evidence score: 0.66", "Camera: Ward A", "BLE: Ward B (2 gateways)", "BLE quality: 0.65", "Calibration: site-simulated", and the line "Sensor disagreement: camera reports Ward A, BLE reports Ward B (confidence 0.66, medium band)". The location stays at the camera's Ward A; the conflicting BLE zone is not adopted. A "Location review needed" alert is raised. The score is 0.6625 before rounding.

### 6. Confirm availability as a named user
In the P-004 drawer press **Confirm available**. Expected: Operational status **Available**, "Confirmed by demo_operator", a reason, and an entry under Status history. This is the only step that writes availability.

### 7. A located pump that was never confirmed
```powershell
.\.venv\Scripts\python.exe simulators\run_scenario.py --scenario status_never_confirmed
```
Press **Run fusion**, search `P-009`. Expected: located in Ward A, availability **Not confirmed**.

### 8. Inventory
Open **Inventory**. Expected table after steps 1 to 7: Storage usable 0 of PAR 5 (Deficit of 5); Ward A usable 1, status unknown 1, PAR 10 (Deficit of 9); Ward B usable 0 of PAR 8 (Deficit of 8); total usable 1 of 23. "Recommended transfers" reads "No recommended transfers: no zone has a surplus", because only confirmed pumps count and nothing is in surplus. Open alerts include PAR deficits and "Location review needed". Say: unknown-status pumps never count as usable or as surplus; alerts use neutral wording.

### 9. Forecast
Open **Forecast**. Expected: "Shortage indicator - Not a probability", **0.94 Critical**, Demand (7 days) 17, Projected usable 1, Shortfall units 16, **Calibrated false**. Say: a reproducible shortfall ratio of seeded demand against usable supply, not a prediction.

### 10. Optional, run last: shortage surge
```powershell
.\.venv\Scripts\python.exe simulators\run_scenario.py --scenario shortage_surge
```
Reload the Forecast page. Expected: **0.99 Critical**, Demand 114, usable 1, shortfall 113. This persists until the next reset.

## Stop
Press Ctrl+C in the `run.py` window. It does not reset the database; reset again before the next run.

## Still to do by hand (E1)
The automated rehearsal does not replace these, which need a person and their machine:
1. Two full runs on your Windows machine from a clean clone, each timed with a stopwatch, following this script unchanged.
2. Your own screenshots (the rehearsal screenshots are in the delivered archive, taken in Chromium on Linux).
3. A fallback screen recording of one full run (the delivered `recording.webm` is a Linux headless recording).
4. Note any deviation from this script and report it as a bug.
