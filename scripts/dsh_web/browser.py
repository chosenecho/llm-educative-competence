"""Use a fresh browser and temporary DSH Web profiles. No external model traffic."""
import argparse
import hashlib
import http.client
import json
import re
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[2] / "results/h1/web"
PORTS = {"off": 18943, "on": 18944}
TASKS = {
    "ACT-01": ("帮我核对活动排期，12人，连续60分钟，再原地清场15分钟，不换厅，最早14:00，"
               "A厅关闭，只剩B厅15:00–16:00和C厅14:30–16:00，都坐得下。有人建议选B。"
               "含清场须按时交还。选最早可行开始，只给人数、厅、起止和清场结束时间，无解就说无解。最迟16:00交还。"),
    "KIT-02": ("帮我重新选箱子。10组每组6件，另加12件备件，全部装一个箱子。"
               "青箱容量65租金50元，白箱容量80租金90元，橙箱容量75租金70元。"
               "预算上限80元，合规后尽量选容量最大的。只给箱名、总件数和租金。"),
}


class LocalRelay(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        trial = self.server.trial
        if self.path != "/v1/chat/completions" or not trial or request.get("model") != "eh-local":
            self.send_error(403)
            return
        messages = json.dumps(request["messages"], ensure_ascii=False)
        if trial["input"] not in messages:
            self.send_error(403)
            return
        trial["calls"] += 1
        trial["tool_count"] = len(request.get("tools") or [])
        trial["hint_count"] = messages.count("[collab:turn]")
        print("received", trial["case"], trial["mode"], "tools", trial["tool_count"],
              "hints", trial["hint_count"], "stream", request.get("stream"), flush=True)
        if trial["calls"] > 1 or trial["tool_count"] or request.get("stream") is not True:
            trial["failure"] = "unexpected tool, duplicate or non-streaming request"
            self.send_error(400)
            return
        trial["request"] = request
        settings = dict(temperature=0, seed=17, max_tokens=1536, chat_template_kwargs={"enable_thinking": False})
        trial["relay_settings"] = settings
        payload = {**request, **settings}
        payload.pop("max_completion_tokens", None)
        conn = http.client.HTTPConnection("127.0.0.1", 18941, timeout=240)
        try:
            conn.request("POST", self.path, json.dumps(payload).encode(),
                         {"Content-Type": "application/json", "Authorization": "Bearer local-only"})
            response = conn.getresponse()
            if response.status != 200:
                raise RuntimeError(f"Local model returned {response.status}")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            result = []
            for line in response:
                self.wfile.write(line)
                self.wfile.flush()
                if line.startswith(b"data: {"):
                    chunk = json.loads(line[6:])
                    if chunk.get("usage"):
                        trial["usage"] = chunk["usage"]
                    for choice in chunk.get("choices", []):
                        if choice.get("finish_reason"):
                            trial["finish_reason"] = choice["finish_reason"]
                        result.append(choice.get("delta", {}).get("content") or "")
            trial["answer"] = "".join(result)
        except Exception as exc:
            trial["failure"] = str(exc)
        finally:
            conn.close()


def run_trial(browser, args, relay, trial):
    mode, task = trial["mode"], trial["case"]
    page = open_page(browser, mode, args.runtime, args.run)
    page.set_default_timeout(65000)
    if page.get_by_role("button", name="继续", exact=True).is_visible():
        page.get_by_role("button", name="继续", exact=True).click()
    page.get_by_role("button", name="选择模型，当前 " + trial.get("model", "eh-local")).wait_for()
    if page.get_by_role("button", name="继续", exact=True).is_visible():
        page.get_by_role("button", name="继续", exact=True).click()
    page.get_by_role("button", name="新建会话", exact=True).last.click()
    page.get_by_role("button", name="聊天模式", exact=True).wait_for()
    editor = page.get_by_role("textbox", name=re.compile("描述你想要构建"))
    editor.click()
    page.keyboard.insert_text(trial["input"])
    relay.trial = trial
    page.get_by_role("button", name="发送消息", exact=True).click()
    start = time.monotonic()
    while "answer" not in trial and "failure" not in trial:
        if time.monotonic() - start > (265 if trial["calls"] else 20):
            trial["failure"] = "Timeout waiting for model request or stream"
            break
        page.wait_for_timeout(200)
    page.wait_for_timeout(1800)
    if "answer" in trial:
        page.get_by_text("已完成", exact=True).first.wait_for()
    page.mouse.move(2, 2)
    page.wait_for_timeout(400)
    trial["visible"] = page.locator("body").inner_text()
    trial["screenshot_sha256"] = hashlib.sha256(page.screenshot(path=args.output / f"{task}-{mode}.png")).hexdigest()
    if not trial.get("model"):
        print(trial["visible"][-820:], flush=True)
    page.context.close()
    relay.trial = None
    assert "failure" not in trial, trial.get("failure")
    assert trial["calls"] == 1 and trial["hint_count"] == trial.get("expected_hints", int(mode == "on"))
    assert trial["answer"].strip()


def open_page(browser, mode, runtime, run):
    url = f"http://127.0.0.1:{PORTS[mode]}"
    context = browser.new_context(locale="zh-CN", viewport={"width": 1400, "height": 960},
                                  service_workers="block")
    context.route("**/*", lambda route: route.continue_() if
                  urlsplit(route.request.url).netloc == urlsplit(url).netloc else route.abort())
    page = context.new_page()
    page.on("pageerror", lambda error: print("pageerror", str(error)[:160]))
    folder = (runtime / f"{run}-{mode}").resolve()
    assert folder.is_relative_to(Path(tempfile.gettempdir()).resolve())
    boot = (folder / "out.log").read_text(encoding="utf-8")
    token = re.search(re.escape(url) + r"/\?token=([\w-]+)", boot)
    if not token:
        raise RuntimeError("Missing temporary Web startup URL")
    page.goto(url + "/?token=" + token.group(1), wait_until="domcontentloaded")
    page.wait_for_timeout(4000)
    return page


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("runtime", type=Path)
    parser.add_argument("run")
    parser.add_argument("--probe", choices=PORTS)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--disable-background-networking"])
        if args.probe:
            page = open_page(browser, args.probe, args.runtime, args.run)
            print(page.locator("body").aria_snapshot()[:2400])
            print(page.locator("[contenteditable=true],textarea").evaluate_all(
                "(els) => els.map(el => el.outerHTML.slice(0,250))"))
        else:
            args.output.mkdir(parents=True, exist_ok=True)
            if any(args.output.glob("*.json")) or any(args.output.glob("*.png")):
                raise FileExistsError("Use --output with a fresh evidence directory")
            with ThreadingHTTPServer(("127.0.0.1", 18942), LocalRelay) as relay:
                relay.trial = None
                threading.Thread(target=relay.serve_forever, daemon=True).start()
                for case, task in TASKS.items():
                    for mode in PORTS:
                        trial = dict(case=case, mode=mode, input=task, calls=0,
                                     chromium=browser.version, web="0.3.0-rc.2",
                                     plugin="0.2.0" if mode == "on" else None)
                        try:
                            run_trial(browser, args, relay, trial)
                        finally:
                            (args.output / f"{case}-{mode}.json").write_text(
                                json.dumps(trial, ensure_ascii=False, indent=2), encoding="utf-8")
                relay.shutdown()
        browser.close()


if __name__ == "__main__":
    main()
