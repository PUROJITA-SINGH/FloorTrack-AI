"""Gate C6: the simulators and the confirmation script send the shared token."""

from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app import config
from app.database import SessionLocal
from app.main import app
from app.models import CameraEvent, SensorHeartbeat
from scripts import confirm_assets
from scripts.seed import seed_database
from simulators import common
from simulators.heartbeat import simulator as heartbeat_simulator
from simulators.run_scenario import run_scenario

BASE_URL = "http://testserver"


@pytest.fixture(autouse=True)
def real_app_behind_the_clients(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Send each client's own headers, and nothing else, to the application."""
    seed_database()
    # A developer's backend/.env must not supply a token to these tests.
    monkeypatch.setattr(common, "ENV_FILE", tmp_path / ".env")
    monkeypatch.setattr(confirm_assets, "ENV_FILE", tmp_path / ".env")

    def client(*, timeout: float, headers: dict[str, str] | None = None):
        test_client = TestClient(app)
        del test_client.headers["Authorization"]
        test_client.headers.update(headers or {})
        return test_client

    monkeypatch.setattr(httpx, "Client", client)


def _count(model: type) -> int:
    with SessionLocal() as session:
        return session.scalar(select(func.count()).select_from(model))


def _heartbeat_once(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        heartbeat_simulator,
        "load_scenario",
        lambda _component, _name: {
            "sensor_type": "camera",
            "sensor_name": "CAM-1",
            "interval_seconds": 1,
            "duration_seconds": 0.001,
        },
    )
    heartbeat_simulator.run("one-heartbeat", base_url=BASE_URL)


def test_scenario_runs_with_the_token() -> None:
    run_scenario("agreement", base_url=BASE_URL)

    assert _count(CameraEvent) == 1


def test_heartbeat_simulator_runs_with_the_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _heartbeat_once(monkeypatch)

    assert _count(SensorHeartbeat) == 1


@pytest.mark.parametrize("token", ["", "wrong-token"])
def test_scenario_without_the_right_token_says_what_to_set(
    monkeypatch: pytest.MonkeyPatch, token: str
) -> None:
    monkeypatch.setenv("FLOORTRACK_API_TOKEN", token)

    with pytest.raises(RuntimeError, match="HTTP 401.*FLOORTRACK_API_TOKEN"):
        run_scenario("agreement", base_url=BASE_URL)

    assert _count(CameraEvent) == 0


def test_token_can_come_from_the_backend_env_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    common.ENV_FILE.write_text(
        f"FLOORTRACK_API_TOKEN={config.API_TOKEN}\n", encoding="utf-8"
    )
    monkeypatch.delenv("FLOORTRACK_API_TOKEN")

    run_scenario("agreement", base_url=BASE_URL)

    assert _count(CameraEvent) == 1


def test_environment_token_wins_over_the_env_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    common.ENV_FILE.write_text("FLOORTRACK_API_TOKEN=from-file\n", encoding="utf-8")
    monkeypatch.setenv("FLOORTRACK_API_TOKEN", "from-environment")

    assert common.auth_headers() == {"Authorization": "Bearer from-environment"}


def test_confirmation_script_sends_the_token() -> None:
    assert confirm_assets.main() == 0


def test_confirmation_script_fails_without_the_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FLOORTRACK_API_TOKEN", "")

    assert confirm_assets.main() == 1
