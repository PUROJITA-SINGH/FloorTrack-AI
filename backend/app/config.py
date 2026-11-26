import os
from datetime import timedelta

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    DATABASE_URL = "postgresql+psycopg://floortrack:floortrack@localhost:5432/floortrack"
CONFIRMATION_WINDOW_HOURS = float(os.getenv("CONFIRMATION_WINDOW_HOURS", "24"))

if CONFIRMATION_WINDOW_HOURS <= 0:
    raise ValueError("CONFIRMATION_WINDOW_HOURS must be greater than zero")

CONFIRMATION_WINDOW = timedelta(hours=CONFIRMATION_WINDOW_HOURS)
