"""Scripted rehearsal of docs/DEMO_SCRIPT.md in a headless browser (gate E1 aid).

Follows the demo script step by step against a running stack (`python run.py`)
on a freshly reset demo database, times every step, checks the text the script
tells the presenter to point at, and saves screenshots and a screen recording.
It needs Playwright, which is NOT in backend/requirements.txt:

    pip install playwright && playwright install chromium

    python scripts/e1_rehearsal.py --token <FLOORTRACK_API_TOKEN> --out e1_run_1

Writes <out>/steps.json, <out>/NN_<step>.png and <out>/recording.webm. A headless
run is a stand-in for a person with a stopwatch, not a replacement for one.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


SCENARIO_PYTHON = sys.executable


def scenario(name: str, token: str) -> str:
    env = dict(os.environ, FLOORTRACK_API_TOKEN=token)
    done = subprocess.run(
        [SCENARIO_PYTHON, str(ROOT / "simulators" / "run_scenario.py"), "--scenario", name],
        cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if done.returncode != 0:
        raise AssertionError(f"scenario {name} exited {done.returncode}: {done.stdout[-400:]}{done.stderr[-400:]}")
    return f"scenario {name} exit 0"


def open_asset(page: Page, code: str):
    box = page.get_by_placeholder("Search by asset ID or tag")
    box.fill("")
    box.fill(code)
    page.get_by_text("Infusion Pump").first.click()
    drawer = page.get_by_label(f"Details for {code}")
    expect(drawer).to_be_visible()
    return drawer


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--token", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--url", default="http://127.0.0.1:5173")
    parser.add_argument("--python", default=sys.executable, help="interpreter with the project requirements, used to run the simulator scenarios")
    parser.add_argument("--with-surge", action="store_true", help="also run the optional shortage_surge step")
    args = parser.parse_args()
    global SCENARIO_PYTHON
    SCENARIO_PYTHON = args.python
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    steps: list[dict] = []
    shot = [0]

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        context = browser.new_context(
            viewport={"width": 1280, "height": 800},
            device_scale_factor=2,
            record_video_dir=str(out / "video"),
            record_video_size={"width": 1280, "height": 800},
        )
        page = context.new_page()
        page.set_default_timeout(15000)

        def step(name: str, fn, picture: bool = True) -> None:
            started = time.monotonic()
            try:
                detail = fn()
                status = "PASS"
            except Exception as error:  # recorded, then the run stops
                detail, status = f"{type(error).__name__}: {error}"[:600], "FAIL"
            seconds = round(time.monotonic() - started, 1)
            if picture:
                shot[0] += 1
                page.screenshot(path=str(out / f"{shot[0]:02d}_{name.replace(' ', '_')}.png"))
            steps.append({"step": name, "status": status, "seconds": seconds, "detail": detail})
            print(f"{status}  {name} ({seconds}s) {detail or ''}", flush=True)
            if status == "FAIL":
                raise SystemExit(finish(1))

        def finish(code: int) -> int:
            context.close()
            browser.close()
            video = next((out / "video").glob("*.webm"), None)
            if video:
                video.rename(out / "recording.webm")
                (out / "video").rmdir()
            total = round(sum(s["seconds"] for s in steps), 1)
            result = {"result": "PASS" if code == 0 else "FAIL", "steps_seconds_total": total, "steps": steps}
            (out / "steps.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            print(f"RESULT {result['result']}; sum of step times {total}s", flush=True)
            return code

        def s1():
            page.goto(args.url)
            expect(page.get_by_text("Refreshes every 10 seconds").first).to_be_visible()
            page.get_by_label("Access token for changes").fill(args.token)
            page.get_by_role("button", name="Use token").click()
            expect(page.get_by_text("Access token entered")).to_be_visible()
        step("1 open map and enter token", s1)

        def s2():
            drawer = open_asset(page, "P-042")
            for text in ("Zone unknown", "Not confirmed", "Reason: initial seed state"):
                expect(drawer).to_contain_text(text)
        step("2 P-042 not confirmed", s2)

        def s3():
            page.get_by_role("link", name="Sensor health").click()
            expect(page.get_by_text("7 offline")).to_be_visible()
        step("3 sensor health offline", s3)

        def s4():
            page.get_by_role("link", name="Map", exact=True).first.click()
            return scenario("camera_silent", args.token)
        step("4 camera silent", s4, picture=False)

        def s5():
            detail = scenario("ble_signal_bleeding", args.token)
            page.get_by_role("button", name="Run fusion").click()
            expect(page.get_by_text("P-004", exact=True).first).to_be_visible()
            page.wait_for_load_state("networkidle")
            drawer = open_asset(page, "P-004")
            for text in ("Sensor disagreement", "MEDIUM", "Uncalibrated evidence score: 0.66",
                         "Camera: Ward A", "BLE: Ward B"):
                expect(drawer).to_contain_text(text)
            return detail
        step("5 sensor disagreement P-004", s5)

        def s6():
            drawer = page.get_by_label("Details for P-004")
            drawer.get_by_role("button", name="Confirm available").click()
            expect(drawer).to_contain_text("Confirmed by demo_operator")
            expect(drawer).to_contain_text("Status history")
        step("6 confirm available", s6)

        def s7():
            detail = scenario("status_never_confirmed", args.token)
            page.get_by_role("button", name="Run fusion").click()
            expect(page.get_by_text("P-009", exact=True).first).to_be_visible()
            page.wait_for_load_state("networkidle")
            drawer = open_asset(page, "P-009")
            expect(drawer).to_contain_text("Not confirmed")
            return detail
        step("7 never confirmed P-009", s7)

        def s8():
            page.get_by_role("link", name="Inventory").click()
            expect(page.get_by_role("heading", name="Recommended transfers")).to_be_visible()
            expect(page.get_by_text("Deficit of").first).to_be_visible()
            expect(page.get_by_text("Location review needed")).to_be_visible()
            return " | ".join(page.locator("table").first.inner_text().split("\n"))[:300]
        step("8 inventory", s8)

        def s9():
            page.get_by_role("link", name="Forecast").click()
            expect(page.get_by_text("Not a probability").first).to_be_visible()
            body = page.inner_text("body").replace("\n", " | ")
            assert "false" in body
            return body[body.find("Shortage indicator"):][:200]
        step("9 forecast", s9)

        if args.with_surge:
            def s10():
                detail = scenario("shortage_surge", args.token)
                page.reload()
                expect(page.get_by_text("Critical").first).to_be_visible()
                body = page.inner_text("body").replace("\n", " | ")
                return detail + " :: " + body[body.find("Shortage indicator"):][:200]
            step("10 optional shortage surge", s10)

        return finish(0)


if __name__ == "__main__":
    raise SystemExit(main())
