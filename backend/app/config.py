import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    DATABASE_URL = "postgresql+psycopg://floortrack:floortrack@localhost:5432/floortrack"
CONFIRMATION_WINDOW_HOURS = float(os.getenv("CONFIRMATION_WINDOW_HOURS", "24"))

if CONFIRMATION_WINDOW_HOURS <= 0:
    raise ValueError("CONFIRMATION_WINDOW_HOURS must be greater than zero")

CONFIRMATION_WINDOW = timedelta(hours=CONFIRMATION_WINDOW_HOURS)

STATUS_SWEEP_INTERVAL_SECONDS = float(os.getenv("STATUS_SWEEP_INTERVAL_SECONDS", "60"))

if not STATUS_SWEEP_INTERVAL_SECONDS > 0:
    raise ValueError("STATUS_SWEEP_INTERVAL_SECONDS must be greater than zero")

# Prototype-level shared token. Empty means that no change is accepted.
API_TOKEN = os.getenv("FLOORTRACK_API_TOKEN", "").strip()

if not all("!" <= character <= "~" for character in API_TOKEN):
    raise ValueError(
        "FLOORTRACK_API_TOKEN may contain only visible ASCII characters, no spaces"
    )
