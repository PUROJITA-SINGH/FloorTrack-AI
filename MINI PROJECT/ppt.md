# FloorTrack AI — Pitch Deck Script (v1.1)
## 12-Slide Verbal Presentation Script

**Project:** FloorTrack AI — Hospital Asset Intelligence & Inventory Management  
**Category:** Software · Healthcare Technology · IoT  
**Version:** 1.1  
**Date:** 2026-09-05  
**Document purpose:** Spoken-word script for a 12-slide pitch deck. Each section maps 1:1 to one slide.  
**Evidence rules:** Canonical claims discipline is [[FloorTrack_AI_Detailed_Solution (3)]] §3.2. Every figure below is tagged `[L]` literature-derived, `[T]` project target, or `[M]` measured against a recorded test case. There are currently **no `[M]` figures**, because the validation harness has not been run; the slide that previously implied otherwise is rewritten as `[T]`.  
**Presenter note:** Read the tags aloud as language: `[L]` → "studies report", `[T]` → "our target is", `[M]` → "we measured". Never upgrade a tag while speaking. If asked "is this measured?", the honest answer for every number in this deck today is "that one is literature, that one is a target" — and saying so is more credible than the number was worth.

**v1.0 → v1.1 — Revision log:**

| # | Review finding | Change |
|---|---|---|
| 1 | No title, metadata or framing — impossible to tell if this was the script for the current project or an earlier draft | Metadata header + presenter note added |
| 2 | Unverified statistics stated as flat facts in the spoken script | Every figure tagged `[L]` / `[T]` / `[M]` with a spoken-language rule |
| 3 | Slide 12 had a word broken across two lines ("into he / alth networks") | Line-break artifact repaired |
| 4 | Slide headings were bare "SLIDE 1"–"SLIDE 12" with no descriptive titles | Each slide given a descriptive title so the deck can be navigated without the script |
| 5 | Slide 11 claimed four completed validation results from "hundreds of simulated edge cases" with no logs | Rewritten as the validation plan with `[T]` outcomes. Presenting planned tests as completed results was the single worst claim in the deck |
| 6 | "Ninety percent cost reduction" spoken as an achieved or established figure, three times | Reframed as a cost-model projection with its assumptions named, once |
| 7 | "Room-level tracking" claimed as a delivered capability | Changed to zone-level estimates, which is what the prototype produces |
| 8 | "Confident operational decisions" — confidence was never defined and read as certainty | Changed to "confidence-scored, explainable" and the band vocabulary added |
| 9 | Narrative framed a department as hoarding out of fear | Reframed as a neutral distribution problem; also aligns with the no-attribution rule the software itself enforces |
| 10 | Availability never mentioned, so the audience assumed location implies usable | Slide 4 now states the location/availability separation explicitly |

> Scope principle: **We simulate the sensors, never the software.**

---

## SLIDE 1 — Opening & Hook

Good morning, everyone. Thank you for being here.

Let me start with a question: how much time does a hospital nurse spend on an average shift looking for equipment? Published studies put it somewhere between twenty and fifty-five minutes — the estimates vary a lot, because it depends on how you measure. Not treating patients. Not monitoring vitals. Just searching.

Today I want to show you FloorTrack AI — a hospital asset intelligence platform that uses the cameras and infrastructure a hospital already has. Our cost model puts it far below a legacy RTLS installation, and I'll be specific about what that model assumes. The core idea is turning imperfect sensor data into decisions a nurse can trust: ones that say how confident the system is, and what it does not know.

Let us dive in.

---

## SLIDE 2 — The Phantom Shortage Story

Picture this: it is 2 PM. A nurse needs an infusion pump for a patient. The pump exists — it is on the same campus. But she has no way to know which ward holds it, so she starts walking.

Zoom out, and this is a distribution problem, not a theft problem. Departments hold more than their target because nobody can see what the rest of the hospital already has. Each ward is behaving reasonably on its own; the system as a whole is misallocated.

The result is what the literature calls a phantom shortage: a unit that says "we're out" while equipment sits unused two floors away. Studies estimate unmonitored fleets run at roughly thirty to forty-two percent utilisation, and that departments over-purchase or over-rent somewhere around twenty to thirty percent beyond clinical demand. Those are estimates from other institutions, not our measurements — but the mechanism is one I have never seen a hospital solve by writing on a whiteboard.

And notice what makes this hard: the equipment is not lost. It just isn't findable. That distinction drives everything we built.

---

## SLIDE 3 — Why Every Existing Option Fails

Hospitals have tried to solve this for years. Every existing option trades one weakness for another.

**Manual tracking** — clipboards, barcode scans — depends on nurses stopping their work. When the shift gets busy, the data stops, and the data was never complete anyway.

**Legacy RTLS** — ceiling-mounted infrared or ultra-wideband — is accurate and expensive. Vendors quote somewhere in the hundreds of thousands to over a million per facility, depending on size. Not many hospitals have that capital available for an equipment-visibility problem.

**Single-sensor systems** fail in ways that are easy to underestimate. Bluetooth bleeds through walls and floors, so "Ward 4A" may really be the ward next door. Cameras miss assets behind sheets, curtains, or a member of staff walking past — which is most of a busy corridor.

And here's the failure mode I think is most damaging: most of these systems show you a dot without telling you how much to trust it. A system that is confidently wrong is worse than one that admits uncertainty, because a nurse who is misled does not just lose time — she stops trusting the whole screen.

What the field is missing is not another sensor. It's a layer that cross-checks the sensors against each other, shows its confidence, and says plainly when it does not know.

---

## SLIDE 4 — Introducing FloorTrack AI

That is what we built. **FloorTrack AI** — a hospital asset intelligence platform.

It takes camera detections and Bluetooth signal readings through versioned APIs, and fuses them into one location estimate that carries its own confidence. The key design decision: when the two sensors disagree, it says so and gives the likely causes — a dead tag, signal bleed, an occlusion, an unregistered asset — instead of quietly picking one and moving on.

There is a second decision that matters just as much, and it's one a lot of demos skip. **We keep location and availability as two separate facts.** Knowing a pump is in Orthopaedics tells you nothing about whether it's cleaned, charged, or out of service. So sensors write location, and people or existing systems write availability. The system never guesses one from the other — because if it inferred "ready to use" from "seen on this floor", it would hand a nurse an unusable machine with a confident green dot.

Four things it does:

- **Find** — search an asset on a live floor plan, see its zone and a confidence band.
- **Balance** — track ward-level inventory and flag surplus and deficit in neutral language.
- **Predict** — forecast a shortfall eighteen to forty-eight hours ahead from admission and surgery demand.
- **Act** — push alerts to Slack, Teams, or work-order systems, always requiring a human to confirm.

And the honest scope statement: **we simulate the sensors, never the software.** This is a software-only prototype. The signals are synthetic, but the contracts, the localisation, the fusion logic, the conflict engine and the dashboards are real code running live — the same JSON shapes future hardware would post.

---

## SLIDE 5 — The Five-Stage Pipeline

Here is how it works — five stages.

**Ingest.** Camera detections and Bluetooth readings enter through versioned REST APIs — the same contracts whether the source is physical hardware or a simulator. A camera event is always a positive observation: the asset was seen, here, at this moment. There is deliberately no such thing as a "not seen" event.

That sounds like a small design choice, and it is the one I'd defend hardest. If the system could record absence, it would start inferring movement from silence, and then it would start generating missing-equipment alerts that staff cannot reproduce or explain. Within a week of those, nobody opens the dashboard. So when a camera goes quiet, our honest output is a coverage figure — *this is the fraction of the floor I can currently vouch for* — and a confidence that decays with staleness. We don't know where the asset is, and we say so.

One thing this forces, which is easy to get backwards: we can't tell "the camera is broken" from "the corridor was empty" by looking at detections, so devices report a heartbeat that says nothing about assets. Liveness is judged on that alone. A quiet camera shows as *online, nothing seen* — not as a fault — and only a device that stops reporting entirely goes offline.

**Localise.** Bluetooth readings from multiple gateways are combined by Weighted Centroid Localization. The output is a zone — "Ward 4A", "Orthopaedics" — not a false centimetre coordinate. And this depends on calibration: the path-loss constants are site-specific, so we report quality factors and gateway spread alongside the zone, and claim zone-level accuracy, not room-level.

**Fuse.** Cross-validate camera doorway passes against Bluetooth with a five-term confidence formula and two penalties. When they agree, confidence is high. When they conflict, it flags a sensor disagreement with a named cause instead of silently guessing.

**Reason.** Validated locations drive PAR-level monitoring, neutral imbalance scoring, and a shortage indicator up to forty-eight hours ahead. That indicator is a shortfall ratio — demand versus projected usable supply — not a probability. We print both numbers so a supervisor can disagree with it.

**Act.** Output goes to a live map, to communication platforms, and to maintenance work orders — with a supervisor confirming every redistribution.

---

## SLIDE 6 — Five Differentiators

Five things set us apart.

**One: It tells you when not to trust it.** Confidence bands, freshness on every marker, and a named reason whenever sensors conflict. The goal isn't to look certain; it's to be right about how certain it is.

**Two: It knows what silence means.** A silent sensor produces a coverage figure, never a missing-asset alert. This is a deliberate constraint, and it's the difference between a tool a ward adopts and one they route around.

**Three: Location and availability are separate.** Sensors locate; people and existing systems declare usability. A confidently located pump in cleaning is not a pump you can hand to a patient.

**Four: Neutral, unit-level language.** No department is labelled a hoarder — the alert text is checked at write time against a prohibited-term list, so it can't drift into accusation. Reporting is unit-level only; there's no per-person tracking, because a system that watches staff movements doesn't survive contact with a hospital.

**Five: Everything is inspectable.** Every score carries its inputs. Every alert links to the evidence that produced it. OpenAPI 3.1, no vendor lock-in, and the calibration constants recorded rather than hidden.

FloorTrack AI turns imperfect sensor data into decisions a nurse can check.

---

## SLIDE 7 — Users & Research Insight

We serve three front-line roles.

**Floor nurses.** Studies put search time between twenty and fifty-five minutes a shift `[L]`. They do not need a dashboard. They need a five-second answer and a clear reason to trust it.

**Unit supervisors.** They manage inventory with whiteboards and local knowledge. They need facility-wide visibility without becoming the person who accuses a colleague of hoarding.

**Biomedical engineers.** They miss preventive-maintenance windows because they can't find the device. That's a patient-safety issue, not just an inventory one.

Three findings from our research shaped the product.

**One:** unmonitored fleets are estimated to run at thirty to forty-two percent utilisation `[L]`. The assets are already paid for and already idle.

**Two:** the literature on passive indoor sensing is consistent about the failure modes — Bluetooth bleeds across rooms and floors, vision is blind behind curtains and sheets, and every deployed system degrades as buildings are renovated and maps drift.

**Three, and this is the one we built around:** no tracking system in the literature reports a *calibrated confidence*. They report accuracy, or they report a vendor figure, or they report nothing. In an environment where the sensors genuinely are unreliable, the honest uncertainty is the product.

Which gives us a simple test for our own software: if we cannot show you why it believes what it believes, it is decoration.

---

## SLIDE 8 — Market Opportunity

The hospital RTLS market is projected to reach roughly $5.9 billion by 2030 `[L]`. Our segment is the mid-sized hospital, and the emerging-market portion of it.

Three things have shifted at once.

Hospitals already run cameras in their corridors. BLE tags now cost single-digit to low-tens of dollars. Edge inference runs on inexpensive processors. `[L for prices — we'd re-quote these at pilot]`

Against that, legacy RTLS is quoted in the hundreds of thousands to over a million per facility `[L]`.

Here's our cost model, stated with its assumptions rather than as a headline `[T]`. For a 200-bed hospital tracking 800 assets: we assume zero new cameras, BLE tags in the $8–25 range, a small number of ESP32-class receivers in the low tens of dollars each, and no ceiling-reader infrastructure. Against legacy TCO ranges of roughly $380,000 to $820,000 over three years, we model under $100,000.

I'll flag what that number is not. It is a bottom-up parts estimate on our architecture. It excludes our engineering and integration labour, the cost of the walk-test calibration we require per site, and the maintenance of a floor map that will drift as the hospital is renovated. So treat it as a target to test in a pilot, not a quote. The honest version of the claim is: *we believe the marginal cost of adding visibility is far lower than installing a dedicated RTLS network — and that is a hypothesis worth testing, not a proven fact.*

What makes it a real software business is that we're not selling the tags. The value — and the defensibility — is in the fusion, the confidence model and the workflow layer. Hardware is the reason someone can start; software is why they'd stay.

---

## SLIDE 9 — Competitive Positioning

The landscape splits three ways.

**Legacy RTLS vendors** — CenTrak, Stanley, Zebra and others — own the high end. They have real deployments, clinical references and hospital-grade hardware. Their weakness is cost and lock-in: proprietary readers, proprietary tags, and a contract that makes the data theirs.

**Manual methods** — whiteboards, clipboards, QR scanning — are cheap and honest. Their weakness is that the data is only as good as the moment someone remembers to update it, which is under load exactly when it matters.

**Phone-based scanning apps** sit in between. Useful for audit, but they ask staff to stop and point a camera at a drawer.

FloorTrack AI occupies a different position: **an open intelligence layer for hardware the hospital already owns.** We are not claiming to replace a legacy RTLS installation for a hospital that needs one — for a trauma centre with room-level clinical certainty, they may be right to buy it. We are aimed at the far larger number of hospitals whose problem is inventory visibility and budget, not clinical-grade positioning.

That's a narrower claim, and I'd rather make it accurately than make it larger.

---

## SLIDE 10 — Competitive Moat

Five things, and I'll be honest about which are hard to copy.

**One: The evidence discipline itself.** The rule that a silent sensor produces a coverage figure and nothing else — that's not a feature someone can bolt on later. It's an architectural constraint we chose at the schema level: there is no column in our database that can represent "we didn't see it," so no future developer can accidentally build the missing-asset alert we refuse to ship. Most competitors would find that constraint annoying. We think it's the product.

**Two: The separation of location from availability.** Structurally enforced in the database — a trigger rejects any availability write that doesn't come from a named user or a named system. A simulator can't set it even by accident.

**Three: Explainability as a requirement.** Every score carries its terms, every alert links its evidence, the prohibited-word check runs at write time. If it can't be explained, it doesn't ship.

**Four: Passive adoption.** No scanning, no forms, no new ward workflow. If staff have to do something extra, the data decays and the system dies. Our privacy stance is part of this: unit-level reporting, no per-person trails, bounded retention. That's how you get staff participation.

**Five: Open architecture.** Full OpenAPI 3.1, documented contracts, no lock-in. If a hospital replaces us, they keep their data and their history.

Our cost advantage is real but it is table stakes — competitors will match the hardware pricing. It's in the first four that we think the defensibility lives.

---

## SLIDE 11 — Validation Results & Honest Caveat

This is the slide I most want to get right, because it's where prototypes usually overclaim.

So: how do we know this works? Right now, we know what it *should* do, and we have a harness that will tell us. It has not been run yet.

I want to be precise about that, because I'd rather say "we haven't measured it" than win a slide with a number I can't defend when a judge asks how it was obtained.

Here is the validation we have specified, and what each test would demonstrate if it passed.

**Conflict detection.** Inject disagreements — BLE says one ward, camera says a non-adjacent one. Target: every injected conflict is flagged, each with a named cause. This is a correctness test against seeded labels, so a clean pass would be meaningful.

**Confidence behaviour.** Agreement should land in the high band, conflict should degrade it, stale evidence should grey out. We're testing that the formula responds correctly, not that it's calibrated — we have no ground truth to calibrate against yet.

**Sensor silence.** The test we care about most. A healthy camera that reports nothing must leave every asset's location and status untouched and produce only a coverage figure. We assert this negatively: there is no code path from absence to state change. If that test failed, I would not present the product.

**Availability integrity.** A status write from any source other than a named user or adapter must be rejected, and every status change must leave an audit row.

**Forecast reproducibility.** Same inputs, same indicator, every time — with demand and usable supply printed beside the figure.

Our prototype metrics, when they exist, will be software-pipeline metrics against seeded data. They will show the logic is sound. They will not show clinical-grade accuracy, and I'd be suspicious of any team that claimed otherwise from a simulated dataset.

---

## SLIDE 12 — Roadmap & Close

Our path forward, and I'll be straight about what's proven and what isn't.

**Now — software.** A one-floor, one-asset-type prototype. Cameras and Bluetooth through real APIs, fused location with confidence bands, the availability workflow, a searchable map, and a validation harness with recorded expected outputs. Small scope on purpose: the thing we're proving is that an honest-confidence tracker works end to end, and that's easier to prove on one floor than on eleven.

**Next — a controlled pilot.** Four weeks in a 100–300 bed hospital. The measurement that matters is nurse search time, not dashboard engagement. We also need the walk-test calibration that turns our zone estimates into defensible ones, and the real hospital will tell us where our signal model is wrong. I expect it to be wrong somewhere.

**Then — integration.** CMMS and cleaning-system connectors so availability comes from real systems instead of people typing it. That is when the location/availability separation stops being a design argument and starts paying for itself.

**Then — scale.** More floors, more asset types, health networks.

What would make this succeed is not a better model. It is a hospital willing to let us measure honestly, including the parts that don't work.

FloorTrack AI. We would rather show you an accurate uncertainty than a confident guess. Thank you.
