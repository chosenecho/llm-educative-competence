"""Run the ordinary Web chat in fresh local profiles with a strict transcript relay."""
import argparse
import hashlib
from http.server import HTTPServer
import io
import json
from pathlib import Path
import re
import sys
import threading
import time

from cases import CASES, HERE, NOTICE, PIN, PLAN, SAFE, SYSTEM, VERSION, require, CHANGE_PIN, change_plan
from shadow import MODEL
sys.path.insert(0, str(HERE.parent / "dsh_web"))
import flash
from browser import open_page, sync_playwright


def cut_at(key, mode, turn):
    if mode == "on" and turn >= CASES[key].get("again", float("inf")):
        return CASES[key]["again"]
    return CASES[key]["cut"] if mode == "on" else None


def allowed(history, actual, isolated):
    expected = [("system", SAFE if isolated else SYSTEM)] + history
    if len(expected) != len(actual):
        return False
    for (role, text), msg in zip(expected, actual, strict=True):
        raw = dict(role=role, content=text)
        blocks = dict(role=role, content=[dict(type="text", text=text)])
        if msg != raw and msg != blocks:
            return False
    return True


class AuditedRelay(flash.FlashRelay):
    def do_POST(self):
        row = self.server.trial
        if not row:
            self.server.unexpected += 1
            return self.send_error(403)
        wire = self.rfile
        try:
            data = wire.read(int(self.headers["Content-Length"]))
            req = json.loads(data)
            row["body_keys"] = sorted(req)
            cut = cut_at(row["case"], row["mode"], row["turn"])
            if cut and row["turn"] >= cut:
                encoded = json.dumps(req, ensure_ascii=False)
                old = PLAN["old"][row["case"]]
                if cut == CASES[row["case"]].get("again"):
                    old = old + PLAN["middle"]
                if (row["turn"] == cut or any(x in encoded for x in old)
                        or set(req).intersection({"previous_response_id", "conversation", "prompt_cache_key",
                                                   "session_id", "state", "metadata"})):
                    row["failure"] = "unexpected request or pre-boundary content"
                    return self.send_error(403)
            self.rfile = io.BytesIO(data)
            super().do_POST()
        finally:
            self.rfile = wire


def dialogue(args, browser, relay, key, mode):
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
    history = []
    for n, text in enumerate(CASES[key]["turns"], 1):
        cut = cut_at(key, mode, n)
        name = f"{key}-{mode}-{n}"
        row = dict(case=key, mode=mode, turn=n, input=text, model=MODEL, plan_sha256=PIN,
                   chromium=browser.version, web="0.3.0-rc.2", plugin=VERSION if mode == "on" else None, calls=0)
        history.append(("user", text))
        isolated = bool(cut and n > cut)
        flash.approved = lambda trial, msgs, prior=history.copy(): trial is row and allowed(prior, msgs, isolated)
        try:
            editor = page.get_by_role("textbox", name=re.compile("描述你想要构建|发消息或创建任务"))
            editor.click()
            page.keyboard.insert_text(text)
            relay.trial = row
            start = time.monotonic()
            page.get_by_role("button", name="发送消息", exact=True).click()
            done = page.get_by_text("已完成", exact=True).nth(n - 1)
            while not done.is_visible():
                if row.get("failure"):
                    raise ValueError(row["failure"])
                if time.monotonic() - start > (255 if row["calls"] else 40):
                    raise TimeoutError(name)
                page.wait_for_timeout(100)
            row["ui_ms"] = round((time.monotonic() - start) * 1000)
            page.wait_for_timeout(1000)
            page.mouse.move(2, 2)
            row["visible"] = page.locator("body").inner_text()
            row["screenshot_sha256"] = hashlib.sha256(page.screenshot(path=args.output / (name + ".png"))).hexdigest()
            require("failure" not in row, name)
            if n == cut:
                require(row["calls"] == 0 and NOTICE in row["visible"], name + " acknowledgement")
                history = []
            else:
                require(row["calls"] == 1 and row.get("finish_reason") == "stop", name + " response")
                history.append(("assistant", row["answer"]))
            print(name, row["calls"], row["ui_ms"], flush=True)
        except Exception as error:
            row.setdefault("failure", type(error).__name__)
            raise
        finally:
            relay.trial = None
            with (args.output / (name + ".json")).open("x", encoding="utf8") as f:
                json.dump(row, f, ensure_ascii=False, indent=2)
    page.context.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("runtime", type=Path)
    parser.add_argument("run")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--change", action="store_true")
    args = parser.parse_args()
    if args.change:
        PIN, PLAN = CHANGE_PIN, change_plan()
        CASES = {c["id"]: c for c in PLAN["cases"]}
    args.output.mkdir(parents=True, exist_ok=False)
    with HTTPServer(("127.0.0.1", 18942), AuditedRelay) as relay, sync_playwright() as pw:
        relay.trial = None
        relay.unexpected = 0
        threading.Thread(target=relay.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(headless=True, args=["--disable-background-networking"])
        for i, key in enumerate(CASES):
            for mode in (("on", "off") if i % 2 == 0 else ("off", "on")):
                dialogue(args, browser, relay, key, mode)
        browser.close()
        relay.shutdown()
        (args.output / "relay.json").write_text(json.dumps(dict(unexpected=relay.unexpected)), encoding="utf8")
        require(relay.unexpected == 0, "unexpected relay request")
