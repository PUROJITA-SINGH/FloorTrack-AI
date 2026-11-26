"""Reset demo PostgreSQL database script.

Resets the configured PostgreSQL database via Alembic downgrade/upgrade and
re-seeds clean demo data. Refuses to run without --confirm and refuses to
target floortrack_test.

Usage:
    python backend/scripts/reset_demo.py --confirm
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.config import DATABASE_URL
from app.database import engine
from scripts.seed import seed_database


def reset_demo(*, confirm: bool) -> None:
    if not confirm:
        raise SystemExit(
            "Refusing to reset database without --confirm flag."
        )

    target = make_url(DATABASE_URL)
    if target.database == "floortrack_test":
        raise SystemExit(
            "Refusing to run reset_demo.py against floortrack_test."
        )

    engine.dispose()
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.downgrade(alembic_cfg, "base")
    command.upgrade(alembic_cfg, "head")
    os.environ["ALLOW_SEED"] = "1"
    seed_database(reset=False)
    print(f"Database {target.database!r} successfully reset to clean seeded state.")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Reset FloorTrack PostgreSQL demo database and re-seed initial data."
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Required confirmation flag to drop and recreate schema.",
    )
    args = parser.parse_args()
    reset_demo(confirm=args.confirm)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
