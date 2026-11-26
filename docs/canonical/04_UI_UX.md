# UI/UX Contract — FloorTrack AI

**Revision:** 2.0 · **Date:** 2026-10-08

## Main screens

1. **Map:** one-floor SVG map, search, zone filters, asset markers and coverage indicators.
2. **Asset detail:** asset code/type, zone, confidence band, freshness, decision status, evidence summary, operational status, status source, actor/adapter, reason and confirmation time.
3. **Inventory:** usable counts by zone/type, PAR comparison, surplus/deficit and recommended transfer drafts.
4. **Forecast:** horizon, demand, usable inventory, shortfall units, indicator band, assumptions and calibration flag.
5. **Sensor health:** heartbeat status, last heartbeat, last detection, timeout and coverage. These are separate values.
6. **Audit/history:** location decisions, status changes and alert actions.

## Mandatory presentation rules

- Show `sensor_disagreement` before any confidence-band styling.
- Show `status_unknown` distinctly from `available`.
- Never display confidence or shortage indicator as a percentage likelihood.
- Never show a location without its band and freshness.
- Never show availability without source and confirmation time.
- Do not label an asset missing because an event is absent or a sensor is offline.
- Use `surplus`, `deficit`, `imbalance` and `recommended transfer`; do not use accusatory staff language.
- Do not identify individual staff in inventory or analytics views.

## Accessibility and failure states

Every marker needs a text alternative. Color cannot be the only status signal. Empty, stale, conflicting, unknown-asset, reduced-coverage, API-error and offline states must have explicit copy; none may silently fall back to a normal success state.
