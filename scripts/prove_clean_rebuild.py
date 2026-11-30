"""Gate B2: rebuild the proof database from nothing and verify it through the API.

Steps: reset floortrack_proof -> Alembic head -> seed -> start a private backend
-> check that writes need the shared token -> confirm availability through the
real endpoint -> run the eight B2 scenarios -> write a record to results/.

The private backend gets a new random token on every run, so no setup is needed.

Run from the repository root with the project virtual environment:

    python scripts/prove_clean_rebuild.py

Only a database named exactly floortrack_proof is accepted. Override the
connection (host, port, password) with PROOF_DATABASE_URL.

Exit codes: 0 all checks passed, 1 a step or check failed, 2 target refused.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import traceback
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import IO, Any

import httpx
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
RESULTS_DIR = ROOT / "results"
PROOF_DB_NAME = "floortrack_proof"
DEFAULT_PROOF_URL = (
    "postgresql+psycopg://floortrack:floortrack@localhost:5432/floortrack_proof"
)

# Left unconfirmed on purpose: the "status never confirmed" scenario needs it.
NEVER_CONFIRMED = "P-009"
EXPIRY_ASSET = "P-011"
SINGLE_GATEWAY_ASSET = "P-010"
EXPECTED_ASSET_COUNT = 13

CONFIRM_ACTOR = "proof_script"
CONFIRM_REASON = "clean rebuild proof confirmation"

# Fields that must not move when a scenario is required to change nothing.
STATE_FIELDS = (
    "zone",
    "zone_id",
    "confidence_band",
    "confidence",
    "decision_status",
    "operational_status",
    "status_source",
    "status_actor",
    "status_reason",
    "status_confirmed_at",
    "status_stale_after",
    "last_fusion_at",
)


class CheckFailed(Exception):
    pass


def check(condition: bool, message: str) -> None:
    # Not `assert`: these checks must still run under `python -O`.
    if not condition:
        raise CheckFailed(message)


def check_equal(actual: Any, expected: Any, label: str) -> None:
    check(actual == expected, f"{label}: expected {expected!r}, got {actual!r}")


def say(message: str) -> None:
    # Keep output printable on any Windows console code page.
    print(message.encode("ascii", "replace").decode("ascii"), flush=True)


# --------------------------------------------------------------------------
# Database guard and rebuild
# --------------------------------------------------------------------------


def guarded_proof_url() -> URL:
    raw = os.getenv("PROOF_DATABASE_URL") or DEFAULT_PROOF_URL
    try:
        url = make_url(raw)
    except (ArgumentError, ValueError):
        refuse("PROOF_DATABASE_URL is not a valid database URL.")
    if url.get_backend_name() != "postgresql":
        refuse("PROOF_DATABASE_URL must be a PostgreSQL URL.")
    if url.database != PROOF_DB_NAME:
        refuse(
            f"PROOF_DATABASE_URL targets {url.database!r}; "
            f"only {PROOF_DB_NAME!r} may be reset."
        )
    # A query string such as ?dbname=floortrack would override the name above.
    if url.query:
        refuse("PROOF_DATABASE_URL must not contain query parameters.")
    return url


def refuse(message: str) -> None:
    print(f"REFUSED: {message}", file=sys.stderr)
    raise SystemExit(2)


def reset_database(url: URL) -> str:
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            current = connection.scalar(text("SELECT current_database()"))
            check_equal(current, PROOF_DB_NAME, "connected database")
            connection.execute(text("SET LOCAL lock_timeout = '10s'"))
            connection.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            connection.execute(text("CREATE SCHEMA public"))
        with engine.connect() as connection:
            tables = connection.scalar(
                text(
                    "SELECT count(*) FROM information_schema.tables "
                    "WHERE table_schema = 'public'"
                )
            )
        check_equal(tables, 0, "tables left after reset")
    finally:
        engine.dispose()
    return "public schema dropped and recreated"


def child_environment(url: URL) -> dict[str, str]:
    env = os.environ.copy()
    # Takes priority over backend/.env, which is loaded with override=False.
    env["DATABASE_URL"] = url.render_as_string(hide_password=False)
    env["CONFIRMATION_WINDOW_HOURS"] = "24"
    env["FLOORTRACK_API_TOKEN"] = secrets.token_urlsafe(32)
    env.pop("ALLOW_SEED", None)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    env["NO_PROXY"] = env["no_proxy"] = "127.0.0.1,localhost"
    return env


def run_command(arguments: list[str], cwd: Path, env: dict[str, str]) -> str:
    completed = subprocess.run(
        [sys.executable, *arguments],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )
    output = (completed.stdout + completed.stderr).strip()
    check(
        completed.returncode == 0,
        f"`python {' '.join(arguments)}` exited {completed.returncode}:\n"
        f"{output[-4000:]}",
    )
    return output


def migrate(url: URL, env: dict[str, str]) -> str:
    run_command(["-m", "alembic", "upgrade", "head"], BACKEND_DIR, env)
    heads = ScriptDirectory(str(BACKEND_DIR / "alembic")).get_heads()
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            applied = connection.scalars(
                text("SELECT version_num FROM alembic_version")
            ).all()
    finally:
        engine.dispose()
    check_equal(sorted(applied), sorted(heads), "applied Alembic revision")
    return f"revision {', '.join(applied)}"


# --------------------------------------------------------------------------
# Backend process
# --------------------------------------------------------------------------


class Backend:
    """A backend started by this script, so it cannot be using another database."""

    def __init__(self, env: dict[str, str]) -> None:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self.base_url = f"http://127.0.0.1:{port}"
        handle, name = tempfile.mkstemp(prefix="floortrack-proof-", suffix=".log")
        self.log_path = Path(name)
        # The child writes through its own copy of this handle; reads use the path.
        with os.fdopen(handle, "wb") as log:
            self.process = self._start(port, env, log)

    @staticmethod
    def _start(
        port: int, env: dict[str, str], log: IO[bytes]
    ) -> subprocess.Popen[bytes]:
        return subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
            ],
            cwd=BACKEND_DIR,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )

    def wait_until_healthy(self) -> str:
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise CheckFailed(
                    f"backend exited during startup:\n{self.log_text()[-4000:]}"
                )
            try:
                response = httpx.get(
                    f"{self.base_url}/api/v1/health", timeout=2, trust_env=False
                )
                if response.status_code == 200:
                    return self.base_url
            except httpx.HTTPError:
                pass
            time.sleep(0.25)
        raise CheckFailed(
            f"backend not healthy after 60s:\n{self.log_text()[-4000:]}"
        )

    def log_text(self) -> str:
        return self.log_path.read_bytes().decode("utf-8", "replace")

    def stop(self) -> None:
        if self.process.poll() is None:
            if os.name == "nt":
                # A Windows venv's python.exe runs the interpreter as a child
                # process, so stop the whole process tree.
                subprocess.run(
                    ["taskkill", "/PID", str(self.process.pid), "/T", "/F"],
                    capture_output=True,
                    check=False,
                )
            else:
                self.process.terminate()
            try:
                self.process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=15)

    def remove_log(self) -> None:
        # Windows can keep the file locked briefly after the process has gone.
        # A leftover temporary file must not change the result of the proof.
        for _ in range(40):
            try:
                self.log_path.unlink(missing_ok=True)
                return
            except PermissionError:
                time.sleep(0.25)
        say(f"WARNING: temporary log not removed: {self.log_path}")


# --------------------------------------------------------------------------
# API helpers
# --------------------------------------------------------------------------


class Api:
    def __init__(self, base_url: str, token: str) -> None:
        self.base_url = base_url
        self.client = httpx.Client(
            base_url=base_url,
            timeout=30,
            trust_env=False,
            headers={"Authorization": f"Bearer {token}"},
        )

    def get(self, path: str, **params: str) -> Any:
        response = self.client.get(f"/api/v1{path}", params=params or None)
        return self._body("GET", path, response)

    def post(
        self, path: str, payload: dict[str, Any] | None = None, **params: str
    ) -> Any:
        response = self.client.post(
            f"/api/v1{path}", json=payload, params=params or None
        )
        return self._body("POST", path, response)

    @staticmethod
    def _body(method: str, path: str, response: httpx.Response) -> Any:
        check(
            response.is_success,
            f"{method} /api/v1{path} returned HTTP {response.status_code}: "
            f"{response.text[:500]}",
        )
        return response.json()

    def assets(self) -> dict[str, dict[str, Any]]:
        return {asset["code"]: asset for asset in self.get("/assets")}

    def asset(self, code: str) -> dict[str, Any]:
        return self.get(f"/assets/{self.assets()[code]['id']}")

    def status_history(self, code: str) -> list[dict[str, Any]]:
        return self.get(f"/assets/{self.asset(code)['id']}/status-history")

    def movements(self, code: str) -> list[dict[str, Any]]:
        return self.get(f"/assets/{self.asset(code)['id']}/history")

    def snapshot(self, code: str) -> dict[str, Any]:
        detail = self.asset(code)
        state = {field: detail[field] for field in STATE_FIELDS}
        state["status_history"] = self.status_history(code)
        state["movements"] = self.movements(code)
        return state

    def settled_asset(self, code: str) -> dict[str, Any]:
        """Wait for background fusion to finish before reading the asset."""
        previous: dict[str, Any] | None = None
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            current = self.snapshot(code)
            if current == previous:
                return self.asset(code)
            previous = current
            time.sleep(0.5)
        raise CheckFailed(f"{code} state did not settle within 15s")

    def inventory_row(self, zone_name: str) -> dict[str, Any]:
        rows = [r for r in self.get("/inventory") if r["zone_name"] == zone_name]
        check_equal(len(rows), 1, f"inventory rows for {zone_name}")
        return rows[0]

    def named(self, collection: str, name: str) -> dict[str, Any]:
        topology = self.get("/simulator/topology")
        key = "code" if collection == "assets" else "name"
        for entry in topology[collection]:
            if entry[key] == name:
                return entry
        raise CheckFailed(f"{collection} entry {name!r} not found")


# --------------------------------------------------------------------------
# Seed, token and confirmation checks
# --------------------------------------------------------------------------


def verify_seed(api: Api, url: URL) -> str:
    assets = api.assets()
    check_equal(len(assets), EXPECTED_ASSET_COUNT, "seeded asset count")
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            stored_ids = {
                str(value)
                for value in connection.scalars(text("SELECT id FROM assets"))
            }
    finally:
        engine.dispose()
    check_equal(
        {asset["id"] for asset in assets.values()},
        stored_ids,
        "API asset IDs match the proof database",
    )
    for code, asset in assets.items():
        check_equal(asset["operational_status"], "status_unknown", f"{code} status")
        check_equal(asset["status_confirmed_at"], None, f"{code} confirmed_at")
        check_equal(asset["status_stale_after"], None, f"{code} stale_after")
        check_equal(asset["zone"], None, f"{code} zone")
        check_equal(api.status_history(code), [], f"{code} status history")
    return f"{len(assets)} assets, all status_unknown, none confirmed"


def verify_write_token(api: Api) -> str:
    """Every write route of the running backend refuses a missing or wrong token."""
    response = httpx.get(f"{api.base_url}/openapi.json", timeout=30, trust_env=False)
    check_equal(response.status_code, 200, "OpenAPI document status")
    writes = [
        (method.upper(), path)
        for path, operations in response.json()["paths"].items()
        for method in operations
        if method not in {"get", "head", "options"}
    ]
    required = {
        "/api/v1/events/camera",
        "/api/v1/events/ble",
        "/api/v1/sensors/{sensor_id}/heartbeat",
        "/api/v1/assets/{asset_id}/operational-status",
        "/api/v1/admin/status-sweep",
    }
    check_equal(required - {path for _, path in writes}, set(), "routes not found")
    with httpx.Client(base_url=api.base_url, timeout=30, trust_env=False) as client:
        for method, path in writes:
            url = re.sub(r"\{[^}]+\}", str(uuid.uuid4()), path)
            for label, headers in (
                ("no token", {}),
                ("wrong token", {"Authorization": "Bearer wrong-token"}),
            ):
                refused = client.request(method, url, headers=headers, json={})
                check_equal(refused.status_code, 401, f"{method} {path} with {label}")
    return f"{len(writes)} write routes refused a missing and a wrong token"


def confirm_availability(api: Api) -> str:
    codes = [code for code in sorted(api.assets()) if code != NEVER_CONFIRMED]
    for code in codes:
        asset_id = api.assets()[code]["id"]
        body = api.post(
            f"/assets/{asset_id}/operational-status",
            {
                "status": "available",
                "source": "user",
                "actor": CONFIRM_ACTOR,
                "reason": CONFIRM_REASON,
            },
        )
        check_equal(body["status"], "available", f"{code} response status")
        check(body["confirmed_at"] is not None, f"{code} has no confirmed_at")
        check(body["stale_after"] is not None, f"{code} has no stale_after")

        detail = api.asset(code)
        check_equal(detail["operational_status"], "available", f"{code} status")
        check_equal(detail["status_source"], "user", f"{code} source")
        history = api.status_history(code)
        check_equal(len(history), 1, f"{code} history entries")
        check_equal(history[0]["actor"], CONFIRM_ACTOR, f"{code} history actor")
        check_equal(history[0]["reason"], CONFIRM_REASON, f"{code} history reason")
    check_equal(
        api.asset(NEVER_CONFIRMED)["operational_status"],
        "status_unknown",
        f"{NEVER_CONFIRMED} status",
    )
    return f"{len(codes)} confirmed, {NEVER_CONFIRMED} left unconfirmed"


# --------------------------------------------------------------------------
# Scenarios
# --------------------------------------------------------------------------


def run_simulator(name: str, api: Api, env: dict[str, str]) -> str:
    """Run an existing scenario, which also checks definitions.json expectations."""
    return run_command(
        [
            str(ROOT / "simulators" / "run_scenario.py"),
            "--scenario",
            name,
            "--base-url",
            api.base_url,
        ],
        ROOT,
        env,
    )


def check_availability_untouched(api: Api, code: str) -> None:
    detail = api.asset(code)
    check_equal(detail["operational_status"], "available", f"{code} availability")
    check_equal(detail["status_source"], "user", f"{code} status source")
    check_equal(len(api.status_history(code)), 1, f"{code} history entries")


def scenario_agreement(api: Api, env: dict[str, str]) -> str:
    run_simulator("agreement", api, env)
    asset = api.settled_asset("P-002")
    check_equal(asset["decision_status"], "confirmed", "decision_status")
    check_equal(asset["zone"], "Ward A", "zone")
    check_equal(asset["camera_zone"], "Ward A", "camera_zone")
    check_equal(asset["ble_zone"], "Ward A", "ble_zone")
    check_availability_untouched(api, "P-002")
    return f"P-002 confirmed in Ward A, band {asset['confidence_band']}"


def scenario_conflict(api: Api, env: dict[str, str]) -> str:
    run_simulator("ble_signal_bleeding", api, env)
    asset = api.settled_asset("P-004")
    check_equal(asset["decision_status"], "sensor_disagreement", "decision_status")
    check_equal(asset["camera_zone"], "Ward A", "camera_zone")
    check_equal(asset["ble_zone"], "Ward B", "ble_zone")
    check(asset["zone"] != "Ward B", "conflicting BLE zone must not be adopted")
    check(
        asset["confidence_band"] in {"high", "medium", "low", "stale"},
        f"conflict must keep a computed band, got {asset['confidence_band']!r}",
    )
    alerts = [
        alert
        for alert in api.get("/alerts", status="open")
        if alert.get("alert_type") == "sensor_disagreement"
    ]
    check(len(alerts) >= 1, "no open sensor_disagreement alert")
    check_availability_untouched(api, "P-004")
    return f"P-004 sensor_disagreement, band {asset['confidence_band']}"


def scenario_tag_failure(api: Api, env: dict[str, str]) -> str:
    run_simulator("ble_tag_failure", api, env)
    asset = api.settled_asset("P-005")
    check_equal(asset["decision_status"], "confirmed", "decision_status")
    check_equal(asset["zone"], "Ward A", "zone")
    check_equal(asset["camera_zone"], "Ward A", "camera_zone")
    check_equal(asset["ble_zone"], None, "ble_zone")
    check(asset["confidence_band"] != "high", "camera-only decision cannot be high")
    check_availability_untouched(api, "P-005")
    return f"P-005 camera-only in Ward A, band {asset['confidence_band']}"


def scenario_camera_silent(api: Api, env: dict[str, str]) -> str:
    before = api.snapshot("P-008")
    run_simulator("camera_silent", api, env)
    check_equal(api.snapshot("P-008"), before, "P-008 state after silence")
    check_availability_untouched(api, "P-008")
    return "P-008 unchanged"


def scenario_unknown_asset(api: Api, env: dict[str, str]) -> str:
    def all_state() -> dict[str, Any]:
        return {
            code: {field: asset[field] for field in STATE_FIELDS}
            for code, asset in api.assets().items()
        }

    before = all_state()
    run_simulator("unknown_asset", api, env)
    check_equal(all_state(), before, "asset state after unknown detection")
    return "detection recorded as unknown; no asset created or changed"


def scenario_never_confirmed(api: Api, env: dict[str, str]) -> str:
    run_simulator("status_never_confirmed", api, env)
    asset = api.settled_asset(NEVER_CONFIRMED)
    check_equal(asset["zone"], "Ward A", "zone")
    check_equal(asset["operational_status"], "status_unknown", "availability")
    check_equal(asset["status_confirmed_at"], None, "confirmed_at")
    check_equal(api.status_history(NEVER_CONFIRMED), [], "status history")
    in_ward = [a for a in api.assets().values() if a["zone"] == "Ward A"]
    usable = sum(a["operational_status"] == "available" for a in in_ward)
    row = api.inventory_row("Ward A")
    check_equal(row["usable_count"], usable, "Ward A usable count")
    check(usable < len(in_ward), "unconfirmed asset was counted as usable")
    check(row["status_unknown_count"] >= 1, "unconfirmed asset not reported")
    return f"{NEVER_CONFIRMED} located but not usable (Ward A usable {usable})"


def scenario_status_expiry(api: Api, env: dict[str, str]) -> str:
    asset = api.named("assets", EXPIRY_ASSET)
    api.post(
        "/events/camera",
        {
            "camera_id": api.named("cameras", "CAM-1")["id"],
            "event_id": f"proof-expiry-{uuid.uuid4()}",
            "timestamp": datetime.now(UTC).isoformat(),
            "detections": [
                {
                    "asset_identifier": asset["tags"][0],
                    "confidence": 0.9,
                    "zone_id": api.named("zones", "Ward A")["id"],
                }
            ],
        },
        trigger_fusion="true",
    )
    before = api.asset(EXPIRY_ASSET)
    check_equal(before["zone"], "Ward A", "zone before expiry")
    check_equal(before["operational_status"], "available", "status before expiry")
    usable_before = api.inventory_row("Ward A")["usable_count"]

    # The admin endpoint backdates this asset's window, then runs the real sweep.
    swept = api.post("/admin/status-sweep", {"asset_id": asset["id"]})
    check_equal(swept["expired_count"], 1, "expired_count")

    after = api.asset(EXPIRY_ASSET)
    check_equal(after["operational_status"], "status_unknown", "status after expiry")
    check_equal(after["status_confirmed_at"], None, "confirmed_at after expiry")
    check_equal(after["status_stale_after"], None, "stale_after after expiry")
    for field in ("zone", "confidence_band", "decision_status", "last_fusion_at"):
        check_equal(after[field], before[field], f"{field} after expiry")
    check_equal(
        api.inventory_row("Ward A")["usable_count"],
        usable_before - 1,
        "Ward A usable count after expiry",
    )
    history = api.status_history(EXPIRY_ASSET)
    check_equal(len(history), 2, "history entries after expiry")
    expiry = [h for h in history if h["status"] == "status_unknown"]
    check_equal(len(expiry), 1, "expiry history entries")
    check_equal(expiry[0]["source"], "workflow_adapter", "expiry source")
    check_equal(expiry[0]["adapter_name"], "status-expiry-sweep", "adapter")

    again = api.post("/admin/status-sweep")
    check_equal(again["expired_count"], 0, "second sweep expired_count")
    check_equal(len(api.status_history(EXPIRY_ASSET)), 2, "history after re-sweep")
    return f"{EXPIRY_ASSET} expired once; location kept; usable count -1"


def scenario_single_gateway(api: Api, env: dict[str, str]) -> str:
    asset = api.named("assets", SINGLE_GATEWAY_ASSET)
    before = api.snapshot(SINGLE_GATEWAY_ASSET)
    check_equal(before["zone"], None, "zone before")
    timestamp = datetime.now(UTC).isoformat()
    event_id = f"proof-single-gateway-{uuid.uuid4()}"
    body = api.post(
        "/events/ble",
        {
            "tag_id": asset["tags"][0],
            "event_id": event_id,
            "timestamp": timestamp,
            "readings": [
                {
                    "gateway_id": api.named("gateways", "GW-1")["id"],
                    "rssi": -45,
                    "timestamp": timestamp,
                }
            ],
        },
        trigger_fusion="true",
    )
    result = body["fusion_results"][0]
    check_equal(result.get("status"), "camera_silent", "fusion status")
    check_equal(result.get("state_changed"), False, "state_changed")
    check_equal(result.get("gateway_count"), 1, "gateway_count")
    check_equal(result.get("zone_id"), None, "estimated zone")
    stored = api.get(f"/events/{event_id}")
    check_equal(stored["asset_id"], asset["id"], "stored evidence asset")
    check_equal(api.snapshot(SINGLE_GATEWAY_ASSET), before, "state after batch")
    check_availability_untouched(api, SINGLE_GATEWAY_ASSET)
    return "evidence stored; no position estimate and no state change"


SCENARIOS: tuple[tuple[str, Callable[[Api, dict[str, str]], str]], ...] = (
    ("agreement", scenario_agreement),
    ("conflict", scenario_conflict),
    ("tag failure (camera-only)", scenario_tag_failure),
    ("camera silent", scenario_camera_silent),
    ("unknown asset", scenario_unknown_asset),
    ("status never confirmed", scenario_never_confirmed),
    ("status expiry", scenario_status_expiry),
    ("single gateway", scenario_single_gateway),
)


# --------------------------------------------------------------------------
# Run and record
# --------------------------------------------------------------------------


def git_output(*arguments: str) -> str | None:
    try:
        completed = subprocess.run(
            ["git", *arguments], cwd=ROOT, capture_output=True, text=True, timeout=30
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return completed.stdout.strip() if completed.returncode == 0 else None


class Recorder:
    def __init__(self) -> None:
        self.steps: list[dict[str, str]] = []

    def run(self, name: str, action: Callable[[], str]) -> bool:
        try:
            detail = action()
        except Exception as error:
            step = {"step": name, "status": "FAIL", "detail": str(error)}
            if not isinstance(error, CheckFailed):
                step["detail"] = f"{type(error).__name__}: {error}"[:2000]
                step["traceback"] = traceback.format_exc()[-4000:]
            self.steps.append(step)
            say(f"FAIL  {name}: {step['detail']}")
            return False
        self.steps.append({"step": name, "status": "PASS", "detail": detail})
        say(f"PASS  {name}: {detail}")
        return True


def main() -> int:
    url = guarded_proof_url()
    env = child_environment(url)
    started = datetime.now(UTC)
    commit = git_output("rev-parse", "--short", "HEAD") or "unknown"
    changes = git_output("status", "--porcelain", "--", ".", ":(exclude)results")
    say(f"Target: {url.render_as_string(hide_password=True)}")
    say(f"Commit: {commit}{' (uncommitted changes present)' if changes else ''}")

    recorder = Recorder()
    backend: Backend | None = None
    api: Api | None = None
    passed_scenarios = 0
    backend_log = ""

    try:
        setup_ok = recorder.run(
            "reset database", lambda: reset_database(url)
        ) and recorder.run("migrate", lambda: migrate(url, env))
        setup_ok = setup_ok and recorder.run(
            "seed",
            lambda: run_command(
                [str(BACKEND_DIR / "scripts" / "seed.py")], ROOT, env
            ),
        )

        def start_backend() -> str:
            nonlocal backend, api
            backend = Backend(env)
            api = Api(backend.wait_until_healthy(), env["FLOORTRACK_API_TOKEN"])
            return f"healthy at {api.base_url}"

        setup_ok = (
            setup_ok
            and recorder.run("start backend", start_backend)
            and recorder.run("verify seed", lambda: verify_seed(api, url))
            and recorder.run("write token", lambda: verify_write_token(api))
            and recorder.run(
                "confirm availability", lambda: confirm_availability(api)
            )
        )

        if setup_ok:
            for name, scenario in SCENARIOS:
                passed_scenarios += recorder.run(
                    f"scenario: {name}", lambda: scenario(api, env)
                )

            def verify_backend_log() -> str:
                check(backend.process.poll() is None, "backend stopped unexpectedly")
                log = backend.log_text()
                # Without request lines, background task errors would go unseen.
                check(
                    '"GET /api/v1/' in log,
                    "backend request logging is off, so background errors "
                    "cannot be checked",
                )
                check(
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

    passed = (
        passed_scenarios == len(SCENARIOS)
        and bool(recorder.steps)
        and all(step["status"] == "PASS" for step in recorder.steps)
    )
    record = {
        "result": "PASS" if passed else "FAIL",
        "started_at": started.isoformat(),
        "finished_at": datetime.now(UTC).isoformat(),
        "commit": commit,
        "uncommitted_changes": None if changes is None else bool(changes),
        "database": PROOF_DB_NAME,
        "scenarios_passed": passed_scenarios,
        "scenarios_total": len(SCENARIOS),
        "steps": recorder.steps,
    }
    if not passed:
        record["backend_log"] = backend_log[-20000:]
    RESULTS_DIR.mkdir(exist_ok=True)
    path = RESULTS_DIR / f"proof_{started.strftime('%Y%m%dT%H%M%SZ')}_{commit}.json"
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    say(
        f"\nRESULT: {record['result']} "
        f"({passed_scenarios}/{len(SCENARIOS)} scenarios)"
    )
    say(f"Record: {path.relative_to(ROOT)}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
