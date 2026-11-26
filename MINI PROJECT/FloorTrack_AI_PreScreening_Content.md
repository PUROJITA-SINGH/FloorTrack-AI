# FloorTrack AI — Submission & Pre-Screening Content
### Ready-to-use content for a 7-slide submission or pre-screening template

**Project:** FloorTrack AI — Hospital Asset Intelligence & Inventory Management  
**Category:** Software · Healthcare Technology · IoT  
**Version:** 1.1  
**Date:** 2026-09-05  
**Document purpose:** Each section maps 1:1 to one submission slide. Every market and operational figure is in **USD** from the sources indexed in [[RESEARCH PAPERS]]; our own targets are marked **(OUR TARGET)**.

> **How to use:** fill the `[Fill]` placeholders, then read the honesty note before submitting. **Every market-size figure comes from commercial research or vendor pages and differs by scope and definition.** Our own performance numbers are stated as targets pending measurement. The rules that govern this are in §3.2 of [[FloorTrack_AI_Detailed_Solution (3)]] — do not let a target drift into being stated as a result.

---

# SLIDE 1 — Header & Title

| Field | Content |
|---|---|
| **Project Name** | FloorTrack AI |
| **Category** | Software |
| **Domain** | Healthcare Technology · IoT · Asset Management |
| **Team ID** | [Fill] |
| **Team Name** | [Fill] |

**Title:** FLOORTRACK AI — Hospital Asset Intelligence, Inventory Balancing & Predictive Shortage Management

**Tagline:** Find equipment in seconds, balance inventory without blame, and see shortages coming — on the infrastructure a hospital already owns.

---

# SLIDE 2 — Problem Background, Relevance & Impact

**THE PROBLEM**

Hospitals lose track of a significant share of their movable medical equipment daily. The equipment exists — nobody can find it.

- Staff spend roughly **20–60 minutes per shift** searching for shared mobile devices such as infusion pumps, wheelchairs and telemetry units *(literature figure)*
- Hospitals are reported to lose an average of **~11% of movable medical equipment** on a given day to location uncertainty alone *(vendor-reported)*
- Unmonitored fleets run at an estimated **30–42% utilization**, so departments hold devices in reserve against future shortage *(literature)*
- That reserve behaviour drives routine over-purchase or over-rental of **20–30% more devices** than clinical demand requires *(literature)*

Every figure above is sourced literature or vendor reporting, **not a measurement from this project**. See [[RESEARCH PAPERS]] for the indexed sources and their verification status.

**WHY IT MATTERS**

- **Patient safety** — equipment availability directly affects care timing
- **Capital waste** — over-procurement funded by borrowing or rent
- **Staff load** — clinical time spent searching instead of caring
- **Zero visibility** — no single source of truth for where assets are

**THE COMPOUNDING FACTOR**

Every workaround makes the underlying problem worse. Departments hold stock because they have no visibility; administrators over-buy because they cannot see utilization; and the system of record stays wrong because nobody can confirm it.

---

# SLIDE 3 — Current Approaches & Their Limitations

| Approach | How it works | The gap |
|---|---|---|
| **Manual tracking / whiteboards** | Clipboards, memory, visual checks | Unreliable at scale; no history; no analytics |
| **Barcode / QR scanning** | Staff scan at point of use | Requires staff to stop and scan — compliance collapses under workload; no continuous position |
| **Crowdsourced tags (AirTag-style)** | $15 tags relayed by passing phones | Fails in basements, closets and low-traffic zones; coarse wing/floor precision; annual battery labour at scale |
| **Camera-only vision** | YOLO-family detectors on hallway feeds | Line-of-sight only — a bedsheet or curtain blinds it; look-alike packaging causes class confusion |
| **BLE / RSSI-only tracking** | Cheap tags + receivers | Multipath and wall bleeding; accuracy collapses where receiver density is sparse (error can exceed 2 m) |
| **Legacy RTLS (UWB, ceiling readers)** | Dedicated reader grid | Accurate but capital-intensive, proprietary, and a 6–18 month deployment |

**The gap as we understand it:** accuracy and cost are in direct tension in every option above — high accuracy tends to mean proprietary infrastructure, low cost tends to mean confidence you cannot act on. **On our reading of the published material, no option we found combines both, and we did not find any that reports its own uncertainty as a first-class output.**

Two qualifiers belong on that sentence, because it is the strongest claim in the deck and it is not something we can prove:

- "We did not find" is a statement about our search, not about the market. A commercial product may well publish a confidence score we did not encounter in public material. Anyone who knows one should be asked, not contradicted.
- The per-row limitations above are drawn from the literature cited in RESEARCH PAPERS and vendor documentation. They are directional, not measured. We have not benchmarked any of these systems, and the "error can exceed 2 m" and "6–18 month deployment" figures are reported ranges, not our observations.

Use "based on our review of published sources" when this line is delivered aloud. The unsupported version of it is the one that gets challenged in the room.

---

# SLIDE 4 — Proposed Solution

**FLOORTRACK AI — a software-only hospital asset intelligence platform**

1. **INGEST** — versioned REST APIs accept camera detection events and BLE telemetry. The identical contract serves both the prototype simulators and future real hardware.
2. **LOCALIZE** — RSSI is processed with Weighted Centroid Localization and a recorded site calibration into a **zone** ("Ward 4A"), plus a confidence score and band — not a centimetre coordinate the data cannot support.
3. **FUSE** — the core step. Camera doorway crossings are cross-validated against the BLE zone estimate by a multi-factor confidence formula. **When they disagree, the system flags a `sensor_disagreement` review state with a specific reason** — dead tag, signal bleeding, camera occlusion — instead of silently guessing.
4. **REASON** — validated locations drive PAR-level monitoring, neutral imbalance scoring and demand-based shortage forecasting with a stated horizon. Availability is a separate, user-owned fact and is never inferred from location.
5. **ACT** — intelligence reaches staff through a live map, **human-confirmed** Slack/Teams alerts, and draft work orders to maintenance systems.

**The differentiator:** an honest, evidence-backed decision layer. The system reports what it knows, what it does not, and why — `sensor_disagreement` is a designed state, not an error.

---

# SLIDE 5 — Example Technologies

| Layer | Choice | Why |
|---|---|---|
| **Frontend** | React + SVG floor map | Live map rendering, search, real-time updates; no map-vendor licence cost |
| **Backend** | Python FastAPI | Async, high throughput, automatic OpenAPI 3.1 generation |
| **Database** | PostgreSQL | Relational integrity, geospatial support, audit trails |
| **Localization** | Weighted Centroid Localization + recorded path-loss calibration | Explainable, needs no exotic hardware, degrades visibly instead of silently |
| **Fusion** | Multi-factor confidence formula (deterministic rules) | Real calculation with human-readable reasons, not a black box. Optional ML classifier is outside the minimum build |
| **Vision** | **Simulated** camera events matching a detector's JSON shape | No model runs; an adapter interface means real detectors can be added later |
| **Networking** | REST + WebSocket | Event ingestion plus live location updates |
| **Deployment** | Docker | Reproducible, portable, one-command demo |
| **Documentation** | OpenAPI 3.1 | Standardized contracts, no vendor lock-in |

**Deliberate omission:** no paid API dependency and no mandatory cloud connectivity — inference and logic run locally, so the demo works offline.

---

# SLIDE 6 — Scalability & Sustainability

**SCALABILITY**

- **Modular architecture** — ingestion, localization, fusion, inventory and forecasting scale independently
- **Hardware-neutral adapters** — a new sensor source conforms to a versioned event schema rather than requiring a redesign
- **Offline-first field operation** — events queue locally and reconcile on reconnect
- **Multi-facility ready** — `facility_id` scoping is in the schema from day one
- **Event-sourced evidence** — every decision is replayable, so audits and disputes are answerable

**SUSTAINABILITY**

- **Software-first economics** — the intelligence layer is the product; hardware is optional and replaceable
- **No per-scan API cost** — inference and decision logic run locally
- **Adoption through neutrality** — imbalance language is operational, so clinical staff accept it
- **Open standards** — OpenAPI contracts and a versioned event schema prevent vendor lock-in
- **Prevention over purchase** — surfacing idle inventory reduces the incentive to over-buy

**IMPACT METRICS (tracked on the dashboard)**

| Metric | Baseline | Target |
|---|---|---|
| Equipment search time per shift | 20–60 min (literature) | Under 2 min (OUR TARGET) |
| Sensor-disagreement detection rate | Not reported by any existing system | Every injected conflict surfaced with a reason (OUR TARGET) |
| Percentage of locations shown without confidence | Common in existing systems | 0% — confidence is mandatory |
| Fleet utilization | 30–42% (literature) | Measured and reported honestly |
| Shortage warning lead time | Current-count-only alerting | 24–48 h with stated assumptions (OUR TARGET) |

---

# SLIDE 7 — Future Scope & Limitations

**FUTURE SCOPE**

- **Bluetooth AoA / BLE 5.1 direction finding** for finer-than-zone accuracy — needs antenna arrays
- **Phase-based ranging** where a gateway genuinely supports it, validated per gateway before use
- **Passive RFID doorway chokepoints** for battery-free bulk-asset tracking
- **IMU / pedestrian-dead-reckoning fusion** as a future path through low-density zones
- **Real vision detectors** behind the existing camera-event adapter interface
- **CMMS connectors** (work-order generation) beyond the current mock
- **Multi-building and health-network expansion**
- **Mobile app** for staff

**CURRENT LIMITATIONS — stated plainly**

- **Software-only prototype.** Sensors are simulated. The decision logic is real; the hardware is not present. This proves the logic, not clinical accuracy.
- **Zone-level output.** Room-level and sub-metre localization are **not** claimed; zone resolution with a confidence band is the honest deliverable.
- **Sensor silence changes nothing.** A silent camera or gateway produces a coverage figure and decaying confidence, never a missing-asset alert. Zones with insufficient gateway density are reported as coverage gaps, not as absent assets.
- **Location is not availability.** `operational_status` is written only by a named user or workflow adapter, with provenance and an expiry. A confident location never fills in the availability field, and an unconfirmed status drops out of usable counts.
- **Forecasts are unvalidated.** The shortage model is a transparent formula with stated assumptions and `calibrated = false`. It has not been tested against real admission and procedure data, and it is a normalized shortfall ratio, not a probability.
- **Cost and time savings are estimates.** The cost-reduction and 2-minute search-time figures are scenario estimates from literature, not measured results. A controlled pilot is required.
- **Radio replay data is not hospital data.** Localization is validated on public indoor-positioning datasets, which do not reproduce hospital RF characteristics.
- **Map drift is not solved.** A physical layout change still requires an administrative floor-plan update; software cannot detect a demolished wall.
- **Not a medical device.** The system produces operational location intelligence. It makes no clinical decisions and carries no diagnostic claim.

---

# APPENDIX A — Honesty Checklist Before Submitting

- [ ] Every market-size figure has a named source and is described as an estimate
- [ ] No target is phrased as an achieved result
- [ ] The "software-only / simulated sensors" limitation appears in the submission itself, not only in an appendix
- [ ] Zone-level accuracy is claimed; room-level and sub-metre accuracy are not
- [ ] No accuracy figure is quoted from a lab result without saying it was a lab result
- [ ] Vendor and practitioner sources are not presented as independent research findings
- [ ] The forecast horizon and its assumptions are stated wherever a forecast appears
- [ ] Language is neutral throughout — "surplus", "deficit", "imbalance"; no accusatory framing about departments
- [ ] "Missing asset" alerts are not shown, because sensor silence cannot support them
- [ ] All `[Fill]` placeholders are resolved
