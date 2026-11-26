# Glossary, Open Decisions and Known Gaps

**Revision:** 2.0 · **Date:** 2026-10-08

## Glossary

- **Zone:** operational map area; the highest-resolution MVP location output.
- **Location:** sensor-derived zone estimate with score, band, freshness and evidence.
- **Availability/operational status:** human- or adapter-confirmed usability state; never inferred from location.
- **Confidence score:** uncalibrated weighted evidence score, not a probability.
- **Confidence band:** `high`, `medium`, `low` or `stale` classification of the score.
- **Decision status:** operational interpretation, including `sensor_disagreement`; it can override UI treatment without deleting the band.
- **Coverage:** information about sensor observations and liveness; not evidence that an asset is absent.
- **Usable inventory:** assets in explicitly usable statuses and within the confirmation window.

## Resolved open decisions

- Usable statuses: only `available`, within its confirmation window.
- Manual `missing`: not permitted in the MVP; this is a known limit.
- Concurrent status updates: last-write-wins, with every successful write retained in history.
- Authentication: shared token, prototype-level.
- Retention: periods are documented only; no deletion job is implemented.
- Forecast demand: seeded demand events, with no cancellation handling.
- Live updates: polling; WebSocket is optional.
- Confidence: use weights `0.35/0.30/0.15/0.10/0.10`; band cut-offs are `0.80/0.55/0.30`; single-modality cannot be `high`.

## Known gaps

- Repository implementation is not yet present.
- No measured validation results exist.
- PostgreSQL DDL and provenance trigger require live verification.
- Research source verification is incomplete.
- DOCX copies in the parent folder may be stale.
- Parent `Documentation.md` has encoding corruption.
- Security, authentication, rate limiting, webhook verification, backups, observability and deployment recovery require an explicit prototype policy.
