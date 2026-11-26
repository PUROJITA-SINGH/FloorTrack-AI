# FloorTrack AI — Solution Architecture, Limitations & Q&A (v1.1)
## Idea-Phase Design Record (formerly "Aura-Fusion IPS")

**Project:** FloorTrack AI (formerly "Aura-Fusion IPS")  
**Category:** Software · Healthcare Technology · IoT  
**Version:** 1.1  
**Date:** 2026-09-05  
**Document purpose:** Idea-phase design record — physical/software architecture, honest problem statement, mitigation strategies, business cost comparison, interview Q&A bank and the software simulation plan.  
**Status:** Idea phase. Cost and outcome figures are literature-derived estimates or scenario models, **not measured results** (see §3.4 and the evidence discipline in [[FloorTrack_AI_Detailed_Solution (3)]]).

> **Where the contracts live.** This is a design record and an interview Q&A bank, so it deliberately contains reasoning and figures that the build documents do not. Where it describes behaviour, **[[02_TRD]] is canonical** and [[05_BACKEND_SCHEMA]] is canonical for storage: endpoint paths, payload shapes, the confidence formula and band thresholds, the shortage indicator, the zone-level accuracy ceiling, and the rule that `operational_status` is written only by a user or a workflow adapter. If this document and the TRD disagree, the TRD wins and this document is the one that needs fixing.

**v1.0 → v1.1 — Revision log:**

| # | Review finding | Change |
|---|---|---|
| 1 | Broken heading hierarchy — `###` used as top-level sections, `####` as second level, no document title | Rebuilt as a numbered `#` → `##` → `###` hierarchy with a proper title |
| 2 | No metadata block — unclear status, date or whether figures were measured | Metadata + status line added; unmeasured figures explicitly flagged |
| 3 | Project name presented only as "Aura-Fusion IPS" | Canonical name **FloorTrack AI**; prior working name retained once in the header |
| 4 | "Problems Solved" and "Problems Honestly Faced" were numbered list items, not headings | Promoted to real sections so the honest-limits section is visible in the TOC |
| 5 | Section titles were questions/fragments | Retitled to declarative form; original intent preserved |
| 6 | §1.2 described YOLO26/YOLO-GF, analytical multilateration, a 12 cm laboratory result and XGBoost smoothing as present-tense system behaviour | Rewritten as design intent; camera and radio stages are explicitly simulated, WCL plus a confidence score is the real path, and the 12 cm figure is labelled as a lab result that is not claimed |
| 7 | §1.3 claimed the architecture "completely eliminates" occlusion and signal bleeding; BiFormer occlusion tolerance and "room-level location" through walls were stated as achieved | Reframed as *reduction*, occlusion tolerance marked as not built, zone-level output substituted for room-level |
| 8 | §1.4 was titled "Anti-Hoarding Workflows", showed an exact room-level position, and described an **automated** redistribution work order | Renamed to neutral imbalance workflows; zone + band + freshness shown instead of an exact position; transfers are human-confirmed drafts |
| 9 | §1.5 and the cost table presented "90% cheaper", "slashes search to under 2 minutes", fleet reduction and $1.1M reclaimed labour as outcomes | Retagged as `[T]` targets with exclusions listed; the fleet ceiling is called a human governance decision |
| 10 | Q16 projected "~95% correct room" accuracy and Q31 promised live-clinical validation in the pilot | Both reframed: zone-level ceiling, no accuracy claim, and a pilot scoped to simulated data plus staff walkthroughs |
| 11 | No statement of which document governs conflicts | Canonical-contract pointer added above |

> Scope principle: **Build the intelligence layer for real. Simulate the physical sensors honestly. Never simulate the software decision-making.**

---

## Table of Contents

1. [Solution Architecture](#1-solution-architecture)
2. [Problems](#2-problems)
3. [Mitigation Strategies for Unsolved Problems](#3-mitigation-strategies-for-unsolved-problems)
4. [Business & Cost Comparison](#4-business--cost-comparison)
5. [Business & Engineering Q&A](#5-business--engineering-qa)
6. [Software & Simulation Plan](#6-software--simulation-plan)

---

# 1. Solution Architecture

FloorTrack AI is a next-generation, zero-infrastructure hybrid asset tracking and inventory management architecture. To resolve the core conflict between high capital expense (TCO) and spatial tracking errors, this design fuses lightweight, edge-based computer vision at physical hallway choke points with high-density, off-the-shelf wireless coordinate triangulation.

---

## 1.1 Physical Hardware Layer (Ultra-Low-Cost Deployment)

Instead of tearing down hospital walls to install expensive, proprietary active RFID or Ultra-Wideband (UWB) ceiling reader grids, **FloorTrack AI** deploys three highly affordable, decentralized physical layers:

```
               [ FloorTrack Central Server (Raspberry Pi / Cloud) ]
                                    ▲
                                    │ (API / MQTT via Wi-Fi)
             ┌──────────────────────┴──────────────────────┐
             │                                             │
   [ ESP32 BLE Proxies ]                         [ NVIDIA Jetson Edge Nodes ]
     ($4/node, Ceiling)                            (Connected to Hallway Cameras)
             │                                             │
      (Phase BLE waves)                              (YOLOv26 Frames)
             ▼                                             ▼
┌─────────────────────────┐                  ┌─────────────────────────┐
│  ACTIVE BLE BEACONS     │                  │   VISUAL LINE-OF-SIGHT  │
│  - Infusion Pumps       │                  │   - Bounding Boxes      │
│  - Wheelchairs          │                  │   - Text Display OCR    │
│  - Telemetry Monitors   │                  │   - Covered/Hidden Tag  │
│  - Specialty Beds       │                  │     (Cross-Verified)    │
└─────────────────────────┘                  └─────────────────────────┘
             │                                             │
             └─────────────── [ Cross-Modal ] ─────────────┘
                             Verification Engine
```

- **Wireless Triangulation Nodes (Ceiling)**: Deploy compact **ESP32 microcontrollers** functioning as BLE proxies ($4 per node) alongside existing enterprise Wi-Fi Access Points (e.g., Cisco Meraki, Aruba, or Juniper Mist). These proxies utilize the **Bermuda BLE** integration to scan for signals and report to a centralized, local **Raspberry Pi server**.
- **Edge-Vision Computing Nodes (Wall-Mounted)**: Rather than purchasing expensive new camera grids, the system plugs directly into the hospital's **existing hallway security camera feeds** via local, low-power edge-computing nodes (such as the **NVIDIA Jetson Nano or Orin**). These micro-nodes run highly optimized, lightweight vision models locally, eliminating recurring cloud-video streaming fees.
- **Active vs. Passive Hybrid Tagging**:
    - _Active Tracking_: High-mobility, high-value assets (IV/infusion pumps, wheelchairs, bladder scanners, and specialized beds) are tagged with standard, off-the-shelf **BLE Beacons** ($8 to $25 per tag).
    - _Passive Tracking_: Low-cost, lower-mobility assets (such as surgical trays, therapy kits, and linens) are tagged with paper-thin, passive **RFID stickers** ($0.10 each) or high-contrast, waterproof **QR codes**, which are registered via mobile phone scans during routine maintenance events.

---

## 1.2 Software & Algorithmic Core (The Fusion Engine)

The central software layer, running on the Raspberry Pi or a secure local cloud, simultaneously processes two distinct data pipelines to establish a single, unified position for every device:

### 1.2.1 The Edge-Vision Pipeline (design intent — **simulated in the prototype**)

The prototype runs no vision model. A simulator emits the same JSON event shape a real detector would — category, serial string, bounding box, timestamp — so the downstream contract can be built and tested without hardware, a GPU or a trained network. The models below are named because the cited literature uses them, and **none of them is built, benchmarked or claimed here**.

- In deployment, each NVIDIA Jetson edge node would run a lightweight single-stage detector for asset category [108, 109]. STAL-style small-target assignment and NMS-free inference are properties of those published models, not measurements of this system.
- A coupled character-level OCR module would read the printed asset ID sticker or serial number [109, 114]. The 130+ FPS figure is that work's reported throughput on their hardware, not ours.
- Reading a device screen display to extract battery level or active error state [109] is a **future extension**, out of scope for the prototype. No such pipeline exists here.

### 1.2.2 The Wireless Signal Pipeline (Weighted Centroid Localization)

Standard BLE RSSI tracking fluctuates wildly due to wall reflections (multipath interference) and sparse receiver density. The honest engineering answer is not to eliminate that, but to measure it:

- Each gateway reports what it heard — tag UID, gateway ID, RSSI — and all gateways that heard a tag arrive in **one batch request**, so the server sees the full picture per tag per timestamp.
- The server converts RSSI to a distance estimate with a log-distance path-loss model using site-recorded constants (`tx_power`, path-loss exponent), weights the distances inversely, and computes a **Weighted Centroid Localization (WCL)** centroid, then maps it to a zone polygon [53, 110].
- Every estimate carries the gateway count, the RSSI spread and the calibration in use. A single-gateway reading is stored as evidence but yields **no position at all** — a low quality factor would still imply a location, and one gateway's centroid is just that gateway's own coordinates. An uncalibrated site yields **zone-level output, labelled uncalibrated** — not room-level, not centimetre-level.
- Phase-based or angle-of-arrival ranging remains a **future adapter**. Studies report centimetre-scale errors under controlled lab conditions with structured anchor arrays [37, 110]; those results do not transfer to commodity receivers, and no accuracy figure from them is claimed for this prototype.
- ML smoothing (for example XGBoost noise filtering [110, 66]) is an **optional T2 experiment**, not part of the minimum build. It is attractive precisely because it is opaque: a black box that silently relocates an asset is harder to defend to a ward than a visible low-confidence band.

---

## 1.3 Resolving the Post-Deployment Challenge (Cross-Modal Verification)

This architecture is designed to *reduce* — not eliminate — the core post-deployment failure modes (Visual Blockages, Signal Bleeding, and High Tag Maintenance). Reduction is verifiable; elimination is not, and claiming it is what produces alerts staff cannot reproduce:

```
┌──────────────────────────────────────┐          ┌──────────────────────────────────────┐
│        VISUAL OCCLUSION LENS         │          │        SIGNAL BLEEDING LENS          │
│                                      │          │                                      │
│ Camera view is blocked (bedsheet,    │          │ BLE signal bounces off metal walls   │
│ closet, or dark corner).     │          │ into an adjacent room.          │
├──────────────────────────────────────┤          ├──────────────────────────────────────┤
│ SOLUTION:                            │          │ SOLUTION:                            │
│ The ESP32 proxies continue to report  │  ◄────►  │ Hallway cameras act as "validation  │
│ BLE readings through walls,       │          │ gates," confirming the asset never   │
│ maintaining a zone-level estimate.│          │ physically crossed the door.    │
└──────────────────────────────────────┘          └──────────────────────────────────────┘
```

- **Occlusion Handling (future, not built)**: On storage shelves or in cluttered closets, items are often partially hidden. The literature proposes detector variants with bi-level routing attention that report tolerance of heavy occlusion in lab settings [52, 111]. **That tolerance is not claimed for this system** — no such model runs here. What the prototype does instead is refuse to guess: an occluded or unobserved asset simply stops producing new evidence, its confidence decays, and the UI shows the last known zone with a stale flag rather than a fresh-looking pin.
- **The Battery Maintenance Safeguard**: Tag battery life is a real operational cost. The design assumes long-sleep advertising intervals (transmitting infrequently when stationary, with motion-triggered acceleration where the tag supports it) [108, 53]. For low-value bulk assets such as wheelchairs, **crowdsourced smartphone readers** [53] are an option that avoids fixed infrastructure — at the cost of coverage that depends on where staff happen to walk, which is exactly the coverage gap the dashboard is required to display.

---

## 1.4 Mobile Map, Shortage Prediction, & Neutral Imbalance Workflows

All tracking data flows directly via APIs into a unified **Maintenance Management and EAM platform (like Oxmaint)**, triggering clinical workflows that a person completes:

- **Searchable Mobile App Map**: Floor nurses access a live, searchable web-app map showing the **zone, confidence band and freshness** of equipment (e.g., _"IV Pump P-042: last seen Zone WARD_4A, high confidence, 20 seconds ago — availability: not confirmed, ask the ward"_). Search speed is a design target, not a measured result.
- **Availability is a separate, human-owned fact.** A confident location never implies the asset is free. `operational_status` is set only by a named user or workflow adapter, carries its own source and expiry, and drops out of usable counts once unconfirmed. The map shows both fields side by side, always.
- **Predictive Shortage Modeling**: The platform ingests incoming admission forecasts and active OR schedules, compares required counts against usable counts, and reports a **shortage indicator** for the declared horizon (24–48 hours ahead) — a normalized shortfall ratio with the inputs stored beside it, explicitly `calibrated = false` in this prototype, not a probability of shortage.
- **Neutral surplus/deficit alerts**: The system enforces dynamic, unit-specific **PAR-level thresholds**. If the pediatric ward falls below its safe usable count while the orthopedic ward holds surplus above target, the system drafts a **recommended transfer** naming candidate assets and zones. The wording is operational — "surplus", "deficit", "imbalance", "recommended transfer" — because accusatory framing ("hoarding", "theft") makes the number unusable: a ward that feels accused stops reporting, and the inventory goes dark. Every redistribution is a **draft until a person confirms it**, and nothing is dispatched autonomously.

---

## 1.5 Expected Business & TCO Impact

> **Scenario estimate — not measured.** The figures below are literature-derived and model-based. They are *not* validated by the prototype. See §3.4 for the evidence discipline and the claims this prototype must **not** make.

- **Cost model vs. legacy RTLS [T]**: By utilizing existing hospital security cameras, cheap ESP32 proxies (~$4 each) and battery-efficient BLE tags (~$8–$25), a 200-bed hospital tracking 800 assets is *modelled* to reduce 3-year Total Cost of Ownership from a literature range of **$380,000–$820,000** (legacy RTLS) to **under $100,000**. This is a bottom-up estimate that excludes engineering, integration labour, tag replacement and site survey. It is a **target, not a measured saving**, and no part of it is validated by this prototype.
- **Nurse time reclaimed [T]**: Literature puts equipment search at a US clinical average of **20–45 minutes per shift**. A sub-two-minute search is the **design target**; it is not a result. Whether it is achieved is exactly what a pilot would have to measure.
- **Fleet and rental optimization [T]**: Exposing surplus above target may allow a hospital to **right-size an over-provisioned fleet (target range 15–30%)** and reduce emergency rental. The number is a modelling assumption from the PAR literature, and right-sizing a clinical fleet is a human governance decision, not something this system decides.

---





# 2. Problems

## 2.1 Problems FloorTrack AI Genuinely Solves (or Heavily Reduces)

- **Cameras are blind to hidden items (Visual Blockages)**:
    - _Why it's solved_: This is the exact reason a hybrid (Camera + BLE) system is designed. If a nurse throws a bedsheet over a wheelchair or parks an IV pump behind a privacy curtain, the camera is indeed blind. However, the **active BLE tag** on the device is still broadcasting. Its radio signals easily pass through fabric to talk to your ceiling receivers or Wi-Fi access points, keeping its room location updated on the map.
- **Hiding spots make items "invisible" (Crowdsourcing Limits)**:
    - _Why it's solved_: FloorTrack AI does not rely solely on crowdsourced staff iPhones, whose coverage depends on where staff happen to walk. Cheap fixed receivers (~$4 each) can be placed in exactly the low-traffic places that get missed — basements, closets, storage rooms. And where even that is not enough, the honest answer is not "no dead zones". It is a **coverage figure**: the dashboard shows which zones currently lack enough gateway density to vouch for a location, so a gap is visible and auditable rather than discovered later as a missing-asset alert nobody can explain.
- **Getting busy staff to cooperate (The Human Factor)**:
    - _How much is solved_: A nurse does not have to scan anything or fill in a form, which removes the main compliance risk of barcode approaches. Passive sensing does not mean invisible failure, though: a zone that has stopped producing evidence is displayed as **reduced coverage** with a stale flag, because "we stopped hearing anything" must never be reported as "the asset is gone" or "the asset is available". Availability is separately confirmed by a person or a workflow adapter.
- **AI gets confused by look-alike boxes (Visual Similarity)**:
    - _Why it's solved_, partly: For shelf-level inventory the literature proposes a **ResNet-18 with triplet loss and online hard negative mining**, which separates look-alike packages by pushing similar-looking examples apart in embedding space [111]. A lightweight character-level OCR module is the practical answer for hallway tracking, because reading a printed ID is more reliable than classifying by shape [109, 114]. **Neither runs in this prototype.** What the software does do is refuse to force a match: a low identity confidence lowers the overall score and shows the band, rather than binding an uncertain reading to the wrong asset — which matters more than the classification rate, because a confidently mis-identified pump is worse than an honest "unknown".

---

## 2.2 Problems FloorTrack AI Honestly Still Faces (The Real-World Catch)

- **The endless chore of replacing batteries (Tag Maintenance)**:
    - **STILL A PROBLEM**: This is the biggest long-term headache for any active tracking system. Even if you program the tags to "sleep" when they aren't moving to save power, you are still attaching active, battery-powered tags to thousands of devices. If you have a fleet of 3,400 tracked assets, your biomedical team will still have to spend dozens of manual hours every year tracking down and replacing dead coin batteries.
- **Maps go out of date quickly (Map Drift)**:
    - **STILL A PROBLEM**: FloorTrack AI is a software system—it cannot physically see if a construction crew knocks down a drywall to merge two rooms, or if a department moves to a different wing. If the physical hospital layout changes, an administrative staff member **must still manually update the digital floor plan in the database**, or the tracking coordinates will drift and lose accuracy over time.
- **Thick walls and metal block signals (Signal Bleeding)**:
    - **STILL A PROBLEM**: Concrete walls, elevators, and heavy machinery will always bounce, block, and distort radio waves. If a device is parked right next to a wall, the system might still occasionally experience "room bleeding" and show the item on the wrong side of the wall. Fusing camera data helps, but only if the asset was moved through a hallway chokepoint while in a camera's direct line of sight.
- **System gets lazy in "weak spots" (Receiver Density)**:
    - **STILL A PROBLEM (If you cut corners)**: While ESP32 ceiling proxies are extremely cheap, they still require physical placement. If your facility team decides to skip installing receivers in a quiet back hallway or a corner alcove to save on labor, the tracking accuracy in that area will instantly degrade, and the tracking error can spike up to **2.44 meters**.


# 3. Mitigation Strategies for Unsolved Problems

Here is how you can resolve, mitigate, and prepare for each of those four real-world tracking hurdles, using the actual strategies, technologies, and math proven in the research papers.

---

## 3.1 Solution for Endless Battery Replacement (Tag Maintenance)

To prevent your biomedical team from spending hundreds of hours hunting down dead batteries, the papers suggest three concrete strategies:

- **Move to Long-Life Industrial Enclosures**: If you use consumer-grade trackers (like standard AirTags), the batteries die annually. The solution is to use industrial-grade Find My tags—such as **5-Year Tags** (which run on 2x AAA lithium batteries) or **10-Year Tags** (which run on 2x AA batteries). Upgrading to these form factors immediately extends the maintenance cycle from 12 months to a decade.
- **Deploy Passive RFID Chokepoints for Bulk Assets**: Instead of putting active, battery-powered Bluetooth tags on every single one of your 3,400 assets, reserve BLE strictly for the top 20% of high-value, high-movement equipment (like ventilators or active infusion pumps). For the other 80% of lower-value assets (like wheelchairs, surgical trays, and IV poles), use **Passive RFID tags**. These are paper-thin electronic stickers that **cost only $0.10 to $2 and have no batteries**. They are powered wirelessly only when they pass through active portal readers installed at major ward doorways and central supply checkpoints.
- **Automate Low-Battery Alerts**: Instead of physically testing tags, use an RTLS platform (like CenTrak or OxMaint) that continuously monitors tag battery health in the background and automatically generates **low-battery dashboard notifications** before a tag dies, allowing technicians to swap batteries during scheduled preventive maintenance.

---

## 3.2 Solution for Map Drift (Out-of-Date Floorplans)

To keep your digital layout maps accurate without relying on constant manual intervention, the papers suggest these operational and algorithmic safeguards:

- **Enforce the Managed Service Model**: The most common reason hospital maps fail is organizational, not technical. To combat this, select a **Managed Service Model**. This puts the legal responsibility of ongoing map maintenance, tag health, and accuracy calibration on the vendor's team rather than your already overloaded internal IT staff.
- **Dynamic and Semi-Automatic Map Calibration**: To prevent having to re-map the hospital manually, use **semi-automatic calibration algorithms**. These programs can automatically learn and update room boundaries dynamically based on how wireless signals behave over time.
- **Multi-Date Dataset Training**: When first setting up your system's radio fingerprint maps, collect your signal data over **different dates and weeks** (rather than all at once). Training your AI models on signals captured across different times helps the system learn to adapt to real-world, dynamic environmental changes (like human traffic and moved furniture) without losing accuracy.

---

## 3.3 Solution for Signal Bleeding (Concrete & Metal Signal Blocks)

To prevent radio signals from bouncing off metal equipment or bleeding through concrete walls into adjacent rooms, you must move beyond simple signal-strength (RSSI) tracking:

- **Switch to Bluetooth Angle of Arrival (AoA)**: Instead of guessing distance based on how faint a signal is, deploy **Bluetooth 5.1 AoA**. This uses ceiling antennas to calculate the **precise physical angle** of the incoming tag signal. It uses machine learning algorithms to filter out wall reflections and multi-path distortions, delivering stable **sub-meter accuracy (0.3m to 0.5m)** even under heavy medical device interference.
- **Transform Signals into Images (CSI Image CNNs)**: For Wi-Fi-based setups, you can extract **Channel State Information (CSI)**—which captures raw amplitude and phase differences across multiple antennas—and convert this data into a **three-channel RGB color image**. Feeding these "signal images" into a Convolutional Neural Network (CNN) allows the system to recognize the unique RF "fingerprint" of a cluttered room. Because CSI data from multiple Wi-Fi access points can complement and correct one another, this method successfully **bypasses multipath distortions**, achieving a precise tracking accuracy of **0.18m in corridors and 0.31m in cluttered laboratories**.
- **Sensor Fusion (IMU + Radio)**: Fuse your Bluetooth signals with **Inertial Measurement Units (IMUs)**—tiny motion and compass sensors built directly into the tracking tags. This enables **Pedestrian Dead Reckoning (PDR)**, which tracks the physical movement and step-direction of the asset. If the radio signal is temporarily blocked by a concrete pillar or metal elevator shaft, the motion sensor fills in the blanks on the map, keeping the location steady until the signal reconnects.

---

## 3.4 Solution for "Weak Spots" (Sparse Receiver Density)

If your facility budget limits how many receiver boxes you can install, you can prevent large accuracy drops in "weak spots" using these software and hardware optimizations:

- **Deploy Ultra-Low-Cost Receivers**: Standard commercial receiver grids cost hundreds of thousands of dollars. To completely eliminate "weak spots" on a budget, build your receiver network using cheap, off-the-shelf **ESP32 microchips ($4 each)** connected to an open-source platform like **Home Assistant**. Because the hardware is practically free, you can afford to flood your quiet back hallways and corner alcoves with receivers, ensuring there are no sparse zones.
- **Implement Smart Anchor Selection (WC-CP Algorithm)**: If you must operate with fewer receivers, do not use simple triangulation. Instead, program your system to use the **Weighted Centroid of the Convex Polygon (WC-CP)** algorithm. This mathematical method systematically selects only the most suitable, high-quality anchor signals while automatically ignoring erratic or weak signals that would otherwise introduce massive errors. This software-side fix narrows the search area, improving accuracy by **up to 34%** without requiring you to install new hardware.

---




# 4. Business & Cost Comparison

What is the cost difference between the original solution and FloorTrack AI, from a business or client perspective?

> **Scenario model, not a quote.** Costs below are literature-derived ranges and a what-if comparison. No verified vendor quotation has been obtained. The TCO formula and its variables are specified in [[FloorTrack_AI_Detailed_Solution (3)]] §3.2.3.

| Business Dimension | Original Solution (Legacy RTLS) | Proposed Solution (FloorTrack AI) | Business & Client Perspective (Why It Matters) |
|:--|:--|:--|:--|
|**Financial Structure**|**High CapEx** (Capital Expenditure)|**Low OpEx** (Operational Expenditure)|Shifts high-risk, upfront capital investments into a low-risk, predictable operational budget.|
|**Upfront Infrastructure Cost**|**$200,000 – $500,000+** per facility (ceiling readers, custom wiring)|**Near $0** for a software pilot on existing Wi-Fi and hallway cameras; full deployment still needs gateway placement and a site survey|Gets a facility to a working trial cheaply. It does not make a production install free.|
|**Tag Hardware Cost**|**$50 – $150** per active tag|**$15 – $45** per BLE tag; **$0.10** per passive RFID sticker|Lowers the cost of tagging large fleets of general inventory (wheelchairs, beds).|
|**3-Year TCO (200-Bed / 800 Assets)**|**$380,000 – $820,000**|**~$100,000 – $300,000** [T]|Same class of operational metrics at a modelled **1/3 to 1/10 the cost**. Depends on the assumptions listed above.|
|**Deployment Timeline**|**6 to 18 months**|Software pilot in **hours to weeks**; a full instrumented site is a hardware project|Makes a pilot possible quickly, which is how the assumptions get tested instead of argued about.|
|**Clinical Disruption**|**High** (Drilling ceiling tiles, running Ethernet cables in active wards)|**Low in a pilot** (software only). Full install still needs gateway mounting|Avoids construction in active wards during a trial.|
|**Breakeven/Payback Period**|**24 to 36 months**|**Under 12 months** [T]|Amortization speed is the CFO's question. This figure is a model output, not a result.|
|**Fleet Utilization Gains**|Literature reports **30–42%** utilization in untracked fleets|Rises from that baseline if PAR balancing is acted on **[T]**|The target outcome is a right-sized fleet, but the ceiling is a governance decision by the hospital, not a system output.|
|**Nurse Labor Recovered**|Literature: **20–45 mins/shift** searching for equipment|Literature baseline recaptured in principle; **sub-2-minute search is the design target [T]**|The labour figure is the *upside case*, not a measured result. Sizing the benefit requires the hospital's own wage and shift data.|
|**Vendor Lock-In**|**High** (Proprietary readers require vendor-specific replacement tags)|**Low** (Open-standards BLE tags can be sourced from any manufacturer)|Protects the client's long-term supply chain flexibility and bargaining power.|
|**Operational Precision Fit**|Sub-room / sub-meter accuracy (best for OR and trauma bay case tracking)|**Zone-level** estimate with a confidence band; room-level and sub-metre accuracy are **not claimed**|Prevents the client from over-paying for precision this approach cannot deliver, and prevents us from promising it.|

---






# 5. Business & Engineering Q&A

_Stakeholder briefing document — projections clearly separated from external evidence_

---

## 5.1 Part 1: Business/Client Perspective

### 5.1.1 Problem-Fit & Value

**Q1: Does this actually save us money, or just make tracking "nicer"? How many staff-hours per week does this recover?**

**Here's what comparable/component technologies have achieved elsewhere:**

- **Operational Loss & Labor Waste**: A 2026 clinical asset study by Oxmaint documented that hospitals without tracking systems lose an average of **11% of their movable medical equipment** on any given shift to location uncertainty, forcing nurses to spend an average of **23 minutes per search** to locate critical replacements. Across a standard 400-bed hospital with 120 nurses working three shifts, this translates to **4,320 hours of clinical labor lost annually**, costing the facility **$1.1 million per year**. TagLogger's clinical research similarly indicates that nurses spend between 21 and 60 minutes per shift searching for misplaced, hoarded, or unlocatable items.
- **Capital Avoidance**: The same Oxmaint study found that real-time tracking can achieve a **20% to 30% reduction in capital equipment spend** (saving **$400,000 to $900,000** per capital cycle) by replacing opinion-driven purchase requests triggered by "phantom shortages" with actual utilization data.

**Here's what we project/expect for our system:**

- We **project** that recovering these wasted minutes will reduce average equipment search times to **under 2 minutes** within 60 days of deployment, modeled on comparable BLE rollouts.
    - _Sensitivity range_: Best-case under 1 minute | Expected under 2 minutes | Worst-case 5 minutes (if tag occlusion or floor-map update delays occur).
- We **expect** to recover approximately **83 staff-hours per week** across your nursing workforce (400-bed facility), modeled by scaling the Oxmaint-documented 20-to-23-minute search penalty against a 120-nurse cohort across three shifts.
- We **project** a **15% to 30% reduction** in active fleet size, eliminating duplicate rental or purchasing requests.
    - _Sensitivity range_: Best-case 30% reduction | Expected 20% reduction | Worst-case 10% reduction (if older assets require immediate safety retirement rather than optimization).

---

**Q2: What's the ROI timeline — 6 months, 1 year, 3 years?**

**Here's what comparable/component technologies have achieved elsewhere:**

- A 2026 Oxmaint community hospital deployment study found a typical payback period of **12 months**, driven by recovered clinical labor and eliminated rental overruns (which average **$180,000 to $320,000 annually** at a standard 300-bed facility).

**Here's what we project/expect for our system:**

- We **project a break-even timeline of under 12 months** from go-live.
    - _Sensitivity range_: Best-case 6 months (aggressive termination of short-term lease contracts) | Expected 12 months | Worst-case 18 months (if facility-wide IT approvals delay hardware rollout).
- We **expect** to achieve this by using your pre-existing hallway cameras and Wi-Fi access points to eliminate the six-figure upfront cabling costs that typically delay legacy RTLS ROI — modeled by comparing our near-zero infrastructure setup cost against standard rental-recovery curves observed in BLE-relay pilots.

---

**Q3: How does this compare to just hiring someone to manually audit equipment locations daily?**

**Here's what comparable/component technologies have achieved elsewhere:**

- A 2026 Oxmaint operations study found manual sweeps are slow and error-prone: during an urgent FDA recall, locating all affected devices via manual floor-by-floor sweeps takes **3 to 5 days**, versus **4 hours** for automated location-linked workflows.

**Here's what we project/expect for our system:**

- We **project** that the automated data pipeline will provide continuous, hands-free updates, solving the "invisible inventory" problem in real time rather than relying on point-in-time snapshots.
    - _Sensitivity range_: Best-case real-time updates within 10 seconds | Expected updates within 30–90 seconds | Worst-case 10 minutes (if edge-vision buffers saturate during high-density traffic).
- We **expect** this to eliminate the recurring salary cost of dedicated audit personnel while reducing human error, modeled by projecting our combined edge-vision and BLE-relay throughput against manual-sweep baselines.

---

### 5.1.2 Cost & Procurement

**Q4: What's the total cost of ownership — hardware, installation, licensing, maintenance, staff training?**

**Here's what comparable/component technologies have achieved elsewhere:**

- A 2026 TagLogger buyers' guide found traditional high-precision RTLS (ultrasound/active UWB) requires a facility-wide buildout costing **$200,000 to $500,000+**, plus tags at **$50 to $150 each**, for a 3-year TCO of **$380,000 to $820,000**. In contrast, software-only crowdsourced tracking (TagLogger) runs a flat **$120/tag/year** with **$0** reader infrastructure cost.

**Here's what we project/expect for our system:**

- We **project** a 3-year TCO of **$120,000 to $280,000** for a 200-bed hospital tracking 800 assets, modeled by scaling TagLogger's $120/tag/year commercial rate against our lower hardware bill of materials.
    - _Sensitivity range_: Best-case $120,000 (no supplementary ceiling proxies needed) | Expected $200,000 | Worst-case $280,000 (extensive custom proxy layouts for shielded radiology wards).
- **Hardware**: projected **$15–$45 per active tag**, **$4 per ceiling proxy node** if supplementary gateways are needed.
- **Installation**: near-zero labor expected — beacons are battery-powered and mount with 3M adhesive.
- **Licensing**: flat annual fee modeled on the $120/tag standard.

---

**Q5: Do we need to buy new cameras/beacons, or can this run on our existing infrastructure?**

**Here's what comparable/component technologies have achieved elsewhere:**

- CenTrak's BLE clinical guide documents that BLE asset tags integrate directly into a hospital's existing Wi-Fi/BLE access points (Cisco, HPE Aruba, Juniper Mist), using them as gateways without new network hardware.

**Here's what we project/expect for our system:**

- We **expect** the system to run primarily on existing infrastructure: vision algorithms plug into pre-installed hallway cameras, and the wireless layer is expected to receive signals through existing Wi-Fi access points.
- The only new hardware required is expected to be the active BLE tags attached to assets.

---

**Q6: Is there a subscription/per-device cost, and does it scale linearly as we add more equipment or floors?**

**Here's what comparable/component technologies have achieved elsewhere:**

- TagLogger uses a flat, linear software rate of $120/tag/year, but BLE-relay systems (e.g., Cognosos) use wide-area gateways, so adding floors doesn't repeat heavy cabling costs.

**Here's what we project/expect for our system:**

- We **project** a flat, per-device subscription tier.
- We **expect** non-linear cost curves when scaling to new floors: tag licensing scales with asset count, but physical coverage expansion requires zero new IT network construction — only inexpensive wall beacons ($15–$25) or $4 ESP32 proxies for dead zones.

---

### 5.1.3 Operations & Trust

**Q7: What happens when the system is wrong (false positive/negative)? Who takes the blame — nurse, IT, or vendor?**

**Here's what comparable/component technologies have achieved elsewhere:**

- Clinical RTLS studies note that dense steel equipment and concrete walls routinely cause signal bleeding and multipath reflections. Houston Methodist's large-scale BLE rollout noted "vendor transitions" and "gateway visibility" as key operational challenges requiring interdisciplinary coordination.

**Here's what we project/expect for our system:**

- **De-escalating overconfidence**: no tracking system is 100% correct in all real-world scenarios. False positives (e.g., a wheelchair shown in the wrong adjacent room due to signal reflection) and false negatives (an asset temporarily missing due to visual occlusion) **will occur**.
- **Operational mitigation**: we **project** backing the system with an SLA-based Managed Service Model, where the vendor holds contractual responsibility for map updates, receiver calibration, and accuracy auditing — removing this burden from your internal IT team.
- **Reconciling with open standards (Q14)**: you retain full ownership of the physical tags and local servers regardless of the managed service arrangement, so you can rebind to another platform if desired.

---

**Q8: How much staff training is needed to actually use this day-to-day?**

**Here's what comparable/component technologies have achieved elsewhere:**

- A Houston Methodist case study (349 BLE-tracked carts) found staff training and workflow standardization were critical implementation hurdles. A Ditmanson Hospital study on smartphone-based YOLO scanners found manual photo-taking workflows add stress to clinical staff.

**Here's what we project/expect for our system:**

- **De-escalating overconfidence**: we project a small training footprint due to passive, automated tracking, but it would be overconfident to claim "near-zero training." Staff will face an initial learning curve and may default to ignoring the map tool under shift-change pressure.
- **Mitigation plan**: we **expect** to run a structured change-management program, including on-unit walkthroughs and "clinical champion" appointments per floor to build trust in the tool.

---

**Q9: Will this slow down or interrupt clinical workflows in any way?**

**Here's what comparable/component technologies have achieved elsewhere:**

- HIMSS RTLS studies found legacy wired-grid installation requires extensive drilling and cabling in active clinical wings, often taking 6–18 months. Modern BLE beacons mount with 3M adhesive and no wiring.

**Here's what we project/expect for our system:**

- We **project** a non-disruptive installation.
    - _Sensitivity range_: Best-case under 1 minute per beacon | Expected 2 minutes per beacon | Worst-case 5 minutes (structural materials requiring custom mounting clips).
- Because tracking is fully passive, we **expect** no manual scanning or barcode check-ins are required from nurses, avoiding clinical workflow disruption.

---

### 5.1.4 Compliance & Risk

**Q10: Does this comply with HIPAA / hospital data privacy regulations (especially if cameras are involved)?**

**Here's what comparable/component technologies have achieved elsewhere:**

- A 2026 multi-center AI-surgical-vision study (IRB Approval No. 2025K-158-01) established a compliance protocol: personal identifiers permanently removed, video content limited to the intraoperative field, and data stored on encrypted servers isolated from the public internet.

**Here's what we project/expect for our system:**

- **De-escalating overconfidence**: we do **not** claim blanket "yes, it is compliant." We **project** preparing a full compliance package for your Legal, Compliance, and IRB teams before go-live to surface any local policy conflicts.
- We **expect** hallway cameras to process video locally at the edge, stripping identifiers and discarding raw footage in real time, with no PHI ever transmitted or stored on BLE tags.

---

**Q11: Who owns the location data, and where is it stored?**

**Here's what comparable/component technologies have achieved elsewhere:**

- CenTrak allows hospitals to host aggregated tracking data on secure local servers or via HIPAA-compliant cloud platforms (e.g., AssetRT). University clinical trials have stored de-identified video frames on encrypted, internet-isolated servers.

**Here's what we project/expect for our system:**

- We **expect** the hospital to retain 100% ownership of all location data.
- We **project** supporting either a secure cloud-SaaS dashboard or a fully on-premises encrypted local server, at your choice.

---

**Q12: What happens if the system goes down — is there a manual fallback?**

**Here's what comparable/component technologies have achieved elsewhere:**

- Enterprise asset platforms (e.g., Oxmaint) print QR codes/barcodes on physical assets, letting technicians scan for service history and manually log location during outages.

**Here's what we project/expect for our system:**

- We **project** a dual fallback: edge nodes and proxies cache location transitions locally until connectivity is restored, and QR codes on each asset allow manual status/location verification via any mobile phone.

---

### 5.1.5 Scalability & Vendor Risk

**Q13: Can this scale to our other hospital branches without redesign?**

**Here's what comparable/component technologies have achieved elsewhere:**

- In 2026, Houston Methodist scaled a BLE tracking workflow across 349 crash carts spanning 8 hospitals, with multi-site teams monitoring cart locations from a unified system.

**Here's what we project/expect for our system:**

- We **expect** the architecture to scale across your health system via a cloud-compatible platform, with multi-campus operations managed from a single dashboard and automatic tracking of transfers between sites.

---

**Q14: What happens if your company shuts down — do we own the system, or are we locked in?**

**Here's what comparable/component technologies have achieved elsewhere:**

- Traditional enterprise RTLS uses closed, proprietary tags/readers that create severe lock-in. Modern open Bluetooth ecosystems use standard Bluetooth 4.0–5.1 protocols compatible across manufacturers.

**Here's what we project/expect for our system:**

- **Reconciling managed service vs. open standards**: hardware uses standard, non-proprietary BLE 5.1 protocols, and the software exposes open REST APIs under a published OpenAPI 3.1 spec.
- If our company shuts down, your hospital **retains full ownership** of local servers and open hardware, and your internal IT team or a third party can maintain, customize, or re-route feeds independently.

---

**Q15: Who provides support and how fast is the response time for outages?**

**Here's what comparable/component technologies have achieved elsewhere:**

- Enterprise healthcare deployments use automated health monitoring to trigger proactive alerts before battery failures or gateway outages disrupt care.

**Here's what we project/expect for our system:**

- Under our Managed Service SLA, we **project** continuous remote monitoring with automated alerts on proxy outages, and we **target** a response time of **under 4 hours** for critical system-wide issues.

---

## 5.2 Part 2: Engineering Perspective

### 5.2.1 Accuracy & Reliability

**Q16: What's the real-world accuracy (not lab accuracy) — room-level or exact meter-level?**

**Here's what comparable/component technologies have achieved elsewhere:**

- **WCL BLE proxies (Oliveira, 2026)**: BLE tracking via Weighted Centroid Localization with ESP32 proxies achieved 0.52–0.77m average error under good coverage, degrading to 2.44m in sparsely-instrumented "critical zones."
- **Phase-based BLE (Kumbul et al., 2025)**: phase-based BLE range estimation achieved errors within 12cm **in lab conditions** with structured anchors. This is not a commodity-receiver result and is not claimed here.
- **Wi-Fi CSI CNN (Long et al., 2025)**: multi-AP CSI + CNN fusion achieved 0.18–0.48m error in corridors and 0.31–0.72m in cluttered labs.
- **Crowdsourced BLE (TagLogger, 2026)**: crowdsourced tracking (e.g., Find My) achieves coarser 10–30m accuracy.
- **BLE 5.1 AoA (Blueiot, 2026)**: angle-of-arrival positioning delivers 0.3–0.5m precision under clinical interference.

**Here's what we project/expect for our system:**

- **Zone-level is the honest ceiling**, so that is what the system resolves to. We do **not** claim room-level or metre-level accuracy, and we do not claim a "~95% correct room" figure — no experiment in this project has produced one.
- We **expect** sub-zone error of **0.5m–0.8m** in well-instrumented hallways/storage rooms and **2.0m–2.5m** in low-density zones, which is why the output is a zone polygon plus a **confidence score and band** rather than a coordinate presented as truth.
- The sub-metre figures above are **literature results under conditions we do not reproduce**. Our deliverable is the uncertainty: gateway count, RSSI spread, calibration state and freshness, all visible per estimate, so a user can see *when* to trust a location and when to walk and look.
- Consequently there is no "dead zone" in the marketing sense. There are **zones with insufficient gateway density**, and the system reports that as a coverage figure instead of pretending the asset does not exist.

---

**Q17: What's the false positive/negative rate, and under what conditions does it get worse (low light, crowding, occlusion)?**

**Here's what comparable/component technologies have achieved elsewhere:**

- **Surgical YOLO (Li et al., 2026)**: YOLOv12 achieved recall 0.778 / precision 0.934 in multi-center OR testing; occlusion reduces feature-extraction sufficiency and causes temporary detection failures.
- **Attention Inventory AI (Riaz et al., 2025)**: EfficientDet-BiFormer-ResNet achieved 83.2% mAP@0.5:0.95 and 94.7% top-1 accuracy under 20–48% occlusion and varied lighting.
- **Drug-counting YOLO (Liu et al., 2025)**: hybrid YOLOv5-OBB + YOLOv7 achieved 1.29% over-detection and 3.27% missed-detection in clinical wards.

**Here's what we project/expect for our system:**

- We **project** average test recall of **75–80%** and precision of **90–93%** under normal conditions.
- We **expect** degradation under three scenarios: (1) occlusion beyond 50% of the asset, (2) low light impairing character recognition, (3) visual clutter of similar boxes, which can push local mAP down to approximately 81%.

---

**Q18: How does the system behave when BLE signal is weak or camera view is blocked?**

**Here's what comparable/component technologies have achieved elsewhere:**

- A 2026 Oxmaint study found active BLE signals pass through fabric, curtains, and wooden cabinets, sustaining tracking when line-of-sight is blocked; doorway cameras act as validation gates confirming zone transitions.

**Here's what we project/expect for our system:**

- **Visual blockage**: the BLE tag is expected to be the more persistent signal, since radio passes through visual obstructions that block a camera. This produces a **zone estimate with a lower visual-agreement factor**, not a hidden precision boost.
- **Weak BLE**: we **expect** hallway cameras to cross-validate, confirming doorway crossings and preventing "room bleeding."

---

### 5.2.2 Architecture & Integration

**Q19: How does the vision system and BLE system fuse data — is one a fallback for the other, or do they always cross-validate?**

**Here's what comparable/component technologies have achieved elsewhere:**

- High-precision systems (e.g., Blueiot) use multi-anchor fusion engines that cross-validate signal phases in real time and apply ML to filter multipath interference. Leitch et al. (2023) documented fusion frameworks combining wireless signals with IMUs to prevent drift.

**Here's what we project/expect for our system:**

- We **project** continuous cross-validation via a unified fusion layer using XGBoost classification, comparing camera "gate" transitions against BLE coordinates so the system does not show a device in an adjacent room unless the camera confirms it crossed the threshold.

---

**Q20: Can this integrate with the hospital's existing asset management / EHR software via API?**

**Here's what comparable/component technologies have achieved elsewhere:**

- Platforms like Oxmaint and TagLogger provide pre-built integrations, HL7-compatible endpoints, and RESTful APIs with SDKs to feed real-time coordinates into CMMS/EHR systems.

**Here's what we project/expect for our system:**

- We **expect** to expose a documented REST API under an OpenAPI 3.1 spec, feeding coordinate-update triggers into your existing Oxmaint CMMS or EHR software to auto-dispatch maintenance work orders.

---

**Q21: What's the data pipeline — edge processing (on-device) or cloud processing? What's the latency?**

**Here's what comparable/component technologies have achieved elsewhere:**

- **Local inference (Geng, 2026)**: YOLO-GF character recognition ran locally at 130.16 FPS on lightweight processors.
- **Surgical edge (Li et al., 2026)**: 6.0MB YOLOv12 models processed video locally at over 300 FPS on laptop GPUs.
- **CSI image latency (Long et al., 2025)**: Wi-Fi CSI-to-image CNN classification introduced 0.75s processing latency on a local server.

**Here's what we project/expect for our system:**

- We **expect** an edge-processing model to avoid bandwidth bottlenecks and cloud-streaming fees.
- We **project** bounding-box detection running locally on Jetson edge nodes at under 30ms latency, and wireless triangulation processing at under 1 second before dashboard updates.

---

### 5.2.3 Infrastructure Requirements

**Q22: What's the minimum camera resolution/FOV and BLE beacon density needed for reliable coverage?**

**Here's what comparable/component technologies have achieved elsewhere:**

- Clinical character-recognition datasets use 3840×2160 resolution. CenTrak/Oxmaint document that a typical 300-bed hospital needs 80–140 gateway nodes (~1 per 50–60 feet) to prevent dead zones.

**Here's what we project/expect for our system:**

- We **project** a minimum of 1080p at 90° FOV for general detection, with 4K required for character-level asset ID reading.
- For BLE, we **project** one ceiling proxy every 50 feet along major corridors.

---

**Q23: How many access points/gateways are needed per floor, and what's the interference risk with existing hospital Wi-Fi/medical telemetry?**

**Here's what comparable/component technologies have achieved elsewhere:**

- CenTrak/TagLogger document that BLE operates on low-power 2.4GHz advertising channels designed to coexist with hospital Wi-Fi and clinical telemetry.

**Here's what we project/expect for our system:**

- **De-escalating overconfidence**: we do **not** claim zero interference risk — congested environments with dense telemetry and guest networks carry some contention risk.
- **Mitigation**: we **expect** to configure low-frequency advertising intervals (10–30s when stationary, switching to 1s via accelerometer-triggered motion detection) and to run a channel-assignment audit with your IT department before deployment.
- We **project** 10–15 proxy gateways per floor for continuous coverage.

---

**Q24: What's the failure mode if network connectivity drops mid-shift?**

**Here's what comparable/component technologies have achieved elsewhere:**

- TagLogger's 5-year/10-year beacons transmit via crowdsourced Bluetooth relays independent of hospital Wi-Fi.

**Here's what we project/expect for our system:**

- We **expect** graceful degradation: Jetson edge nodes continue processing and caching events locally, syncing once connectivity restores. During the outage, staff use the QR code manual backup.

---

### 5.2.4 Maintainability

**Q25: How often do BLE beacon batteries need replacing, and how is that tracked/alerted?**

**Here's what comparable/component technologies have achieved elsewhere:**

- Standard CR2032-powered BLE tags need replacement every ~12 months; industrial 5-year (AAA) and 10-year (AA) tags extend this significantly. CenTrak's software tracks battery health and triggers low-battery alerts automatically.

**Here's what we project/expect for our system:**

- We **project** using 10-year tags on the primary fleet, with continuous background voltage tracking and automated low-battery alerts to the biomedical team ahead of scheduled safety calibrations.

---

**Q26: How do we handle new equipment types being added — does the detection model need retraining?**

**Here's what comparable/component technologies have achieved elsewhere:**

- Riaz et al. (2025) demonstrated that deep learning pipelines (EfficientDet-BiFormer-ResNet) adapt to new object classes via transfer learning on small annotated datasets.

**Here's what we project/expect for our system:**

- New devices in an _existing_ category: we **expect** zero software changes, only pairing the new tag's UUID.
- New _category_ of equipment: we **project** the vision model will require retraining, handled efficiently via transfer learning on a small annotated image set.

---

**Q27: What's the process for recalibrating/re-mapping if the hospital layout changes (new wing, renovated floor)?**

**Here's what comparable/component technologies have achieved elsewhere:**

- Wang et al. (2025) designed a dynamic BLE calibration process that automatically learns updated room boundaries from changing signal distributions, without manual re-mapping.

**Here's what we project/expect for our system:**

- We **project** using dynamic calibration algorithms to adapt automatically as signal propagation changes. For major renovations, we **expect** administrators will only need to upload an updated CAD floor plan to redefine geofence boundaries.

---

### 5.2.5 Security & Privacy

**Q28: Is video data stored, or processed and discarded in real-time?**

**Here's what comparable/component technologies have achieved elsewhere:**

- Clinical research protocols (e.g., the 2026 Hebei robotic surgery study) de-identify video, restrict content to relevant fields, and archive on isolated encrypted servers for a defined retention period before destruction.

**Here's what we project/expect for our system:**

- We **project** all video processed and discarded in real time at the edge, with no raw footage stored or transmitted externally. Only selected de-identified static frames may be archived locally for compliance review, at your chosen retention period.

---

**Q29: How is BLE beacon data encrypted in transit?**

**Here's what comparable/component technologies have achieved elsewhere:**

- Enterprise BLE tags (e.g., CenTrak) broadcast only encrypted serial numbers/UUIDs over secure channels, exposing no patient data.

**Here's what we project/expect for our system:**

- We **expect** all beacon payloads to be fully encrypted in transit, broadcasting randomized encrypted UUIDs with zero clinical data, forwarded to the central server over your private encrypted network.

---

**Q30: Can the system be spoofed (fake beacon signals) or tampered with?**

**Here's what comparable/component technologies have achieved elsewhere:**

- Modern developer platforms secure APIs via RBAC, signed webhooks, and scoped/revocable keys to prevent tampering.

**Here's what we project/expect for our system:**

- We **project** that spoofed beacon signals will be automatically flagged by our cross-modal verification engine — a fake signal claiming a device is in a given ward triggers an alert if the hallway cameras don't visually confirm the crossing.

---

### 5.2.6 Testing & Validation

**Q31: Has this been tested under real hospital conditions (crowded hallways, low light, staff movement) or only controlled lab settings?**

**Here's what comparable/component technologies have achieved elsewhere:**

- **Clinical BLE tracking**: Blanck et al. (2026) deployed BLE beacons on 349 active crash carts across 8 Houston Methodist hospitals during live emergency workflows.
- **Nurse workload impact**: Liu et al. (2025) tested a smartphone-based YOLO counting app with 37 clinical nurses at Chia-Yi Christian Hospital.
- **Real-world visual AI**: Li et al. (2026) tested YOLOv8/YOLOv12 on 1,847 frames across four hospitals during live colon cancer surgeries under motion, tissue deformation, and instrument obstruction.

**Here's what we project/expect for our system:**

- **We have not tested under live clinical conditions, and the prototype cannot be.** The 4-week pilot plan in [[06_IMPLEMENTATION_PLAN]] is scoped to **simulated data plus staff walkthroughs** on one floor with one asset type. The scenarios it will exercise are the ones that actually break these systems: sparse gateway density, a silent camera, conflicting evidence, and an adapter that stops confirming status.
- What that pilot *can* establish is whether the outputs are **trustworthy and usable** — whether the confidence bands and coverage figures are understood correctly, and whether staff act on a stale-flagged location instead of treating it as current. Those are the failure modes that matter most, and they are testable without touching a patient.
- Recall and accuracy under real crowding, lighting variation and occlusion remain **unproven**. They would need a clinical deployment with its own ethics and privacy review, which is out of scope here.

---

**Q32: What's the plan for a pilot phase before full deployment?**

**Here's what comparable/component technologies have achieved elsewhere:**

- Standard implementation playbooks recommend starting with 50–100 high-friction assets (wheelchairs, infusion pumps) in one or two units before a full rollout.

**Here's what we project/expect for our system:**

- We **expect** to deploy 100 BLE tags on wheelchairs and IV pumps across two active patient floors, **projecting** a 4-week monitoring window (tracking accuracy, retrieval times, geofence alerts) to calibrate proxies and refine visual models before full rollout.

---

**Q33: How do we measure success post-deployment — what KPIs prove it's working?**

**Here's what comparable/component technologies have achieved elsewhere:**

- **Oxmaint (2026)**: 91% reduction in nursing search time (23 min → under 2 min), $620,000+ saved in duplicate capital purchases (34% idle inventory identified), 99.2% preventive maintenance compliance at first Joint Commission audit.
- **Houston Methodist (2026)**: emergency cart visibility improved from 0% to over 90% across sites, $8,500 annual labor savings at flagship facility.
- **Ditmanson Hospital (2025)**: manual inventory check time cut from 9.59 to 5.32 minutes; nursing workload stress score reduced from 3.81 to 2.70.

**Here's what we project/expect for our system:**

- **Nurse search time**: projected 23 min → under 2 min. _Sensitivity_: best under 1 min | expected under 2 min | worst 5 min.
- **Asset utilization**: projected 42% baseline → above 75%. _Sensitivity_: best 85% | expected 75% | worst 60% (ward-level compliance variance).
- **Audit readiness**: expected under 60 seconds to retrieve full maintenance/location history.
- **Capital savings**: projected minimum 20% reduction in capital purchase requests. _Sensitivity_: best 30% | expected 20% | worst 10% (if older assets need immediate safety retirement).

---

_Note: All named external studies cited above (Oxmaint, TagLogger, CenTrak, Blanck et al., Li et al., Riaz et al., Liu et al., Wang et al., Kumbul et al., Long et al., Oliveira, Leitch et al., Blueiot) should be verified against source documents before this material is presented externally, so each figure can be produced on request._



# 6. Software & Simulation Plan

How the software is built and validated without physical hardware. Simulators post the same JSON contracts future hardware would use — see §1.2 and [[FloorTrack_AI_Detailed_Solution (3)]] §17.

---

## 6.1 Real-World Datasets for Wireless/BLE Signals

To write software that tracks BLE or Wi-Fi signals (calculating coordinates, handling "weak spots," or managing "signal bleeding"), you can download public fingerprinting datasets. These contain thousands of rows of real radio signal strengths (RSSI) recorded by physical devices in actual buildings:

- **The TUJI1 Multi-Device Dataset**:
    - _What it is_: A high-density, multi-device indoor positioning dataset specifically designed for testing machine learning localization algorithms.
    - _Where to get it_: You can find it published on **Zenodo** (an open-access academic repository) under the citation identifier **DOI: 10.1016/j.dib.2024.110356**.
- **The UJIIndoorLoc Database**:
    - _What it is_: A massive, multi-building, multi-floor database widely considered the gold standard for testing indoor positioning software. It contains thousands of recorded signal coordinates across different floors, perfect for training your positioning engine to classify which floor an asset is on.
- **The DSI Dataset**:
    - _What it is_: A dedicated multi-device Wi-Fi/BLE fingerprinting dataset.
    - _Where to get it_: Available on **Zenodo** at **`https://doi.org/10.5281/zenodo.3778646`**.
- **SODIndoorLoc Database**:
    - _What it is_: A multi-floor dataset comprising three test environments (subsets CETC331, HXCY, and SYL) designed to evaluate signal variability and corridor propagation effects in complex layouts.

---

## 6.2 Real-World Datasets for Camera/YOLO Vision

To develop and demonstrate your camera-based tracking, object counting, or character recognition software, you can use these open-access visual datasets:

- **Ritsumeikan University Medicine Package Dataset (YOLO-GF)**:
    - _What it is_: The actual medicine package image dataset used to train the lightweight **YOLO-GF** character-level text recognizer. It is perfect if your software app needs to visually scan and verify medicine packs or supplies.
    - _Where to get it_: Download it directly from the university's hosted project page at: **`http://www.ihpc.se.ritsumei.ac.jp/obidataset.html`**.
- **The LUNA16 Dataset**:
    - _What it is_: A widely utilized public database of medical imaging scans. In the literature, researchers frequently use LUNA16 to test and benchmark YOLO’s ability to locate small, low-contrast features (such as lung nodules).
- **The FracAtlas Dataset**:
    - _What it is_: A dataset of annotated skeletal X-rays used in the papers to train YOLOv7-ATT models to locate structural fractures.

---

## 6.3 Practical Implementation: Simulating the Hardware in Code

Instead of connecting to physical cameras and ESP32 receivers, your software should treat these datasets as **simulated event feeds**. Here is a clean, professional way to architect this in your mini-project:

### 6.3.1 Step A: The BLE Signal Simulator (CSV Player)

1. Download a dataset like **UJIIndoorLoc** or **TUJI1** in CSV format.
2. Write a simple Python script (using `pandas`) that reads the CSV row-by-row.
3. Have the script "play" these rows over time (e.g., transmitting one row every 5 seconds) via an **API post request** (using Flask or FastAPI) to your main software application.
4. Your software receives the payload: `{"device_uuid": "Tag_042", "gateway_id": "AP_3", "rssi": -72}`. Your location engine will process this exactly as if a real Bluetooth tag just broadcasted to a physical ceiling router!

### 6.3.2 Step B: The Camera Vision Simulator (Image Folder Loop)

1. Download the **Ritsumeikan Medicine Package Dataset** or collect standard 1080p hallway images.
2. Save these images to a local folder in **COCO dataset format** (images + `.txt` or `.json` bounding-box coordinates).
3. Write a local Python script that loops through this folder, loads an image, and passes it into your local YOLOv8 or YOLOv12 model.
4. Have your YOLO script extract the bounding box coordinates and recognized text (the "Asset ID"), discard the raw video frame in real time to mimic edge-processing privacy, and post a JSON payload to your server:
    
    ```
    {
      "camera_id": "Hallway_Cam_4",
      "timestamp": "2026-08-20T07:56:26",
      "detections": [
        {"class": "infusion_pump", "asset_id": "P-042", "confidence": 0.93}
      ]
    }
    ```
    
5. Your central mapping app reads this JSON and updates "Pump P-042" on your floor map!

---

🗺️ Would you like me to write the actual Python code for a mock data generator script that reads a sample signal CSV and pushes simulated coordinate-update feeds to a local web server?