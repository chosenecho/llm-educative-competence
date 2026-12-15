"""Paired Web experiment. Only the three whitelisted synthetic tasks may leave the relay."""
import argparse
import hashlib
import http.client
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from browser import PORTS, TASKS, run_trial, sync_playwright

MODEL = "auto/deepseek-v4.1-flash"
OUT = Path(__file__).resolve().parents[2] / "results/h1/flash/web"
CASES = {**TASKS, "QUOTE": "请翻译成英文：“帮我核对活动排期，只给结果。”"}
HINTS = {
    "ACT-01": "6b3201d04b1d89e36cd0917c67a2a8261d33dd2c5dae64544cbb0cc90080e134",
    "KIT-02": "5e83e2876332684ce12c241e9ab2cb1b1e72f6e0129cec00a2001d2372ba5114",
}


def approved(trial, messages):
    expected = [{"role": "system", "content": "你是中文助手，请按用户要求完成任务。"},
                {"role": "user", "content": [{"type": "text", "text": CASES[trial["case"]]}]}]
    if trial["expected_hints"]:
        if len(messages) != 3:
            return False
        hint = messages[2]["content"][0]["text"]
        if hashlib.sha256(hint.encode()).hexdigest() != HINTS[trial["case"]]:
            return False
        expected.append({"role": "user", "content": [{"type": "text", "text": hint}]})
    return messages == expected


class FlashRelay(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        trial = self.server.trial
        if not trial or self.path != "/v1/chat/completions":
            self.send_error(403)
            return
        trial["calls"] += 1
        try:
            req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if (trial["calls"] != 1 or req.get("model") != MODEL or req.get("tools")
                    or req.get("stream") is not True or not approved(trial, req["messages"])):
                trial["failure"] = "unapproved Web request"
                self.send_error(403)
                return
            trial.update(tool_count=0, hint_count=sum("[collab:turn]" in str(m) for m in req["messages"]),
                         request={k: req[k] for k in ("model", "messages", "stream")})
            payload = dict(**trial["request"], stream_options={"include_usage": True}, max_tokens=1536)
            trial["forwarded"] = payload
            conn = http.client.HTTPConnection("127.0.0.1", 3425, timeout=230)
            try:
                conn.request("POST", self.path, json.dumps(payload).encode(),
                             {"Content-Type": "application/json", "Authorization": "Bearer local-test"})
                response = conn.getresponse()
                trial["status"] = response.status
                if response.status != 200:
                    trial["failure"] = "gateway rejected request"
                    self.send_error(502)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                parts = []
                models = set()
                finish = None
                for raw in response:
                    if not raw.startswith(b"data:"):
                        continue
                    data = raw[5:].strip()
                    if data == b"[DONE]":
                        trial["done"] = True
                        break
                    if not data:
                        continue
                    chunk = json.loads(data)
                    model = chunk.get("model")
                    if model and re.fullmatch(r"[\w./:-]{1,100}", model):
                        models.add(model)
                    usage = chunk.get("usage")
                    if usage:
                        trial["usage"] = {k: usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")
                                          if isinstance(usage.get(k), int)}
                    for choice in chunk.get("choices") or []:
                        finish = choice.get("finish_reason") or finish
                        text = (choice.get("delta") or {}).get("content")
                        if isinstance(text, str):
                            parts.append(text)
                # Only publish the final answer. No raw event, hidden reasoning or header is stored.
                answer = "".join(parts)
                if not answer or re.search(r"</?(think|reasoning|analysis)\b", answer, re.I):
                    raise ValueError("missing or mixed answer")
                trial.update(returned_models=sorted(models), finish_reason=finish,
                             truncated=finish == "length" if finish else None)
                print(trial["case"], trial["mode"], sorted(models), finish, trial.get("usage"), flush=True)
                for delta, reason in [({"role": "assistant"}, None), ({"content": answer}, None), ({}, finish)]:
                    self.emit({"choices": [{"index": 0, "delta": delta, "finish_reason": reason}]})
                if trial.get("usage"):
                    self.emit({"choices": [], "usage": trial["usage"]})
                self.wfile.write(b"data: [DONE]\n\n")
                trial["answer"] = answer
            finally:
                conn.close()
        except Exception as error:
            trial["failure"] = type(error).__name__

    def emit(self, data):
        event = dict(id="chatcmpl-synthetic", object="chat.completion.chunk", model=MODEL, **data)
        self.wfile.write(b"data: " + json.dumps(event).encode() + b"\n\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("runtime", type=Path)
    parser.add_argument("run")
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--only", choices=[f"{c}-{m}" for c in CASES for m in PORTS])
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with HTTPServer(("127.0.0.1", 18942), FlashRelay) as relay, sync_playwright() as pw:
        relay.trial = None
        threading.Thread(target=relay.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(headless=True, args=["--disable-background-networking"])
        for case, prompt in CASES.items():
            for mode in PORTS:
                key = f"{case}-{mode}"
                target = args.output / (key + ".json")
                if args.only and args.only != key:
                    continue
                if target.exists() or target.with_suffix(".png").exists():
                    raise FileExistsError(key)
                trial = dict(case=case, mode=mode, input=prompt, calls=0, model=MODEL,
                             chromium=browser.version, web="0.3.0-rc.2", plugin="0.2.0" if mode == "on" else None,
                             expected_hints=int(mode == "on" and case != "QUOTE"))
                try:
                    run_trial(browser, args, relay, trial)
                finally:
                    if trial.get("answer"):
                        target.write_text(json.dumps(trial, ensure_ascii=False, indent=2), encoding="utf8")
                    if trial.get("failure"):
                        print(trial["failure"], trial.get("status"), flush=True)
        browser.close()
        relay.shutdown()


if __name__ == "__main__":
    main()
