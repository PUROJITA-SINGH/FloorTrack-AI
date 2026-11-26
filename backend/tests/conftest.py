import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
import pytest
from sqlalchemy.exc import ArgumentError
from sqlalchemy.engine import make_url

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://floortrack:floortrack@localhost:5432/floortrack_test",
)
try:
    test_database = make_url(TEST_DATABASE_URL)
except (ArgumentError, TypeError, ValueError) as error:
    pytest.exit(f"Invalid TEST_DATABASE_URL: {error}", returncode=pytest.ExitCode.USAGE_ERROR)

if test_database.get_backend_name() != "postgresql" or test_database.database != "floortrack_test":
    pytest.exit(
        "Refusing to run tests: TEST_DATABASE_URL must target the PostgreSQL database "
        f"'floortrack_test' (got {test_database.database!r}).",
        returncode=pytest.ExitCode.USAGE_ERROR,
    )

os.environ["DATABASE_URL"] = TEST_DATABASE_URL

from alembic import command
from alembic.config import Config

from app.database import engine


@pytest.fixture(autouse=True)
def fresh_postgresql_schema():
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
    import app.config

    app.config.DATABASE_URL = TEST_DATABASE_URL
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP SCHEMA public CASCADE")
        connection.exec_driver_sql("CREATE SCHEMA public")
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(config, "head")
    yield
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP SCHEMA public CASCADE")
        connection.exec_driver_sql("CREATE SCHEMA public")
