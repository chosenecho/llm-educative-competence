"""Send one synthetic hint request through a disposable M2 browser session."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.run_tutor import build_server
from src.learning.live_check import CASES, LESSON, GOAL, REFS, gateway, instrument, lesson_text, prices
import os


def exercise(screenshot=None):
    from playwright.sync_api import expect, sync_playwright

    rates = prices(gateway("GET", "models", None, os.environ.get("LLM_API_KEY", "")))
    with TemporaryDirectory() as tmp, instrument(gateway, rates) as rows, sync_playwright() as pw:
        db = Path(tmp) / "unused.json"
        with build_server(db, live=True) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            browser = pw.chromium.launch()
            try:
                page = browser.new_page(viewport={"width": 1440, "height": 960})
                page.set_default_timeout(6000)
                errors = []
                page.on("pageerror", lambda exc: errors.append(type(exc).__name__))

                def click(label):
                    page.get_by_role("button", name=label, exact=True).click()
                    page.wait_for_selector("body:not(.busy)", timeout=48000)

                page.goto(f"http://127.0.0.1:{server.server_port}/")
                click("＋ 新学习")
                page.locator("[name=title]").fill(LESSON["title"])
                page.locator("[name=text]").fill(lesson_text())
                page.locator("[name=goal]").fill(GOAL)
                page.locator("[name=save]").uncheck()
                click("开始学习")
                expect(page.locator(".tutor .pill")).to_have_text("在线模型")
                expect(page.get_by_role("button", name="临时学习", exact=True)).to_be_visible()
                for ref in REFS:
                    click(ref)
                page.get_by_label("发送给导师").fill(CASES["guided_hints"])
                start = time.monotonic()
                click("发送")
                elapsed = round((time.monotonic() - start) * 1000)
                reply = page.locator(".thread .bubble:not(.mine)")
                expect(reply).to_have_count(1)
                text = reply.locator(".copy").text_content()
                for ref in REFS:
                    expect(reply.get_by_role("button", name=ref, exact=True)).to_be_visible()
                if screenshot:
                    page.screenshot(path=screenshot, full_page=True)
                reply.get_by_role("button", name=REFS[0], exact=True).click()
                expect(page.locator('.source .highlight[data-ref="T1.R1"]')).to_be_visible()
                page.reload()
                expect(page.locator(".thread .bubble:not(.mine) .copy")).to_have_text(text)
                if db.exists() or errors or len(rows) != 1 or rows[0]["status"] != "received" or not text.strip():
                    raise ValueError("browser verification failed")
                return dict(status="pass", synthetic=True, elapsed_ms=elapsed, row=rows[0],
                            response_sha256=sha256(text.encode()).hexdigest(), persisted=False,
                            citation_highlight=True, reload_equal=True)
            finally:
                server.shutdown()
                browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--screenshot", type=Path)
    args = parser.parse_args()
    print(json.dumps(exercise(args.screenshot) if args.live else {"status": "offline", "sent": 0}, indent=2))
