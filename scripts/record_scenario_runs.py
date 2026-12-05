"""Run every simulator scenario against a clean database and keep a record of each.

Gate D1: `results/` must hold a record for every scenario that is run. This script
reuses the rebuild steps of `scripts/prove_clean_rebuild.py`: it resets
`floortrack_proof`, applies the migrations, seeds, starts a private backend,
confirms availability through the real endpoint (P-009 is left unconfirmed), and
then runs all scenarios in `simulators/scenarios/definitions.json` in order. Each
scenario's own expectations are checked by `simulators/run_scenario.py`; this
script stores the expectation, the exit code, the printed output and the asset
state read back from the API.

Run from the repository root with the project virtual environment:

    python scripts/record_scenario_runs.py

Writes `results/scenarios_<UTC>_<commit>.json`. Exit codes: 0 every scenario
passed, 1 a step or scenario failed, 2 target refused (see the proof script).
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import prove_clean_rebuild as proof  # noqa: E402

from simulators.common import load_scenario_definitions  # noqa: E402

ROOT = proof.ROOT
OUTPUT_LIMIT = 8000


def _asset_code(definition: dict[str, Any]) -> str | None:
    for block in (definition, definition.get("camera", {}), definition.get("ble", {}), definition.get("demand", {})):
        code = block.get("asset_code")
        if code:
            return str(code)
    return None


def _observed(api: proof.Api, code: str | None) -> dict[str, Any]:
    if code is None:
        return {"inventory_zone_rows": len(api.get("/inventory"))}
    asset = api.settled_asset(code)
    keys = (
        "code",
        "zone",
        "confidence",
        "confidence_band",
        "decision_status",
        "review_state",
        "camera_zone",
        "ble_zone",
        "operational_status",
        "status_source",
    )
    return {key: asset.get(key) for key in keys if key in asset}


def run_one(
    name: str,
    definition: dict[str, Any],
    api: proof.Api,
    env: dict[str, str],
) -> dict[str, Any]:
    command = [
        sys.executable,
        str(ROOT / "simulators" / "run_scenario.py"),
        "--scenario",
        name,
        "--base-url",
        api.base_url,
    ]
    started = datetime.now(UTC)
    clock = time.monotonic()
    completed = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )
    seconds = round(time.monotonic() - clock, 2)
    output = (completed.stdout + completed.stderr).strip()
    code = _asset_code(definition)
    entry: dict[str, Any] = {
        "scenario": name,
        "result": "PASS" if completed.returncode == 0 else "FAIL",
        "started_at": started.isoformat(),
        "seconds": seconds,
        "exit_code": completed.returncode,
        "command": f"python simulators/run_scenario.py --scenario {name}",
        "description": definition.get("description"),
        "expected": definition.get("expected"),
        "asset_code": code,
    }
    try:
        entry["observed"] = _observed(api, code)
    except Exception as error:  # the record must survive a read-back failure
        entry["observed_error"] = f"{type(error).__name__}: {error}"[:500]
    entry["simulator_output"] = output[-OUTPUT_LIMIT:]
    proof.say(f"{entry['result']}  scenario {name} ({seconds}s)")
    return entry


def main() -> int:
    url = proof.guarded_proof_url()
    env = proof.child_environment(url)
    started = datetime.now(UTC)
    commit = proof.git_output("rev-parse", "--short", "HEAD") or "unknown"
    changes = proof.git_output("status", "--porcelain", "--", ".", ":(exclude)results")
    proof.say(f"Target: {url.render_as_string(hide_password=True)}")
    proof.say(f"Commit: {commit}{' (uncommitted changes present)' if changes else ''}")

    definitions = load_scenario_definitions()
    recorder = proof.Recorder()
    scenarios: list[dict[str, Any]] = []
    backend: proof.Backend | None = None
    api: proof.Api | None = None
    backend_log = ""

    try:
        ok = recorder.run("reset database", lambda: proof.reset_database(url))
        ok = ok and recorder.run("migrate", lambda: proof.migrate(url, env))
        ok = ok and recorder.run(
            "seed",
            lambda: proof.run_command(
                [str(proof.BACKEND_DIR / "scripts" / "seed.py")], ROOT, env
            ),
        )

        def start_backend() -> str:
            nonlocal backend, api
            backend = proof.Backend(env)
            api = proof.Api(backend.wait_until_healthy(), env["FLOORTRACK_API_TOKEN"])
            return f"healthy at {api.base_url}"

        ok = (
            ok
            and recorder.run("start backend", start_backend)
            and recorder.run("verify seed", lambda: proof.verify_seed(api, url))
            and recorder.run(
                "confirm availability", lambda: proof.confirm_availability(api)
            )
        )
        if ok:
            for name, definition in definitions.items():
                scenarios.append(run_one(name, definition, api, env))

            def verify_backend_log() -> str:
                proof.check(backend.process.poll() is None, "backend stopped unexpectedly")
                log = backend.log_text()
                proof.check(
                    "Traceback (most recent call last)" not in log,
                    "backend logged an unhandled error (see backend_log in results)",
                )
                return "no unhandled errors"

            recorder.run("backend log", verify_backend_log)
    finally:
        if api is not None:
            api.client.close()
        if backend is not None:
            backend.stop()
            backend_log = backend.log_text()
            backend.remove_log()

    passed_count = sum(1 for entry in scenarios if entry["result"] == "PASS")
    passed = (
        len(scenarios) == len(definitions)
        and passed_count == len(definitions)
        and all(step["status"] == "PASS" for step in recorder.steps)
    )
    record: dict[str, Any] = {
        "result": "PASS" if passed else "FAIL",
        "started_at": started.isoformat(),
        "finished_at": datetime.now(UTC).isoformat(),
        "commit": commit,
        "uncommitted_changes": None if changes is None else bool(changes),
        "database": proof.PROOF_DB_NAME,
        "scenarios_passed": passed_count,
        "scenarios_total": len(definitions),
        "steps": recorder.steps,
        "scenarios": scenarios,
    }
    if not passed:
        record["backend_log"] = backend_log[-20000:]
    proof.RESULTS_DIR.mkdir(exist_ok=True)
    path = proof.RESULTS_DIR / f"scenarios_{started.strftime('%Y%m%dT%H%M%SZ')}_{commit}.json"
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    proof.say(f"\nRESULT: {record['result']} ({passed_count}/{len(definitions)} scenarios)")
    proof.say(f"Record: {path.relative_to(ROOT)}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
