"""Drive official chat. A local reply must appear again verbatim in the third request."""
import argparse
import hashlib
from http.server import HTTPServer
import json
from pathlib import Path
import re
import sys
import threading
import time

from compare import HERE, PIN, PLAN, require
from shadow import MODEL
sys.path.insert(0, str(HERE.parent / "dsh_web"))
import flash
from browser import open_page, sync_playwright

VERSION = "0.3.0-alpha.4"
SWITCH = "现在换个话题。只用一个阿拉伯数字回答，九减二是多少？"
TASKS = {key: [PLAN["base"][base][0], query] + ([] if key == "CANCEL" else [SWITCH])
         for key, base, query in PLAN["web"]}


def revised_cases():
    data = (HERE / "recheck.json").read_text(encoding="utf8")
    sha = hashlib.sha256(data.encode()).hexdigest()
    require(sha == "4382a691a9bf72b2eb50c5d23f0b11d22b431808afd0ed636cab07df81241ee4", "recheck drift")
    new = json.loads(data)
    return sha, new, {key: [source, query, SWITCH] for key, source, query in new["web"]}


def supported_case():
    # Targeted demonstration after the holdout, not an independent score.
    prompt = "请写一则开馆通知。青禾馆周三九点开门，周四闭馆。只给一行纯文本，两句话，句号结尾，免标题、称呼和落款。"
    example = {"SHORT": [prompt, "只看原稿，别问了", SWITCH]}
    return hashlib.sha256(json.dumps(example).encode()).hexdigest(), example


def allowed(history, actual):
    expected = [("system", "你是中文助手，请按用户要求完成任务。")] + history
    if len(expected) != len(actual):
        return False
    for (role, text), msg in zip(expected, actual):
        raw = dict(role=role, content=text)
        blocks = dict(role=role, content=[dict(type="text", text=text)])
        if (role == "system" and msg != raw) or (role == "user" and msg != blocks):
            return False
        if role == "assistant" and msg != raw and msg != blocks:
            return False
    return True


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
    history = []
    for turn, text in enumerate(TASKS[case], 1):
        key = f"{case}-{mode}-{turn}"
        row = dict(case=case, mode=mode, turn=turn, input=text, model=MODEL, plan_sha256=PIN,
                   chromium=browser.version, web="0.3.0-rc.2", plugin=VERSION if mode == "on" else None, calls=0)
        history.append(("user", text))
        flash.approved = lambda trial, msgs, prior=history.copy(): trial is row and allowed(prior, msgs)
        try:
            editor = page.get_by_role("textbox", name=re.compile("描述你想要构建|发消息或创建任务"))
            editor.click()
            page.keyboard.insert_text(text)
            relay.trial = row
            start = time.monotonic()
            page.get_by_role("button", name="发送消息", exact=True).click()
            done = page.get_by_text("已完成", exact=True).nth(turn - 1)
            while not done.is_visible():
                if row.get("failure"):
                    raise ValueError(row["failure"])
                if time.monotonic() - start > (255 if row["calls"] else 40):
                    raise TimeoutError(key)
                page.wait_for_timeout(100)
            row["ui_ms"] = round((time.monotonic() - start) * 1000)
            page.wait_for_timeout(1300)
            page.mouse.move(2, 2)
            row["visible"] = page.locator("body").inner_text()
            row["screenshot_sha256"] = hashlib.sha256(page.screenshot(path=args.output / (key + ".png"))).hexdigest()
            require(not row.get("failure"), key)
            if row["calls"] == 0:
                require(mode == "on" and turn == 2 and case != "CANCEL", key)
                # Do not fill in an answer. The next whitelisted request must independently
                # contain the first reply again. The verifier separately checks both UI spans.
                history.append(("assistant", history[1][1]))
            else:
                require(row["calls"] == 1 and row.get("finish_reason") == "stop", key)
                history.append(("assistant", row["answer"]))
            print(key, row["calls"], row["ui_ms"], flush=True)
        except Exception as error:
            row.setdefault("failure", type(error).__name__)
            raise
        finally:
            relay.trial = None
            with (args.output / (key + ".json")).open("x", encoding="utf8") as f:
                json.dump(row, f, ensure_ascii=False, indent=2)
    page.context.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("runtime", type=Path)
    parser.add_argument("run")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--revised", action="store_true")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    if args.revised:
        VERSION = "0.3.0-alpha.5"
        PIN, _, TASKS = revised_cases()
        if args.demo:
            PIN, TASKS = supported_case()
    args.output.mkdir(parents=True, exist_ok=False)
    with HTTPServer(("127.0.0.1", 18942), flash.FlashRelay) as relay, sync_playwright() as pw:
        relay.trial = None
        threading.Thread(target=relay.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(headless=True, args=["--disable-background-networking"])
        for i, case in enumerate(TASKS):
            for mode in (("on", "off") if i % 2 == 0 else ("off", "on")):
                dialogue(args, browser, relay, case, mode)
        browser.close()
        relay.shutdown()
