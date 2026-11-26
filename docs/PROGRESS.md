# FloorTrack AI — Execution Progress

Checkpoint commit before audit fixes: `a243626`

## Completed Steps

- **Pre-edit Verification**:
  - Verified PostgreSQL connectivity for `floortrack`, `floortrack_test`, and `floortrack_proof` as user `floortrack`.
  - Verified `conftest.py` test database guard refuses non-`floortrack_test` databases (exit code 4).
  - Verified `confidence.py` matches `docs/canonical/02_TRD.md` §3 (`0.35 * ble_quality + 0.30 * camera_confidence + 0.15 * identity_confidence + 0.10 * temporal_alignment + 0.10 * zone_consistency - conflict_penalty - stale_penalty`) with `freshness` included in `confidence_breakdown` metadata as specified in TRD §3 and `docs/THRESHOLDS.md`.
  - Verified OpenAPI parity: 29 unique path strings / 30 `(method, path)` operations match between live FastAPI and `docs/openapi.json`.
- **Gate A1 (Config, `.env`, DB init, repo hygiene)**:
  - Updated `backend/.env` (untracked) to PostgreSQL URLs.
  - Updated `backend/app/config.py` to load `backend/.env` with `override=False`.
  - Fixed `initialize_database()` in `backend/app/database.py` to resolve `backend/alembic.ini` (`parents[1]`) and `script_location`.
  - Updated stale known-gaps wording in `docs/canonical/08_GLOSSARY_AND_OPEN_GAPS.md`.
- **Gate A2 (Migration `0002`, models, seed, reset_demo)**:
  - Added `backend/alembic/versions/0002_status_confirmed_at_and_constraints.py` removing `server_default` from `assets.status_confirmed_at`, clearing `status_confirmed_at` on `status_unknown` rows, and updating `validate_asset_status_provenance()` to permit `status_unknown` rows with `status_confirmed_at IS NULL`.
  - Updated `backend/app/models.py` (`status_confirmed_at` nullable without default, `unique=True` on `Asset.code` and `Tag.tag_value`, removed `sqlite_where`, added `AlertAction` and `ForecastSnapshot`).
  - Updated `backend/scripts/seed.py` (`status_confirmed_at=None`, `status_stale_after=None`) and rewrote `backend/scripts/reset_demo.py` for PostgreSQL with mandatory `--confirm` flag and `floortrack_test` refusal guard.
  - Added `test_unconfirmed_status_unknown_asset_has_null_confirmed_at` in `backend/tests/test_provenance.py`.
