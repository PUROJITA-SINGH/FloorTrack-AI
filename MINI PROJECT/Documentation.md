# FloorTrack AI â€” Hospital Asset Intelligence System
## Project Overview & Software Scope Document (v1.1)

**Project:** FloorTrack AI (formerly "Aura-Fusion IPS")  
**Category:** Software-only hospital asset intelligence prototype  
**Domain:** Healthcare Technology Â· IoT Â· Asset Management  
**Version:** 1.1  
**Date:** 2026-09-05  
**Document purpose:** Unified project overview, personal role definition and explicit software scope boundaries.

**v1.0 â†’ v1.1 â€” Revision log:**

| # | Finding | Change |
|---|---|---|
| 1 | Project name was inconsistent across files ("Aura-Fusion IPS" vs "FloorTrack AI") | Canonical name set to **FloorTrack AI**; "Aura-Fusion IPS" retained once as the prior working name |
| 2 | No document metadata header â€” reviewers could not tell version, date or scope principle | Added metadata block + scope-principle callout matching the documentation-pack standard |
| 3 | Overview and Scope Document were two documents merged into one file with no clear boundary | Explicit `#` part numbering and `---` separators added so the two parts can be split later |
| 4 | "90% cheaper", "under two minutes" and "accurate room-level mapping" stated as goals the prototype could not support | Restated as tagged targets `[T]` in Â§1.4; the 90% figure removed entirely |
| 5 | "Nearly an hour per shift", "lose a tenth of their equipment", "30% more equipment" presented as flat facts | Attributed to literature as ranges, with a note that none are this project's measurements |
| 6 | Role section described YOLO26, YOLO-GF, a CNN display reader, phase multilateration, XGBoost and BiFormer in the present tense, implying they were built | Reframed as simulated inputs or documented future adapters; cited performance figures removed from the success list |
| 7 | Availability was never mentioned, so the goal implied location was sufficient to decide an asset was usable | Â§1.2 and Â§1.5 now state the location/availability separation and that it is enforced in the schema |
| 8 | "Anti-hoarding" framing throughout, plus assertions about departments hoarding out of fear | Replaced with neutral surplus/deficit framing matching the rule the software itself enforces |
| 9 | No statement anywhere that a silent sensor must not change any asset's state | Added to Â§1.5 and Â§2.2.8 as a testable condition |

> Scope principle: Build the intelligence layer for real. Simulate the physical sensors honestly. Never simulate the software decision-making.

---

# 1. Project Overview

## 1.1 Problem Statement

Movable medical equipment â€” wheelchairs, beds, infusion pumps, telemetry monitors â€” is not being lost so much as becoming unfindable. A ward holds more than its target because nobody can see what the rest of the hospital already has, so the same device is simultaneously "missing" from one unit and idle in another. The literature estimates unmonitored fleets at roughly 30â€“42% utilisation, with departments over-purchasing or over-renting 20â€“30% beyond clinical demand, and nurses losing somewhere between 20 and 55 minutes per shift searching. **All of these are literature-derived figures, not measurements from this project** â€” see Â§1.6.

Two consequences matter for the design. First, this is a *distribution* problem, not a theft problem, so the system reports surplus and deficit without attributing either to a person or a team. Second, the equipment is present but unlocatable, which means the goal is not surveillance but an honest answer to "where is it, and how confident are you?".

## 1.2 Solution (4â€“5 lines)

We are building **FloorTrack AI** (working name "Aura-Fusion IPS"), a software system that fuses camera detections at hallway chokepoints with Bluetooth beacon signal processing. It accepts structured detections from existing cameras â€” asset category and printed identifier, plus the zone and direction of crossing â€” and Bluetooth readings from multiple receivers, which it combines into a zone-level location estimate. It maps every asset onto a live, searchable web application, tracks inventory against PAR levels using neutral surplus/deficit language, and surfaces a shortage indicator ahead of demand. Crucially, it reports a confidence band with every location and never presents a sensor's silence as evidence about an asset.

## 1.3 My Role (Software Only)

I am responsible for the software development of the FloorTrack AI project, focusing on the core pipelines, fusion algorithms, and integrations. My specific responsibilities include:

- **Implementing the Ingestion and Fusion Pipeline**: Accepting camera detections (asset category, printed identifier, zone, direction, detector confidence) and Bluetooth reading batches through versioned APIs, then fusing them with an explicit, inspectable confidence formula â€” not an opaque classifier. Zone assignment uses Weighted Centroid Localization over multi-gateway readings.
- **Designing the Uncertainty Model**: Every location carries a confidence score, a band word, freshness, and the evidence behind it. Sensor disagreement produces a named review state; sensor silence produces a coverage figure and nothing else.
- **Separating location from availability**: Sensors write where an asset is. A named user or an external workflow system writes whether it is usable, through a single write path enforced at the database layer. Neither is ever inferred from the other.
- **Designing Client & Administrative Workflows**: A searchable web-app map for floor nurses, neutral surplus/deficit alerts driven by ward-specific PAR levels, and a transparent shortage indicator over demand inputs.
- **Creating System Integrations**: Documented REST APIs under an OpenAPI 3.1 spec, with mock outbound adapters for communication and CMMS platforms such as Oxmaint.

**On the models named in earlier drafts of this section.** YOLO26 for category classification, YOLO-GF for character-level ID reading, a CNN display-reader, phase-based multilateration, XGBoost smoothing and BiFormer occlusion handling are all plausible techniques and are discussed in [[RESEARCH PAPERS]]. None of them is implemented in this prototype, and the v1.0 wording implied otherwise by describing them in the present tense as my responsibilities. In the prototype they appear as **simulated inputs or documented future adapters**. In particular, "over 130 FPS" and "under 30 ms latency" are cited research results from other people's hardware, not measurements of this system.

I am _not_ responsible for physical hardware installation, drilling ceiling tiles to mount ESP32 proxies, running cables, physically tagging medical equipment, or making business procurement decisions.

## 1.4 High-Level Goal

The goal of this project is to develop and demonstrate a working prototype of **FloorTrack AI**, an open-standards, software-only asset intelligence system that reuses infrastructure a hospital already has.

Restated as testable targets rather than promises. None of these has been measured yet:

- **[T]** Reduce nurse equipment search time from a literature-reported 20â€“55 minutes per shift toward under two minutes.
- **[T]** Reduce equipment held above ward PAR targets, and reduce unnecessary purchase or rental requests.
- **[T]** Deliver zone-level location accuracy with an inspectable confidence score, at a materially lower marginal cost than a dedicated RTLS reader network.
- **[T]** Reuse of installed infrastructure: no new cameras, no ceiling-mounted readers, no cabling in the MVP pilot zone.

The honest qualifier on the last one, which the previous wording ("zero new infrastructure to install") overstated: the design adds no cameras, readers or cabling, but it does require BLE gateways to be deployed and placed, plus a per-site walk-test calibration. A ward with no BLE coverage of its own is not a candidate for this prototype at all, so "software-only" describes the *positioning* stack, not the whole install. Our cost advantage is likewise a bottom-up estimate that excludes engineering, integration labour, and calibration. It is a hypothesis to test in a pilot, not a quoted price.

**"90% cheaper" is not a claim this prototype makes or can support** â€” the earlier version of this document did, and it was removed.

## 1.5 What Success Looks Like

Each item is a checkable condition, phrased so that "done" is not a matter of opinion.

- [ ] **Fusion works and is inspectable**: agreeing sensors raise confidence; disagreeing sensors produce a named review state with a reason and evidence links. No conflict is ever resolved silently.
- [ ] **Localisation returns a zone, not a false precision**: a zone-level estimate with quality factors and gateway count attached. A single-gateway reading yields no position at all, and a stale reading yields low confidence, rather than either producing a confident wrong answer.
- [ ] **Passive operation**: no manual scanning, barcode entry, or photographic task is required of clinical staff to keep the data fresh.
- [ ] **Availability is honest**: availability is set only by a named user or system, is never inferred from location, and decays to "unknown" when unconfirmed. A stale status cannot inflate an inventory count.
- [ ] **Sensor silence is handled correctly**: a healthy but silent camera produces a coverage figure and decaying confidence, and marks no asset missing.
- [ ] **Inventory and forecasting are neutral and reproducible**: PAR alerts use surplus/deficit wording with no individual attribution, and the shortage indicator is reproducible from stored inputs with its demand and supply figures printed.
- [ ] **APIs are documented and open**: a published OpenAPI 3.1 spec matching the implemented routes, with mock adapters for outbound integrations.
- [ ] **Scope held**: one floor and one asset type, or the overrun is declared rather than absorbed.

**Removed from this list in v1.1:** "low-latency edge performance â€” bounding-box detection under 30 ms, triangulation under 1 second." Those were cited figures from research hardware and could never have been verified against this prototype, which runs no detection model at all. Replacing them with the silence and availability criteria above is a deliberate trade: those are testable here, those were not.

---



# 2. Software Scope Document

**Project:** FloorTrack AI â€” Hospital Asset Intelligence & Inventory Management  
**Scope statement:** Explicit in-scope / out-of-scope boundaries for the software-only prototype

---

## 2.1 Introduction

This document defines the **software boundaries** for the FloorTrack AI mini-project. It explicitly states what the software will do (In Scope) and what it will not do (Out of Scope) to establish clear development boundaries and manage stakeholder expectations.

---

## 2.2 In Scope (What the Software Will Do)

The software system is responsible for executing the following core data pipelines, processing algorithms, and client-facing workflows:

### 2.2.1 Ingest Simulated Camera Detection Data

- The software will provide an ingestion endpoint to accept structured visual data payloads representing asset camera crossings.
- It will parse and normalize real-time JSON detection outputs (such as asset category classifications from **YOLO26** and character-level printed serial ID numbers read by **YOLO-GF**).
- It will accept simulated telemetry values (such as battery status or active alerts) extracted by a coupled display-reading Convolutional Neural Network (CNN).

### 2.2.2 Ingest Simulated Wireless Signal Data

- The software will expose endpoints to receive raw Bluetooth Low Energy (BLE) proximity and ranging metrics forwarded from distributed gateway nodes.
- It will ingest Received Signal Strength Indicator (RSSI) measurements as well as **phase-based signal measurements** captured by simulated ESP32 proxy nodes.

### 2.2.3 Process Cross-Modal Data Fusion (Fusion Engine)

- The system will run **Weighted Centroid Localization (WCL)** over readings from multiple gateways, using a log-distance path-loss model with site-recorded calibration constants, to produce a zone-level estimate with quality factors attached.
- It will compute an explicit, inspectable **confidence score** from the five named evidence terms and two penalties defined in [[02_TRD]] Â§4.5.3, and assign a band word. A single-gateway reading yields no position at all, and a stale reading yields low confidence, rather than either producing a confident wrong answer.
- It will cross-validate each Bluetooth-derived zone against camera doorway crossings, and raise a named review state when they conflict.
- **It will never derive a state from the absence of a sensor event.** There is no "not detected" input, and no confidence term rewards a sensor for staying quiet.
- Future adapters may add phase-based ranging or ML smoothing. Neither is in this prototype, and neither would change the rule above: the output is a zone estimate, and the confidence remains an uncalibrated score rather than a probability.

### 2.2.4 Searchable Interactive Map Dashboard

- The software will display a live, searchable web-app map representing the facility's floor plan.
- It will allow users to search for specific equipment by category or serial ID (e.g. "IV Pump P-042") and display its **zone**, a confidence band, and freshness on the map. Availability appears as a separate field with its source, not folded into the location marker.

### 2.2.5 PAR-Level Management and Neutral Imbalance Reporting

- The system will track inventory counts per ward, corridor, and clinical storage zone, broken down by availability value rather than by raw presence.
- It will compare usable counts against unit-specific **PAR-level thresholds** and raise a deficit alert when a ward falls below its minimum.
- It will identify zones holding surplus above target and rank transferable assets for a recommended transfer.
- **All output uses neutral wording** â€” "surplus", "deficit", "imbalance", "recommended transfer". The words "hoarding", "theft", "stolen" and "neglect" are rejected at write time by a check on alert titles and messages, and no view or export identifies an individual. See Â§2.5.

### 2.2.6 Alert Drafting and Human-Confirmed Dispatch

- The software will generate alerts for inventory deficits, surplus, coverage gaps, and expected asset boundary crossings.
- It will display active alerts in the central web UI dashboard and programmatically dispatch notifications to third-party communication channels (such as **Slack** or **Teams** webhooks).
- **Every redistribution or work order is a draft until a named person confirms it.** Nothing is dispatched autonomously, because the cost of an unconfirmed automated transfer to a clinical ward is far higher than the cost of a confirmation click.
- **It will not generate a missing-asset alert from an absence of sensor data.** A quiet camera produces a coverage figure. Alert titles and messages are screened against the prohibited-term list at write time.

### 2.2.7 OpenAPI Integration Endpoints

- The software will expose documented REST APIs designed under the **OpenAPI 3.1 specification**.
- It will support data outbound pushes to transmit live coordinate-update triggers and draft maintenance requests to a simulated CMMS platform (such as **Oxmaint**), for supervisor confirmation.

### 2.2.8 Simulated Data Playback Runners

- To enable hardware-free validation, the software will include local Python scripts that stand in for physical sensors.
- These runners will stream historical radio datasets (such as **TUJI1** or **UJIIndoorLoc**) and loop through image directories (such as the **Ritsumeikan Medicine Package Dataset**) to produce event streams in the same JSON shapes future hardware would post.
- They will post to the same versioned public endpoints the real system uses. **No runner writes to the database directly, and no runner can set an asset's operational status.**
- Named scenarios will include, besides normal movement and agreement: `camera_occlusion`, `ble_signal_bleeding`, `ble_tag_failure`, `unknown_asset`, `stale_gateway`, `shortage_surge`, `excess_inventory`, and â€” the two that matter most â€” **`camera_silent`** (a healthy camera that reports nothing, which must change no asset state) and **`status_never_confirmed`** (an availability source that stops reporting, which must decay to unknown and drop out of usable counts).
- Every scenario will have a recorded expected output, so a claim that conflict detection works is falsifiable rather than a narrative.

---

## 2.3 Two Rules the Software Enforces

These are stated here because they are the constraints most likely to be quietly violated by a later change, and both are enforced in code and schema rather than by convention.

### 2.3.1 Sensor silence produces no state

A camera that reports nothing, or a gateway that hears no tag, is **not evidence about any asset**. The prototype has no column, field or event type that can express "not seen", so no code path can derive a location, a status, or a missing-asset alert from an absence of rows. The only outputs of silence are a coverage figure and a decaying confidence.

This is worth stating plainly because the alternative is the single most damaging behaviour this system could have: alerts that staff cannot reproduce or explain, until nobody opens the dashboard.

### 2.3.2 Location and availability are separate facts

| Fact | Written by | Read as |
|---|---|---|
| Where the asset is | The fusion engine, from sensor evidence | A zone, a confidence band, and freshness |
| Whether the asset is usable | A named user or an external workflow system | An availability value, with its source and confirming time |

Neither is inferred from the other. Availability set by the ingestion path is rejected by a database trigger, and an availability value nobody has confirmed decays to `status_unknown` and leaves usable counts â€” because "nobody has said" is not "available".

The operational reason: a pump can be confidently located in Orthopaedics and simultaneously be in cleaning or awaiting a battery swap. Merging those two fields is how a tracking prototype turns into an inventory system reporting numbers nobody confirmed.

---

## 2.4 Out of Scope (What the Software Will NOT Do)

To maintain focus on software design and algorithm testing, the following physical, network, and production-level integrations are strictly excluded from this project's scope:

### 2.4.1 Hardware Procurement & Physical Installation

- No physical assembly, wiring, or mounting of wall cameras, Raspberry Pi servers, or ESP32 microcontrollers.
- No physical tagging of medical equipment with active BLE beacons or passive RFID labels.

### 2.4.2 Physical Camera & Network Configuration

- No camera lens alignment, physical calibration, or video feed troubleshooting.
- No network engineering (VLAN configuration, PoE switch setup, or wireless spectrum adjustments).

### 2.4.3 Active Battery & Tag Maintenance

- No physical collection, charging, or replacement of depleted CR2032 or lithium batteries inside the asset tag enclosures.

### 2.4.4 Production Hospital Information System (HIS) Integration

- The software will not connect to live, production hospital networks, clinical databases, or active electronic health record (EHR) systems.
- All integrations will run strictly within local, isolated testing sandboxes using simulated or public academic datasets.

### 2.4.5 Sub-Zone Localization

- The software will not calculate centimetre-level physical coordinates.
- The positioning output is bounded to **zone-level** estimates â€” "Ward 4A", "Orthopaedics" â€” with the number of receiving gateways, the quality factors and the calibration in use returned alongside it.
- No claim of room-level or clinical-grade accuracy is made. Zone-level is the honest ceiling for weighted-centroid methods on uncalibrated site data, and a deployment that needs clinical-grade certainty should buy a system designed for it.

---

## 2.5 Acceptance Criteria

| # | Criterion | Verification |
|---|---|---|
| AC1 | **Zero hardware requirement** | The entire software system runs locally on a single machine using simulated data streams |
| AC2 | **Fusion is inspectable** | Agreeing sensors raise confidence; disagreeing sensors produce a named review state with a reason and evidence links. No conflict is silently resolved |
| AC3 | **Search and map UI** | A user searches an asset ID and sees its zone on the floor plan, together with a confidence band and freshness |
| AC4 | **Neutral workflow alerts** | A ward below its PAR level raises an alert dispatched to a mock Slack/Teams endpoint, using surplus/deficit wording with no individual named |
| AC5 | **API compliance** | Documented endpoints comply with OpenAPI 3.1 and the published spec matches the implemented routes |
| AC6 | **Sensor silence is inert** | The `camera_silent` scenario leaves every asset's location, confidence band and availability unchanged, and produces only a coverage figure. Asserted negatively: no code path derives state from row absence |
| AC7 | **Availability is protected** | A status write from any source other than a named user or adapter is rejected; every accepted change leaves an audit row; an unconfirmed status decays to `status_unknown` and leaves usable counts |
| AC8 | **Forecast reproducibility** | The same demand inputs always produce the same shortage indicator, shown as a band with demand and usable supply printed beside it, never as a percentage-of-likelihood |
| AC9 | **Scope held** | The demonstration runs on one floor and one asset type, or any overrun is declared in writing |

---

# 3. Hardware Assumptions Document

**Project:** FloorTrack AI â€” Hospital Asset Intelligence & Inventory Management  
**Document ID:** 03_Hardware_Assumptions  
**Version:** 1.1  
**Date:** 2026-08-20  
**Document purpose:** Define the assumed physical-layer environment the software interfaces with, and the hardware responsibilities explicitly excluded from scope.

---

## 3.1 Introduction

This document outlines the **assumed hardware environment** that the FloorTrack AI software is designed to interface with. While this mini-project focuses **strictly on software** and utilizes **simulated data feeds** for validation, documenting these hardware physical-layer boundaries demonstrates how a real-world clinical deployment operates and highlights the software's structural compatibility with physical infrastructure.

---

## 3.2 Hardware Components (Assumed to Exist)

### 3.2.1 Camera System

- **Existing Optical Infrastructure**: The software assumes the availability of the hospital's pre-installed hallway security camera feeds. It does not require a new proprietary camera network.
- **Edge-Computing Nodes**: Each camera feed is assumed to be processed locally by a wall-mounted, low-power edge-computing processor (such as an **NVIDIA Jetson Nano or Orin**).
- **Edge Vision Pipeline**: The edge-computing nodes run highly optimized, lightweight single-stage object detectors (**YOLO26**) to classify asset types (e.g., "IV Pump"). A coupled character-level text recognizer (**YOLO-GF**) reads printed asset ID stickers/serial numbers on the equipment casing in real-time, while a display-reading CNN extracts telemetry directly from "dumb" medical screens. Bounding-box coordinate vectors and parsed ID strings are then packaged into JSON datasets to be sent to the server.

### 3.2.2 BLE Tags

- **Active Tracking Beacons**: High-mobility, high-value assets (such as ventilators, infusion pumps, wheelchairs, and specialized beds) are assumed to carry standard, off-the-shelf **active BLE beacons** (costing $8 to $25 per tag).
- **Motion-Responsive Broadcasting**: To optimize battery life and mitigate the tag-maintenance overhead of dead batteries, tags are assumed to utilize built-in accelerometers. They run a dual-state advertising interval: transmitting at a low-frequency long-sleep interval (every 10â€“30 seconds) when stationary, and automatically triggering high-frequency 1-second pings when motion is detected.
- **Battery Lifecycle**: The system assumes the use of industrial-grade enclosures such as 5-Year Tags (powered by 2x AAA lithium batteries) or 10-Year Tags (powered by 2x AA batteries) rather than low-end consumer tags.
- **Passive & Paper-Thin Alternatives**: Low-mobility, low-cost assets (such as surgical trays, therapy kits, and linens) are assumed to carry passive **RFID stickers** (costing $0.10 to $2 each) or high-contrast, waterproof **QR codes** instead of battery-powered beacons.

### 3.2.3 BLE Receivers / Gateways (Ceiling Nodes)

- **Hybrid Receiver Grid**: The system assumes the presence of a decentralized, low-cost receiver grid. This consists of compact, battery-powered or ceiling-mounted **ESP32 microcontrollers functioning as BLE proxies** (costing ~$4 per node).
- **Enterprise Integration**: These ESP32 proxies are deployed alongside the facility's existing enterprise Wi-Fi Access Points (e.g., Cisco Meraki, Aruba, or Juniper Mist) and utilize **Bermuda BLE integration** to capture signal packets.
- **Central Gateway Coordination**: The distributed proxies scan for beacon packets and forward the signal data to a centralized local **Raspberry Pi server** or a secure local cloud hosting the tracking backend.

---

## 3.3 Interface Assumptions

- **API Telemetry Transmission**: The software receives all hardware events via standard REST APIs (using Flask or FastAPI) or real-time protocols like MQTT or WebSockets.
- **Normalized Telemetry Payloads**:
    - **Wireless Feed**: The ESP32 proxy gateways transmit standardized JSON payloads containing the asset's Bluetooth MAC address/UUID, the receiving proxy's unique identifier, the Captured Signal Strength (RSSI), and phase-based signal measurements: `{"device_uuid": "Tag_042", "gateway_id": "AP_3", "rssi": -72}`.
    - **Visual Feed**: The Jetson edge camera nodes transmit JSON payloads containing the recognized asset category, the parsed alphanumeric serial ID, bounding-box parameters, and the camera's gateway ID: `{"camera_id": "CAM_West_04", "asset_type": "IV_Pump", "serial_id": "P-042", "timestamp": "2026-08-20T09:25:38Z"}`.
- **Clock Synchronization**: To support temporal data fusion (associating a visual camera crossing with a wireless BLE coordinate shift), all cameras, proxies, and servers are assumed to have synchronized system clocks (via NTP) operating in UTC.

---

## 3.4 Operational Assumptions

- **Continuous Telemetry Stream**: The hardware operates continuously in the background, passively logging location events and channel metrics without requiring manual intervention, barcodes, or active photo-taking by busy clinical nurses.
- **No Infrastructure Configuration by Software Team**: The software team is not responsible for setting up local servers, calibrating physical proxy positions, mapping floor plan CAD files, or wiring physical cameras.
- **Simulated Data Substitution**: For the prototype validation phase, all hardware network feeds are replaced by a **Simulated Data Generator**. This runner scripts historical, physical-layer radio databases (such as **TUJI1**, **UJIIndoorLoc**, **DSI**, or **SODIndoorLoc**) and loops through medicine-packaging visual datasets (like the **Ritsumeikan University Medicine Package Dataset**) to mimic live physical hardware.

---

## 3.5 Accuracy & Environment Assumptions

- **RF Signal Instability**: The physical hospital environment is highly complex and dynamic, presenting concrete walls, heavy metal surgical machinery, and elevator shafts that cause **multipath propagation and shadow fading**.
- **Calibration Is Site-Specific and Mandatory**: Weighted Centroid Localization is only as good as the constants behind it. `tx_power`, the path-loss exponent and gateway coordinates must be established per site by a walk-test survey, with fit residuals reported. **Uncalibrated WCL produces an estimate, not a measurement** â€” so the prototype labels its constants as site-simulated and reports "zone-level estimate from N gateways".
- **Resolution Ceiling**: Plain RSSI tracking has a coarse error range of several metres. WCL across multiple gateways improves that materially, but the honest output of this prototype is a **zone**, not a room and not a 0.5â€“0.8 m coordinate. Any sub-metre figure in a vendor literature review describes that vendor's calibrated, structured deployment â€” not this system.
- **Phase-Based Ranging Is a Future Adapter**: Studies report centimetre-scale accuracy for phase or angle-of-arrival methods in controlled settings. That is **not** an assumption this software makes. Those figures come from lab conditions with structured anchor arrays, and none is reproduced by an ESP32-class receiver. Phase data is accepted per-reading and validated against a gateway's declared capabilities, but no centimetre claim is made.
- **Visual Occlusion Is Expected, Not Solved**: Cameras lose line of sight constantly â€” staff walking past, sheets draped over wheelchairs, privacy screens. Research on attention-based detectors reports high detection rates under partial occlusion in curated datasets; that is not a hospital. The prototype therefore treats occlusion as a reason to **fall back to Bluetooth and lower confidence**, not as a problem the vision model solves. No occlusion-percentage performance claim is made.
- **Digital Map Degradation**: Floor plans drift. Renovations, department moves and new partitions break the zone geometry the positioning depends on. The database must support re-uploading floor definitions, and the system must treat a stale map as a *degraded* condition â€” reduced confidence in affected zones â€” rather than silently reporting positions against an outdated polygon set.

---

## 3.6 Out of Scope (Hardware Responsibilities)

The software project strictly excludes the physical layer, meaning the team is **not responsible** for:

- Mounting, wiring, or supplying PoE power to the ESP32 proxies and edge-computing cameras.
- Configuring camera angles, adjusting focal lengths, or troubleshooting network packet routing.
- Proactively monitoring, swapping, or recycling depleted CR2032 or AAA lithium batteries on physical asset tags.
- Diagnosing component failures (such as a blown proxy microcontroller or a severed camera cable).

---

## 3.7 Impact on Software Design

Because the physical layer presents these real-world constraints, the software must be architected defensively:

- **Device Heterogeneity Tolerance**: Since different cheap tag brands and receiver chips record signal strengths differently, the localization engine must parse normalized data formats and use machine learning classifiers (like XGBoost) to "smooth out" hardware-induced signal drift.
- **Cross-Modal Verification**: The system must run a bidirectional verification loop. If a camera feed is physically blocked (occluded), the active BLE tag acts as a fallback to maintain room tracking. Conversely, if a BLE signal bounces off a metal elevator shaft and bleeds through a concrete wall, the hallway camera acts as a validation gate (verifying if the asset actually crossed the threshold).
- **Graceful Network Degradation**: If network connectivity drops mid-shift, the local NVIDIA Jetson edge nodes must cache recognized events locally and push them to the central server once the connection is restored, utilizing manual QR code scans as a fallback during active outages.

---

## 3.8 Summary

This document defines the hardware boundaries for the FloorTrack AI tracking architecture. By explicitly detailing how the edge-computing cameras, active BLE tags, and ESP32 proxy nodes behave physically, we ensure that our software coreâ€”including the localization algorithms, database schemas, and data fusion layersâ€”is fully compatible with real-world clinical constraints.

---







# 4. Software Architecture

**Project:** FloorTrack AI â€” Hospital Asset Intelligence & Inventory Management  
**Document ID:** 04_Software_Architecture  
**Version:** 1.1  
**Date:** 2026-08-20  
**Document purpose:** Define the layered software architecture, module responsibilities, data flow and technology stack.

## 4.1 Overview

This document describes the software architecture of FloorTrack AI, an open-standards, multi-modal asset tracking and inventory management system. This architecture programmatically fuses lightweight, edge-based computer vision at hallway chokepoints with high-density, off-the-shelf wireless coordinate triangulation [107].

---

## 4.2 High-Level Block Diagram

The diagram below illustrates how raw telemetry flows from physical and simulated endpoints, through specialized processing pipelines, into the central **Fusion Engine** for cross-modal validation, and finally reaches client interfaces, alerting channels, and enterprise integration platforms.

```
+---------------------------------------------------------------------------------+
|                                SIMULATION LAYER                                 |
|  [UJIIndoorLoc / TUJI1 / DSI / SODIndoorLoc]   [Ritsumeikan Medicine Package]   |
|               (CSV Signal Player)                      (Image Folder Loop)      |
+------------------------------------+----------------------------+---------------+
                                     |                            |
                                     v                            v
+------------------------------------+---+    +-------------------+---------------+
|       WIRELESS SIGNAL PIPELINE         |    |            EDGE-VISION PIPELINE           |
|                                        |    |                                           |
|   +--------------------------------+   |    |   +-----------------------------------+   |
|   | Active BLE Beacons ($8-$25)    |   |    |   | Hallway Cameras (Existing)        |   |
|   +---------------+----------------+   |    |   +-----------------+-----------------+   |
|                   |                    |    |   +-----------------+-----------------+   |
|                   |                    |    |   +-----------------+-----------------+   |
|                   v (RF Signals)       |    |                     v  [SIMULATED]       | 
|   +---------------+----------------+   |    |   +-----------------+-----------------+   |
|   | ESP32 Proxies / Bermuda BLE  |   |    |   | Simulator emits camera events     |   |  
|   |  [SIMULATED: no real radio]  |   |    |   |  - Category + serial string       |   |  
|   +---------------+----------------+   |    |   |  - Bounding box, timestamp        |   |
|                   |                    |    |   +-----------------+-----------------+   |
|                   v (JSON: tag UUID,   |    |                     |                     |
|                   | gateway_id, rssi)  |    |                     |                     |
+-------------------+--------------------+    +---------------------+---------------------+
                     |                                               |                     
                     v (MQTT / WebSockets / HTTP POST)               v (HTTP POST / JSON Payload)
                     v (MQTT / WebSockets / HTTP POST)               v (HTTP POST / JSON Payload)
+-------------------+-----------------------------------------------+---------------------+
|                                                                                         |
|   +---------------------------------------------------------------------------------+   |
|   |                           API DATA INGESTION LAYER                              |   |
|   |    - Ingests gateway readings (tag UUID, gateway_id, rssi[, phase])             |   |
|   |    - Ingests positive camera events (zone, category, serial, bbox, ts)          |   |
|   +---------------------------------------+-----------------------------------------+   |
|                                           |                                             |
|                                           v                                             |
|   +---------------------------------------+-----------------------------------------+   |
|   |                        FLOORTRACK FUSION CORE                                   |   |
|   |    - Weighted Centroid Localization over multi-gateway readings                 |   |
|   |    - Explicit confidence score + band (no silent guess)                         |   |
|   |    - Cross-validates zone estimate vs camera doorway crossings                  |   |
|   |    - Sensor silence -> coverage figure only, never a state change               |   |
|   +---------------------------------------+-----------------------------------------+   |
|                                           |                                             |
|                                           v                                             |
|   +---------------------------------------+-----------------------------------------+   |
|   |                          CENTRAL SQL DATABASE SCHEMA                            |   |
|   |    - Stores zone-level location state, confidence band, freshness               |   |
|   |    - Stores operational status separately, with source + audit history          |   |
|   |    - Maintains PAR levels and geofence boundaries; no "not seen" record         |   |
|   +---------------+-----------------------------------------------+-----------------+   |
|                   |                                               |                     |
+-------------------|-----------------------------------------------|---------------------+
+-------------------|--------------------+    +---------------------|---------------------+
                     |                                               |
                     v (REST APIs / WebSockets)                      v (Trigger Alerts)
+-------------------+--------------------+    +---------------------+---------------------+
|                                        |    |                                           |
|   +--------------------------------+   |    |   +-----------------------------------+   |
|   | Searchable Mobile Web App Map  |   |    |   | Neutral Surplus / Deficit Alerts  |   |
|   |   - Shows zone, band, freshness|   |    |   |   - Deficit alerts (usable < min) |   |
|   |   - Nurse search, [T] target   |   |    |   |   - Slack/Teams draft, human OK   |   |
|   +--------------------------------+   |    |   +-----------------+-----------------+   |
|                                        |    |                     |                     |
|                                        |    |                     v (OpenAPI 3.1 REST)  |
|                                        |    |   +-----------------+-----------------+   |
|                                        |    |   | Oxmaint CMMS / EAM Platform       |   |
|                                        |    |   |   - Draft work order for review   |   |
|                                        |    |   +-----------------------------------+   |
+----------------------------------------+    +-------------------------------------------+
```

---

## 4.3 Main Software Modules

The system is composed of several discrete, highly optimized software modules that interact asynchronously [108, 109, 112].

### 4.3.1 API Data Ingestion Layer
*   **Wireless Ingestion Sub-Module**: Exposes REST endpoints and WebSocket/MQTT brokers to ingest raw Bluetooth Low Energy packets broadcasted by mobile beacons ($8â€“$25 each) and relayed via distributed ceiling-mounted ESP32 proxy nodes ($4 each) [108, 110, 112]. The ingested payload contains the asset tag's UUID, the gateway receiver ID, the signal strength (RSSI), and phase-based link-layer metrics [110].
*   **Optical Ingestion Sub-Module**: Receives real-time visual events pushed from local NVIDIA Jetson edge nodes mounted throughout the hallways [108, 109]. It parses JSON event payloads containing identified asset categories, character-level serial IDs, and timestamp coordinates [109].

### 4.3.2 Localization & Positioning Module
*   **Weighted Centroid Localization (WCL) Engine**: Resolves raw RSSI values using a weighted center-of-mass formula based on receiver geometry to establish zone-level position coordinate estimates [53, 110].
*   **Phase-Based Ranging Adapter (future)**: Accepts optional link-layer phase or angle-of-arrival readings per gateway, validated against that gateway's declared capabilities. Studies report centimetre-scale accuracy for phase/AoA methods in controlled settings with structured anchor arrays [37, 110] â€” **those results do not transfer to commodity receivers**, and no accuracy figure from them is claimed here.
*   **Device-Heterogeneity Handling**: Signal variation across tag brands and receiver chips is real [110, 66]. In this prototype it is addressed by reporting the gateway count, RSSI spread and calibration used alongside every estimate, and by lowering confidence when few gateways agree â€” rather than by an ML filter that would be opaque and untestable.

### 4.3.3 Fusion Core (Cross-Modal Fusion Engine)
*   **Cross-Modal Verification Loop**: Compares the BLE-derived zone against camera doorway crossings [115]. On conflict â€” for example a signal-bleed estimate placing an asset in a room it cannot have left â€” the engine records a named review state listing the candidate causes, and retains the last known zone with a stale flag. A human resolves it. The engine does not decide which sensor is wrong, and it does not silently accept the stronger-looking reading.
*   **No-Absence Rule**: The fusion core has no input for "not detected" and no output derived from one. A camera that reports nothing produces a coverage figure for the affected zones and lets confidence decay on staleness. This is enforced at the schema level â€” there is no column that could hold such a state.

### 4.3.4 Interactive Mapping & User Dashboard
*   **Searchable Web-App Map**: Renders an interactive 2D layout of the hospital floor plan [112]. It supports search queries (e.g. "wheelchair" or "ventilator") and highlights the asset's zone with a confidence band and freshness [112]. Devices that stop reporting are shown with their **last heartbeat time**, which is what establishes whether a device is alive; last asset detection is a separate value, because a camera in a quiet corridor is healthy and simply has nothing to report.
*   **Asset History Module**: Logs where each asset has been, with the evidence behind each change, so administrators can audit asset history across departments [3]. **It is not a per-person route tracker** â€” there is no actor column in the movement history, and there is no view that resolves a movement to an individual.

### 4.3.5 Inventory Control & Automated Workflows Engine
*   **PAR-Level Inventory Manager**: Continually tallies room-specific and ward-specific assets, cross-referencing counts against dynamic ward-specific PAR thresholds [112].
*   **Predictive Shortage Modeler**: Processes upcoming patient admission forecasts and active operating room schedules, calculating local equipment demand to forecast localized inventory shortages 24 to 48 hours in advance [112].
*   **Surplus / Deficit Alert Dispatcher**: Triggered when usable inventory violates a ward's PAR levels, in either direction [112]. It formats and dispatches notification webhooks to Slack or Microsoft Teams, naming the surplus or deficit zone and the asset type. Wording is screened against a prohibited-term list at write time, and no alert identifies an individual â€” a ward can be shown to hold more than its target, but not told it is at fault.

### 4.3.6 OpenAPI Integration Layer
*   **Oxmaint CMMS Connector**: Formats outbound coordinate updates and triggers automated preventive maintenance work orders directed to the Oxmaint platform when equipment exceeds operational usage limits [112, 151]. All interfaces comply with the OpenAPI 3.1 specification [142, 151].

### 4.3.7 Hardware Simulation & Playback Module
*   **CSV Signal Player**: A simulated database loop that reads rows of radio fingerprints sequentially from open positioning datasets (TUJI1, UJIIndoorLoc, DSI, or SODIndoorLoc) and posts them to the API Ingestion Layer [172].
*   **Visual Frame Emulator**: Iterates through image folders (e.g., the Ritsumeikan Medicine Package dataset) to mimic live, edge-processed camera streams [173].

---

## 4.4 Data Flow

Data moves sequentially through the system to ensure that raw physical-layer inputs are translated into reliable clinical actions:

1.  **Tag Advertising & Video Capture (Physical/Simulation Layer)**:
    *   *BLE Route*: Active tags on mobile assets broadcast BLE advertising frames at motion-responsive intervals (every 1 second when moving via accelerometer triggers, sleeping to 10â€“30 seconds when stationary) [111, 116]. Off-the-shelf ESP32 proxies capture these packets [108].
    *   *Vision Route*: Hallway cameras capture standard 1080p security video feeds [108, 154].
2.  **Edge Processing** *(the prototype replaces this stage with a simulator)*:
    *   *BLE Route*: In deployment, ceiling-mounted ESP32 nodes would run BLE scanning firmware and report RSSI, optionally with phase metrics [108, 110]. **In this prototype, the ESP32 layer is simulated** â€” a generator produces readings in the documented batch shape. No ESP32, no firmware, no radio.
    *   *Vision Route*: In deployment, on-site edge processors would run an asset detector plus character-level OCR and discard raw video immediately, transmitting only parsed text and bounding boxes [108, 109, 138]. **In this prototype, a simulator emits the same JSON event shape, including bounding boxes and OCR-string fields. No model runs, and the throughput figures quoted from the cited OCR literature are not measurements of this system.**
3.  **Data Transport**:
    *   Both pipelines transmit telemetry to the centralized local Raspberry Pi server via MQTT, WebSocket, or HTTP POST protocols [108, 112, 172].
4.  **Signal Conditioning & Raw Positioning**:
    *   The Localization Module processes the BLE batch: all gateways that heard the tag, in one request [110]. It converts RSSI to a distance estimate using a log-distance path-loss model with site-recorded constants, weights those distances inversely, and computes a weighted centroid [110, 53]. The result is mapped to a zone polygon, returned with the gateway count, the RSSI spread and the calibration in use. A single-gateway reading is stored as evidence and yields no position at all, because a weighted centroid over one gateway returns that gateway's own coordinates.
5.  **Multi-Modal Fusion Validation (Fusion Engine)**:
    *   The central engine runs the cross-modal verification loop [111]. The zone estimate is compared with recent camera chokepoint crossings [115]. If they align, confidence rises. If they conflict (e.g. an estimate placing a device inside a concrete-walled OR with no matching doorway crossing), the engine records a **named review state** with the evidence behind it [115]. It does not decide which sensor is wrong â€” a human resolves that.
    *   **Absence of a crossing is not evidence.** If the camera reports nothing, the fusion loop takes no action on the asset. It updates the floor's coverage figure and lets the asset's confidence decay on staleness. There is no code path from "no camera event" to a position or an alert.
6.  **Database Recording & State Evaluation**:
    *   The validated zone, category, identifier, confidence band and evidence links are logged into the central database.
    *   **Availability is recorded separately.** It is written only through the operational-status endpoint by a named user or external system, with its own history and expiry. It is never derived from the position above, and an unconfirmed value drops out of usable counts.
    *   The Inventory Control Engine runs PAR-level comparisons against usable counts [112].
7.  **Client Presentation & Alert Triggering**:
    *   The Web App UI pulls database records, updating the interactive mapping floor plan with zone markers showing a confidence band and freshness [112].
    *   If a ward's usable count falls below its PAR threshold, the imbalance module triggers a web-request alert [112]. This pushes a neutral surplus/deficit notification to Slack/Teams, and forwards an OpenAPI 3.1 work-order to Oxmaint for a supervisor to dispatch a transport technician [112, 151]. Every redistribution is a draft until a person confirms it.

---

## 4.5 Technology Stack

The FloorTrack AI technology stack leverages highly efficient, open-source libraries, lightweight neural networks, and standard networking protocols detailed across the project's source materials [108, 109, 110, 112].

### 4.5.1 Edge-Vision Stack (referenced in literature â€” **not built**)
The project is software-only. No model below is trained, deployed or benchmarked here; the camera pipeline is fed by a **simulator** that emits the same JSON payload shape a real detector would. These are named only because the cited work uses them, and the FPS/occlusion figures quoted are *those papers' results, not ours*.
*   **NVIDIA Jetson Nano / Orin / AGX Orin**: Embedded platforms commonly used for on-site camera processing [4, 108, 52]. Deployment target only.
*   **YOLO26 (YOLOv26)**: Single-stage detector cited in the literature for asset-class recognition [4, 109]. **Not implemented here.**
*   **YOLO-GF**: Character-level OCR for printed asset IDs, reported by its authors at high throughput [109, 114]. **Not implemented here.**
*   **EfficientDet-BiFormer-ResNet-18**: Detector plus bi-level routing attention with a triplet-loss embedding space, reported to tolerate heavy occlusion in lab settings [52, 111]. **Not implemented here; its occlusion tolerance is not claimed for this prototype.**
*   **YOLOv8 & YOLOv12**: Lightweight detectors cited for display and item-parsing work [2, 23, 109]. **Not implemented here.**

### 4.5.2 Wireless Signal Stack (Hardware & Firmware)
*   **ESP32 Microcontrollers**: Cheap ($4 each) microchips deployed as distributed ceiling-mounted Bluetooth proxies [108, 53].
*   **Bermuda BLE**: Open-source integration firmware used by the ESP32 proxies to scan, filter, and report BLE signal packets [108, 53].
*   **Home Assistant**: Open-source automation platform running on the Raspberry Pi server to coordinate raw receiver feeds [108, 53].
*   **Raspberry Pi Server**: Decentralized local server hosting the open-source Bermuda BLE positioning backend [108, 53].

### 4.5.3 Backend & API Stack *(suggested, not explicitly in sources)*
*   **Python 3.12**: The primary system programming language, implied by the use of PyTorch, pandas, and XGBoost machine learning libraries [110, 172].
*   **FastAPI**: A high-performance, asynchronous Python web framework used to expose API endpoints under the OpenAPI 3.1 specification to handle concurrent HTTP POST data streams from Jetson and ESP32 nodes [142, 151, 172].
*   **PostgreSQL with PostGIS**: A robust SQL database system with geographical spatial extensions, highly suited for indexing real-time 2D physical floor coordinates and defining geofence polygonal boundaries.

### 4.5.4 Frontend & Map Stack *(suggested, not explicitly in sources)*
*   **React.js**: A component-based JavaScript UI library used to build the responsive client mapping dashboard and administrative portal.
*   **Leaflet.js / Mapbox GL JS**: Interactive mapping libraries used to render a 2D SVG or raster CAD floor plan as a coordinate space for plotting **zone-level** asset markers with confidence bands. Room-level overlays are not produced by this prototype.

### 4.5.5 Communication Protocols & Webhooks
*   **MQTT (Eclipse Mosquitto)**: Pub/sub messaging suited to streaming high-frequency gateway readings into the ingestion queue *(suggested, not explicitly in sources)*. The MVP contract is the HTTP batch endpoint; MQTT is optional transport, not a requirement.
*   **WebSockets**: Optional push channel for live map updates [112]. Polling over the documented REST endpoints is sufficient for the MVP.
*   **Slack & Microsoft Teams Incoming Webhooks**: Used to dispatch neutral surplus/deficit alerts to unit teams [112]. Messages are **drafts requiring human confirmation** before any transfer or work order is actioned.
*   **OpenAPI 3.1**: The REST API specification standard used to document and secure gateways between FloorTrack and third-party systems like Oxmaint [142, 151].

### 4.5.6 Datasets (Simulation & Validation)
*   **TUJI1 Multi-Device Dataset** (Zenodo, DOI: 10.1016/j.dib.2024.110356): High-density multi-device BLE signal database used to drive the RSSI simulator [170].
*   **UJIIndoorLoc / DSI / SODIndoorLoc**: Multi-floor Wi-Fi and Bluetooth databases used to shape simulated signal propagation across complex layouts [170].
*   **Ritsumeikan Medicine Package Dataset**: Optical dataset used to shape simulated image frames for the camera-event simulator [171].
*   **Status quo**: These datasets feed **simulators only**. No model is trained on them and no accuracy figure in this document is measured against them.



# 5. Functional Requirements

**Project:** FloorTrack AI â€” Hospital Asset Intelligence & Inventory Management  
**Document ID:** 05_Functional_Requirements  
**Version:** 1.1  
**Date:** 2026-08-20  
**Document purpose:** Normative "shall" requirements traced to the modules defined in Â§4.3.

## 5.1 Requirement Table

| ID | Requirement | Module | Ref |
|---|---|---|---|
| FR1 | The system shall accept categorized asset detection events as JSON payloads via `POST /api/v1/events/camera`, where each event is a **positive observation** of an asset in a zone at a timestamp | Ingestion | [109] |
| FR2 | The system shall accept a character-level asset serial ID string on the camera event as metadata supplied by the detector, treating it as an unverified claim subject to identifier matching against `asset_identifiers` | Ingestion | [109] |
| FR3 | The system shall not derive any asset state from display, device-telemetry or screen-error extraction; no such pipeline exists in this prototype | Ingestion | [109] |
| FR4 | The system shall accept a **batch** of Received Signal Strength Indicator (RSSI) readings for one tag at one timestamp via `POST /api/v1/events/ble`, with every hearing gateway in a single `readings[]` array | Ingestion | [110] |
| FR5 | The system shall accept optional per-reading phase or angle-of-arrival values, treat them as unsupported until validated against the reporting gateway's declared capabilities, and shall never persist a position that depends solely on them | Ingestion | [110] |
| FR6 | The system shall compute a zone-level location estimate using Weighted Centroid Localization over readings from all gateways that heard a tag, and shall return the gateway count and quality factors with the result | Localization | [110] |
| FR7 | The system shall record the site calibration constants in use (`tx_power`, path-loss exponent, gateway coordinates) and label them as uncalibrated where no walk-test survey exists | Localization | [110] |
| FR8 | The system shall accept optional per-reading phase or angle-of-arrival values, validate them against the reporting gateway's declared capabilities, and shall not claim sub-metre accuracy from them | Localization | [110] |
| FR9 | The system shall cross-validate the BLE-derived zone against camera doorway crossings and, on conflict, record a named review state with a reason and evidence links rather than silently choosing a zone | Fusion | [111, 115] |
| FR10 | The system shall derive no asset state â€” location, confidence band or availability â€” from the absence of a sensor event, and shall expose a coverage figure for zones it cannot currently vouch for | Fusion | [111, 115] |
| FR11 | The system shall display a live, searchable digital map of the facility floor plan in a web application interface | Dashboard | [112] |
| FR12 | The system shall show an asset's zone, confidence band and freshness when a user searches by identifier, and shall render availability as a separate field with its source and confirming time | Dashboard | [112] |
| FR13 | The system shall display location history for any selected asset, with the evidence behind each change and with no per-person route attribution | Dashboard | [3, 45] |
| FR14 | The system shall track inventory counts per ward, corridor and clinical storage zone, broken down by availability value, and shall exclude assets whose availability is unconfirmed | Inventory | [112] |
| FR15 | The system shall raise a deficit alert when a ward's usable equipment count falls below its configured PAR-level threshold | Inventory | [112] |
| FR16 | The system shall identify zones holding surplus above target and rank transferable assets for a recommended transfer, using neutral wording and naming no individual | Inventory | [112, 45] |
| FR17 | The system shall screen every alert title and message against a prohibited-term list at write time, rejecting "hoarding", "theft", "stolen", "neglect" and individual names | Alerts | [112] |
| FR18 | The system shall set operational status only through `POST /api/v1/assets/{asset_id}/operational-status`, by a named user or workflow adapter, with a reason and an audit row, and shall decay an unconfirmed status to `status_unknown` | Availability | [112] |
| FR19 | The system shall expose REST API endpoints that comply with the OpenAPI 3.1 specification to support external data integrations | Integration | [112, 142] |
| FR20 | The system shall submit maintenance work-order payloads to a third-party CMMS platform (such as Oxmaint) for supervisor confirmation, and shall not dispatch any work order autonomously | Integration | [112, 151] |
| FR21 | The system shall provide a local data generator that streams simulated signal events from public radio datasets to the public ingestion endpoints, without writing to the database directly | Simulation | [172] |
| FR22 | The system shall provide named failure scenarios including `camera_silent` and `status_never_confirmed`, each with a recorded expected output | Simulation | [173] |

**Revision note (v1.1).** FR1â€“FR5 were rewritten alongside FR7, FR8, FR10, FR13, FR16â€“FR18 and FR20â€“FR22. The removed requirements â€” FR on XGBoost smoothing, BiFormer occlusion counting, analytical multilateration coordinates, room-level highlighting, trajectory playback, screen-reader CNN telemetry, and hoarding alerts â€” described techniques or capabilities this prototype does not have. FR4's former per-gateway RSSI wording is now the batch contract in [[02_TRD]] Â§5.3: one request per tag per timestamp, all hearing gateways in `readings[]`.

## 5.2 Requirement Grouping

| Group | Requirements | Verification approach |
|---|---|---|
| **Ingestion** | FR1â€“FR5 | Contract tests against simulator payloads |
| **Localization** | FR6â€“FR8 | Replay datasets; compare to ground-truth zone labels; check a single-gateway reading produces no position |
| **Fusion** | FR9â€“FR10 | Injected-conflict suite; assert a review state, not a silent guess; assert silence changes nothing |
| **Dashboard** | FR11â€“FR13 | Manual UI walkthrough against acceptance criterion AC3 |
| **Inventory & Alerts** | FR14â€“FR17 | PAR scenario tests; webhook receipt verification; prohibited-term write-time test |
| **Availability** | FR18 | Negative test that a non-user, non-adapter source is rejected; staleness sweep test |
| **Integration** | FR19â€“FR20 | OpenAPI 3.1 spec validation; mock CMMS contract test; assert no autonomous dispatch |
| **Simulation** | FR21â€“FR22 | Zero-hardware boot test on a clean machine; recorded expected outputs |

