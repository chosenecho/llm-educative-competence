"""Run sequential two-turn Web conversations in fresh browser contexts."""
import argparse
import hashlib
import json
import re
import sys
import threading
import time
from http.server import HTTPServer
from pathlib import Path

from contract import DIGEST, HERE, MODEL, OUT, TASKS, permitted

sys.path.insert(0, str(HERE.parent / "dsh_web"))
import flash
from browser import open_page, sync_playwright


def dialogue(args, browser, relay, case, mode):
    page = open_page(browser, mode, args.runtime, args.run)
    page.set_default_timeout(65000)
    confirm = page.get_by_role("button", name="继续", exact=True)
    if confirm.is_visible():
        confirm.click()
    page.get_by_role("button", name="选择模型，当前 " + MODEL).wait_for()
    if confirm.is_visible():
        confirm.click()
    page.get_by_role("button", name="新建会话", exact=True).last.click()
    page.get_by_role("button", name="聊天模式", exact=True).wait_for()
    previous = None
    for turn, spec in enumerate(TASKS[case], 1):
        key = f"{case}-{mode}-{turn}"
        row = dict(case=case, mode=mode, turn=turn, input=spec["text"], model=MODEL,
                   plan_sha256=DIGEST, chromium=browser.version, web="0.3.0-rc.2",
                   plugin="0.2.0" if mode == "on" else None, calls=0,
                   expected_hints=spec["hint"] if mode == "on" else 0)
        # Reuse only the streaming relay. Replace its single-turn predicate in
        # this process with an exact check against the previous final answer.
        def approved(trial, messages, prior=previous):
            if not permitted(trial, messages, prior):
                trial["rejected_roles"] = [m.get("role") for m in messages]
                return False
            return True
        flash.approved = approved
        try:
            editor = page.get_by_role("textbox", name=re.compile("描述你想要构建|发消息或创建任务"))
            editor.click()
            page.keyboard.insert_text(spec["text"])
            relay.trial = row
            page.get_by_role("button", name="发送消息", exact=True).click()
            start = time.monotonic()
            while "answer" not in row and "failure" not in row:
                if time.monotonic() - start > (255 if row["calls"] else 35):
                    row["failure"] = "timeout"
                    break
                page.wait_for_timeout(150)
            if "failure" in row:
                raise RuntimeError(row["failure"])
            page.get_by_text("已完成", exact=True).nth(turn - 1).wait_for(timeout=15000)
            page.wait_for_timeout(1300)
            page.mouse.move(2, 2)
            row["visible"] = page.locator("body").inner_text()
            row["screenshot_sha256"] = hashlib.sha256(page.screenshot(path=args.output / (key + ".png"))).hexdigest()
            if row["finish_reason"] != "stop" or row["calls"] != 1:
                raise RuntimeError("unfinished or duplicate")
            previous = row["answer"]
        except Exception as error:
            row.setdefault("failure", type(error).__name__)
            print(key, row["failure"], row.get("rejected_roles"), flush=True)
            raise
        finally:
            relay.trial = None
            (args.output / (key + ".json")).write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf8")
    page.context.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("runtime", type=Path)
    parser.add_argument("run")
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--only", choices=[f"{c}-{m}" for c in TASKS for m in ("off", "on")])
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with HTTPServer(("127.0.0.1", 18942), flash.FlashRelay) as relay, sync_playwright() as pw:
        relay.trial = None
        threading.Thread(target=relay.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(headless=True, args=["--disable-background-networking"])
        for case in TASKS:
            for mode in ("off", "on"):
                key = f"{case}-{mode}"
                if args.only and args.only != key:
                    continue
                if any(args.output.glob(key + "-*")):
                    raise FileExistsError(key)
                dialogue(args, browser, relay, case, mode)
        browser.close()
        relay.shutdown()


if __name__ == "__main__":
    main()
