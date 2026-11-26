# UI/UX Design Document — FloorTrack AI

**Project:** FloorTrack AI  
**Category:** Software-only hospital asset intelligence prototype  
**Version:** 1.2  
**Date:** 2026-09-05  
**Revised:** 2026-10-06  
**Prepared for:** Product, engineering, design and implementation teams  

> Scope principle: Build the intelligence layer for real. Simulate the physical sensors honestly. Do not simulate software decision-making.

> **Canonical contract.** Confidence bands (§6.2), the shortage risk indicator and its bands (§4.3), and the location/availability split (§4.1) come from [[02_TRD]] §4.5.3, §4.8.2 and §4.6.1. Every number in this document's examples is computed from those formulas; the arithmetic is shown so a reviewer can check it.

---

## 1. Design Objective

The interface must convert complex multi-sensor evidence into fast, trustworthy operational decisions. Nurses should not need to understand BLE signal physics or camera confidence models. They should see where to go, how fresh the information is, and whether the system is confident enough to trust.

The interface also has a second, less visible job: **it must not create false certainty, and it must not become a staff-monitoring surface.** Two rules follow from that and shape everything below.

- **A number the system computed from sensors is a score, not a probability.** Nothing in the UI may render a sensor-derived value as "X% likely", because it is not one. See §6.2.
- **Where it is and whether it is usable are two different questions.** The UI never implies that a confidently located asset is an available one. See §4.1.

## 2. UX Principles

1. **Search first:** The nurse workflow starts with a single search box, not analytics.
2. **Confidence is visible:** Every location result shows freshness, confidence and evidence source.
3. **Uncertainty is honest:** Conflicts are flagged clearly instead of hidden. A score is labelled a score.
4. **Location is not availability:** Availability is shown separately, with its source, and is never implied by a location.
5. **Neutral operational language:** Use “deficit”, “surplus”, “imbalance” and “recommended transfer”; avoid blaming words.
6. **One-click action:** Alerts should provide accept, dismiss and complete actions.
7. **Role-specific simplicity:** Each persona sees only the workflows they need.
8. **No raw video review:** The product displays metadata and evidence, not patient-area video.
9. **No individual attribution:** Nothing in any view identifies who moved an asset. See ST-2 in [[02_TRD]] §7.2.

## 3. Information Architecture

```text
FloorTrack AI
├── Nurse Map
│   ├── Asset Search
│   ├── Floor Map
│   └── Asset Detail Drawer
├── Supervisor Inventory
│   ├── PAR Status
│   ├── Imbalance View
│   ├── Redistribution Suggestions
│   └── Alert Actions
├── Predictive Shortage
│   ├── 18h / 24h / 48h Risk
│   ├── Demand Factors
│   └── Recommended Preparation
├── Biomedical Maintenance
│   ├── Maintenance Due Assets
│   ├── Location History
│   └── Work Order Dispatch
└── Admin & Data Health
    ├── Sensor Health
    ├── Unresolved Events
    ├── Simulator Control
    └── Audit Log
```

## 4. Primary Screens

### 4.1 Nurse Map Screen

Purpose: help a nurse find the nearest usable asset immediately.

Core elements:

- Global search bar: asset ID, tag ID, type, zone or status.
- Quick filters: Available, In Use, Cleaning, Maintenance, Low Confidence.
- SVG floor map with zones and asset markers.
- Results list sorted by availability, distance and confidence.
- Asset detail drawer.

Key fields in detail drawer:

| Field | Example |
|---|---|
| Asset name | Infusion Pump P-042 |
| Location — where it was last seen | Ward 4A, Equipment Bay |
| Location confidence | High · score 0.92 |
| Last evidence | 42 seconds ago |
| Evidence | BLE + Camera agree |
| **Availability** — whether it can be used | Available |
| Availability source | Confirmed by Ward 4A supervisor, 6 minutes ago |
| Battery/tag health | Good |
| Recommended action | Go to Ward 4A Equipment Bay |

**The two blocks are visually and structurally separate, on purpose.** "Location" is sensor-derived and carries confidence and freshness. "Availability" is human- or workflow-confirmed and carries its source and timestamp. They have separate icons, separate labels and separate empty states.

Specific rules this prevents:

- A stale, disagreeing or absent location never greys out the availability field, and a high-confidence location never fills it in. An asset located with high confidence and `status_unknown` availability reads as "Location: Ward 4A, High, 20 seconds ago · Availability: not confirmed — ask the ward", not as "Available in Ward 4A".
- When availability was not set by a person (`operational_status_source = 'workflow_adapter'`), the drawer says which adapter set it, when, and with what reason. A supervisor making a redistribution decision needs the difference between "confirmed by the ward" and "reported by the cleaning system an hour ago".
- **Camera silence is never shown as a problem with the asset.** If the asset was last seen by camera 20 minutes ago and the camera has been healthy since, that is not an alert. Non-detection is a coverage fact, not an asset fact; see [[02_TRD]] §4.5.1. The UI has no "missing", "not seen" or "unaccounted for" state derived from camera absence, because such a state would invite exactly the staff-surveillance reading ST-2 prohibits.
- Availability actions are opt-in per field. A nurse looking for a pump can set "returning to store" on the asset they are carrying, but the UI never bulk-edits availability from a list selection, because a bulk action is impossible to review.

### 4.2 Supervisor Inventory Screen

Purpose: show inventory safety by ward and asset type.

Widgets:

- Facility inventory summary cards.
- Ward/type PAR table.
- Deficit and surplus heatmap.
- Alert queue.
- Redistribution recommendations.

PAR table columns:

| Zone | Asset type | Usable | PAR | Difference | Risk | Action |
|---|---|---:|---:|---:|---|---|
| Ward 4A | Infusion pump | 7 | 10 | -3 | High | Request 3 from Storage S2 |
| Ward 3B | Wheelchair | 8 | 5 | +3 | Surplus | Offer 2 to Ward 4A |

### 4.3 Predictive Shortage Screen

Purpose: explain upcoming demand and risk.

Components:

- Time window selector: 18h, 24h, 48h.
- Risk cards by zone and asset type.
- Demand factor breakdown: baseline usage, admissions, procedures, current unavailable assets.
- Recommendation card.
- A visible line stating the input provenance: all demand inputs simulated, or from a named hospital feed.

**Lead with units, not the ratio.** The number a supervisor acts on is "how many pumps short". The normalised indicator is secondary, and it must never be the headline, because a headline "31%" reads as a probability and it is not one.

Example explanation, with the arithmetic from [[02_TRD]] §4.8.3:

> Ward 4A is projected to be short **4 infusion pumps** over the next 24 hours. Expected demand is 13 pumps, projected usable supply is 9, and 2 pumps are due for cleaning or maintenance inside the window. Shortage-risk indicator: 31% of demand (moderate). Demand inputs are simulated.

The indicator is `(13 − 9) / 13 = 0.3077`, so it is 31%, not the 72% an earlier draft of this document showed. The earlier figure did not follow from any formula in the specification, which is exactly the class of error this product exists to avoid.

### 4.4 Biomedical Maintenance Screen

Purpose: help maintenance teams locate and retrieve assets.

Components:

- Maintenance due list.
- Current known location and confidence.
- Last movement timeline.
- Work order status.
- “Send to CMMS” button.

### 4.5 Admin/Data Health Screen

Purpose: make the software-only demo and future production operations inspectable.

Components:

- Device liveness table, one row per camera and gateway, showing **two separate timestamps**: last heartbeat and last asset detection. The column headers must say which is which — a single "last seen" column is exactly the ambiguity [[02_TRD]] §4.9 removes.
- Liveness status (`active` / `degraded` / `offline`) derived from the heartbeat, shown next to the heartbeat time, never next to the detection time.
- Event volume chart.
- Unresolved identity queue.
- Sensor disagreement list.
- Simulator run controls.
- Audit log.

The column pairing is deliberate. A device reading `active · heartbeat 30s ago · last detection 6h ago` is healthy and idle, and the screen has to make that readable at a glance without anyone having to know the rule.

## 5. Navigation Model

- Left sidebar for role sections.
- Top global search remains available on all screens.
- Persistent status indicator: API connected, simulator running, active alerts.
- Breadcrumbs for deep pages such as Asset Detail and Alert Detail.

## 6. Visual Design System

### 6.1 Color Tokens

| Token | Use | Suggested color |
|---|---|---|
| Primary | Main actions, selected zone | #2563EB blue |
| Success | Available/high confidence | #16A34A green |
| Warning | Medium confidence/PAR warning | #F59E0B amber |
| Danger | High shortage/critical alert | #DC2626 red |
| Neutral | Text and borders | #334155 slate |
| Background | App background | #F8FAFC light slate |
| Map zone | Floor plan surfaces | #E2E8F0 |

### 6.2 Confidence and risk indicators

Confidence bands are defined in [[02_TRD]] §4.5.3 and are not re-invented here.

Confidence bands, verbatim from [[02_TRD]] §4.5.3 — not restated here with different cut-offs:

| `confidence_band` | Score range | `decision_status` | Visual |
|---|---|---|---|
| high | 0.80–1.00 | `high_confidence` | Green marker, solid outline. |
| medium | 0.55–0.79 | `medium_confidence` | Amber marker, dotted outline. |
| low | 0.30–0.54 | `low_confidence` | Orange marker, warning icon. |
| stale | < 0.30 | `stale` | Grey marker, clock icon. |

Two clarifications, because this table used to say "Unknown < 0.30" as a fifth band and list "Conflict" alongside the score ranges, which implied conflict was a band. It is not:

- **There is no `unknown` band.** A score below 0.30 is `stale`. An asset with *no* fusion decision at all has no band, because there is no row to read — that state is "no current location", not a fifth colour.
- **`sensor_disagreement` is not a band.** It is `decision_status`, which overrides the band on the precedence rule in [[02_TRD]] §4.5.2. It renders as a purple/red split marker with a "Verify" label, at *any* score, including a high one. An asset can be confidently localised by two agreeing sensors and still be contradicted by a third.

The second case is the reason conflict cannot be expressed as a colour on the same axis. The band answers "how good is this evidence"; the conflict answers "does the evidence contradict itself". A single marker can only show one of them, so the UI shows the split marker and keeps the band's colour on the underlying pin rather than overwriting it.

Shortage risk bands are defined in [[02_TRD]] §4.8.2:

| Indicator | Severity | Colour |
|---|---|---|
| 0.00–0.24 | low | Green |
| 0.25–0.49 | moderate | Amber |
| 0.50–0.74 | high | Orange |
| 0.75–1.00 | critical | Red |

**Rendering rule: show the band word, not the number, wherever a percentage could be misread as a likelihood.** `High` reads as a judgement; `92%` reads as a probability. The raw score is shown only in the evidence panel, where it is labelled "confidence score (uncalibrated)" and sits next to its components. The same rule applies to the shortage indicator, which is labelled "shortage-risk indicator, not a probability".

This is a small design decision with a large honesty payoff. Every other numeric claim in a clinical tool is a probability someone can act on: a lab value, a risk score, a countdown. A location confidence that looks like one will eventually be read as one.

### 6.3 Typography

- Page title: 28–32 px, semibold.
- Section header: 18–22 px, semibold.
- Body: 14–16 px.
- Metadata/timestamps: 12–13 px.
- Use high contrast for clinical environments.

## 7. Wireframes

### 7.1 Nurse Map Wireframe

```text
┌────────────────────────────────────────────────────────────────────┐
│ FloorTrack AI                    Search: [ IV pump or P-042     ]  │
├───────────────┬───────────────────────────────────┬────────────────┤
│ Nurse Map     │                                   │ Results        │
│ Inventory     │          SVG FLOOR MAP            │ ┌────────────┐ │
│ Predict       │                                   │ │ P-042 High │ │
│ Maintenance   │  [Ward 4A]  ● P-042               │ │ Available  │ │
│ Admin         │                                   │ └────────────┘ │
│               │  [Storage S2]  ● W-019            │ ┌────────────┐ │
│               │                                   │ │ P-018 Med  │ │
│               │                                   │ │ In use     │ │
│               │                                   │ └────────────┘ │
├───────────────┴───────────────────────────────────┴────────────────┤
│ Detail: Infusion Pump P-042                                        │
│   Location    Ward 4A · High · 42s ago · BLE + Camera agree         │
│   Available   Confirmed by Ward 4A supervisor, 6m ago               │
└────────────────────────────────────────────────────────────────────┘
```

Note the result cards: band word first (`High`, not `92%`), then availability as a separate line. Location does not appear on the result card at all, because the map carries it.

### 7.2 Supervisor Inventory Wireframe

```text
┌────────────────────────────────────────────────────────────────────┐
│ Inventory Safety                                                   │
├──────────────────┬──────────────────┬──────────────────────────────┤
│ Total Assets 512 │ Active Alerts 3  │ High Risk Zones 2            │
├──────────────────┴──────────────────┴──────────────────────────────┤
│ PAR Status Table                                                    │
│ Zone      Type             Usable  PAR  Diff  Risk    Action        │
│ Ward 4A   Infusion Pump       7    10   -3    High    Request 3     │
│ Ward 3B   Wheelchair          8     5   +3    Low     Offer 2       │
├────────────────────────────────────────────────────────────────────┤
│ Recommendations: Move 2 pumps from Storage S2 to Ward 4A (awaiting your confirmation) │
└────────────────────────────────────────────────────────────────────┘
```

The recommendation line ends with "awaiting your confirmation" because redistribution never executes itself. See ST-6 in [[02_TRD]] §7.2.

**The figures in these wireframes are illustrative, not measurements.** `Total Assets 512`, `Active Alerts 3` and `High Risk Zones 2` are placeholder values chosen only to make the layout readable. No hospital has 512 tracked assets, and nothing in this document is evidence that any do. Real values come from the seed, so any screenshot used in a presentation must either show the seeded dataset or crop these tiles — a wireframe number photographed on a projector reads as a finding, and "3 active alerts" from a demo is the most likely thing in the whole deck to be quoted back at someone who does not know it was invented.

### 7.3 Sensor Conflict Detail Wireframe

```text
┌────────────────────────────────────────────────────────────┐
│ Sensor Disagreement: Pump P-042                            │
├────────────────────────────────────────────────────────────┤
│ Verification recommended. Do not walk to either zone yet.  │
│ BLE estimate: Ward 4A, score 0.84, 30 sec ago             │
│ Camera event: Storage S2 entry, score 0.91, 45 sec ago    │
│ Reason: Non-adjacent zone conflict inside 90-second window │
│ Availability: Available (confirmed 6 min ago) — unchanged │
│ Suggested action: Check Ward 4A first; verify Storage S2   │
│                   if absent                                │
└────────────────────────────────────────────────────────────┘
```

The Availability line is present and unchanged even though the location is contested, because a location conflict says nothing about whether the pump is in use. Conflating the two would turn a sensor disagreement into a spurious "maybe someone has it" rumour.

## 8. User Flows

### 8.1 Find Asset Flow

```text
Open app → Search asset/type → See ranked results → Select result → View map highlight → Walk to zone → Mark found/issue optional
```

### 8.2 Supervisor Responds to Deficit

```text
Open Inventory → Review high-risk deficit → Inspect recommendation → Accept transfer alert → System logs action → Alert status updates
```

### 8.3 Biomedical Retrieves Maintenance Asset

```text
Open Maintenance → Filter due assets → Select asset → View latest location/history → Send work order/retrieval note → Complete when found
```

## 9. Content and Microcopy

| Situation | Recommended copy |
|---|---|
| High confidence | “Location confirmed by Bluetooth and camera evidence.” |
| Medium confidence | “Location estimated from Bluetooth signals. Weak signal spread.” |
| Low confidence | “Weak evidence. Two possible zones — check both.” |
| BLE only | “Location estimated from Bluetooth signals. No recent camera checkpoint.” |
| Camera only | “Recently seen by camera. Continuous tag signal is unavailable.” |
| Conflict | “Sensor disagreement detected. Verification recommended.” |
| Stale | “Last known location is stale. Check nearby zones.” |
| Availability confirmed | “Available — confirmed by {unit}, {time}.” |
| Availability not confirmed | “Availability not confirmed. Ask {unit} before relying on it.” |
| PAR deficit | “Ward is below configured safe stock level.” |
| Redistribution | “Recommended transfer from nearby surplus zone. Awaiting your confirmation.” |
| Shortage risk | “Projected to be short {n} units. Indicator {x}% of demand (not a probability).” |
| Sensor offline | “Gateway GW_4A_3 has not sent a heartbeat since {time}. Coverage in that corridor is reduced.” |
| Device healthy but idle | “Camera CAM_CORR_4A_02 is online. No detections in the last {n} minutes.” |

Three rows are doing specific work. **Availability not confirmed** exists because "we don't know" and "available" must never render the same way; a nurse who reads an unconfirmed asset as available walks to an empty bay. **Sensor offline** is the coverage-gap row required by ST-7: the honest way to talk about a camera or gateway that has stopped reporting is to report the gap, never to infer anything about the assets that were in its view.

The **Conflict** row takes precedence over every confidence row above it, including "High confidence". It is the only copy in this table that is chosen by `decision_status` rather than by the band, so an asset can display the conflict message while its `confidence_band` reads `high` — and must not have that copy replaced by the band message, which would tell the user the location is settled when the system has recorded that it is not.

**Device healthy but idle** is added in v1.2 for the same reason [[02_TRD]] §4.9 split the signals. Without it, the only sensible reading of a device with no detections is that something is wrong, and that reading is wrong for a camera in a quiet corridor. Saying "online, no detections" is what stops a healthy idle device from being debugged as a fault — and it is the honest description of a corridor where nobody walked past.

## 10. Accessibility Requirements

- Keyboard-accessible search, filters, map marker list and alert actions.
- Do not rely on color alone; include icons/text labels for status.
- Minimum contrast ratio 4.5:1 for text.
- Large click targets for clinical tablet use.
- Time-based updates should not steal focus.

## 11. Empty, Loading and Error States

| State | UX behavior |
|---|---|
| No search results | Suggest checking asset ID spelling or searching by type. |
| API disconnected | Show banner: “Live updates paused. Showing last known data.” |
| Simulator stopped | Admin banner with start simulation action. |
| Unknown asset | Offer unresolved event review for admins. |
| Low confidence | Show alternate candidate zones and evidence explanation. |
| Availability unknown | Show “Availability not confirmed” in place of a status word. Never fall back to “Available”. |
| Camera or gateway offline | Show the coverage-gap banner naming the device and its **last heartbeat time**. Say what is less certain as a result; do not say any asset is missing. |
| Device online but no recent detections | Show "online, no detections" rather than an error state. This is a normal condition and must not be styled as a fault. |

## 12. MVP Design Acceptance Criteria

- A nurse can complete an asset search using only the search bar and map result.
- Confidence, freshness and evidence source appear on every asset detail.
- Availability appears separately from location, with its source, and is never inferred from a location.
- No user-facing surface renders a sensor-derived score as a probability; band words are shown instead.
- No user-facing state, label or alert can be produced by the absence of a camera detection.
- Device liveness and detection recency are shown as two separate, separately-labelled values. No surface offers a single ambiguous "last seen" field for a device.
- A device with current heartbeats and no detections in 24 hours renders as online and idle, not as an error or a warning.
- Supervisor can identify below-PAR zones without reading raw event logs.
- Sensor conflict scenarios are visually and textually distinct.
- No view, export or API response contains the word "hoarding" or identifies an individual.
- UI uses no external map dependency for the local demo; floor map can be embedded SVG/JSON.
