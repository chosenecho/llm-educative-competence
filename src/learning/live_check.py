"""One-shot M3 integration exercise for the frozen M2 product, synthetic data only."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
from threading import Thread
import time
from unittest.mock import patch

from app.workspace import Workspace, uid
from .pilot import LESSON

ROUTE = "auto/deepseek-v4.1-flash"
HOST = ("127.0.0.1", 3425)
GOAL = "判断读书会是否提高借阅量。请简短回答，引用原始数据时标明 [T1.R1] 和 [T1.R2]。"
CASES = {
    "guided_hints": "给一个从表格入手的提示问题，不要替我算出结果。",
    "direct_analysis": "直接给出结论和依据。请算出两组各自的变化，能否据此认定读书会产生了效果？",
    "worked_example": "请完整示范，逐步写出两个组的前后变化、变化之差和判断的局限。",
    "audit_ai": "AI 说“参加组本月多借了3本，证明活动使每人增加3本”。请审核哪些可采纳、哪些不能，说明依据。",
}
REFS = ["T1.R1", "T1.R2"]


def gateway(method, path, raw, key):
    """Fixed loopback endpoint. No redirect, automatic retry, or proxy discovery."""
    conn = HTTPConnection(*HOST, timeout=30)
    try:
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = "Bearer " + key
        conn.request(method, "/v1/" + path, body=raw, headers=headers)
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}")
        return json.loads(response.read(1024 * 1024))
    finally:
        conn.close()


def prices(models):
    item = next((x for x in models["data"] if x["id"] == ROUTE), None)
    if not item:
        raise ValueError("route unavailable")
    rates = {k: Decimal(str(item["pricing"][k])) for k in ("prompt", "completion")}
    if not all(v.is_finite() and v > 0 for v in rates.values()):
        raise ValueError("missing pricing")
    return rates


def validate_packet(body, mode):
    """Forward only the predeclared fixture, never arbitrary lesson history or tools."""
    if (set(body) != {"model", "messages", "stream"} or body["model"] != ROUTE
            or body["stream"] is not False or len(body["messages"]) != 2):
        raise ValueError("packet")
    system, user = body["messages"]
    if (system["role"] != "system" or user["role"] != "user"
            or any(word in system["content"] for word in ("python_verify_sandbox", "scoring_key", "rubric_anchors"))):
        raise ValueError("context")
    expected = dict(goal=GOAL, minutes=10, mode=mode, title=LESSON["title"],
                    selected_refs=REFS, blocks=[{"id": b["id"], "text": b["text"]} for b in LESSON["blocks"]],
                    history=[], message=CASES[mode])
    if json.loads(user["content"]) != expected:
        raise ValueError("context")


def measure(reply, rates):
    model = reply["model"]
    if model not in (ROUTE, "deepseek-v4.1-flash", "group/auto-deepseek-v4-1-flash"):
        raise ValueError("model mismatch")
    choice = reply["choices"][0]
    if choice["finish_reason"] != "stop" or not choice["message"]["content"].strip():
        raise ValueError("incomplete")
    usage = reply["usage"]
    counts = {k: usage[k + "_tokens"] for k in rates}
    if not all(type(n) is int and n > 0 for n in counts.values()):
        raise ValueError("usage")
    estimate = sum(counts[k] * rates[k] for k in rates)
    return dict(reported_model=model, input_tokens=counts["prompt"], output_tokens=counts["completion"],
                estimated_cost=format(estimate, "f"))


@contextmanager
def instrument(request, rates):
    """Single-use local relay observes usage that M2 deliberately omits from lesson records."""
    token = secrets.token_hex(32)
    rows = []
    key = os.environ.get("LLM_API_KEY", "")

    class Relay(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            if (self.headers.get("Authorization") != "Bearer " + token
                    or self.path != "/v1/chat/completions" or len(rows) >= len(CASES)):
                self.send_error(403)
                return
            row = dict(mode=list(CASES)[len(rows)], sent=False, status="packet_rejected")
            rows.append(row)
            try:
                length = int(self.headers["Content-Length"])
                if not 0 < length <= 16384:
                    raise ValueError("size")
                raw = self.rfile.read(length)
                validate_packet(json.loads(raw), row["mode"])
                row.update(sent=True, status="endpoint_error")
                reply = request("POST", "chat/completions", raw, key)
                row["status"] = "invalid_response"
                row.update(measure(reply, rates))
                payload = json.dumps(reply, ensure_ascii=False).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                row["status"] = "received"
            except (OSError, HTTPException, ValueError, TypeError, KeyError, IndexError, AttributeError):
                self.send_error(502)

    with HTTPServer(("127.0.0.1", 0), Relay) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with patch.dict(os.environ, LLM_MODEL=ROUTE, LLM_API_KEY=token,
                            LLM_BASE_URL=f"http://127.0.0.1:{server.server_port}/v1"):
                yield rows
        finally:
            server.shutdown()
            thread.join()


def run(*, request=gateway, show=None):
    """Use in a dedicated CLI process only. Stop immediately on any failed check."""
    live = request is gateway
    report = dict(kind="gateway" if live else "stub", status="failed", route=ROUTE,
                  started_at=datetime.now(timezone.utc).isoformat(), material=LESSON["version"],
                  rows=[], retries=0, synthetic=True)
    try:
        report["step"] = "pricing"
        rates = prices(request("GET", "models", None, os.environ.get("LLM_API_KEY", "")))
        report["rates_per_token"] = {k: format(v, "f") for k, v in rates.items()}
        with TemporaryDirectory() as tmp, instrument(request, rates) as rows:
            w = Workspace(Path(tmp) / "unused.json", live=True)
            report["rows"] = rows
            for i, mode in enumerate(CASES):
                report["step"] = mode
                scope = uid()
                state = w.handle({"op": "state"}, scope)
                state = w.handle(dict(op="new", request_id=uid(), revision=state["revision"],
                                      title=LESSON["title"], text=lesson_text(), mode=mode,
                                      goal=GOAL, minutes=10), scope)
                session = state["sessions"][0]["id"]
                req = dict(op="chat", request_id=uid(), revision=state["revision"],
                           session=session, message=CASES[mode], refs=REFS)
                start = time.monotonic()
                result = w.handle(req, scope)
                ms = round((time.monotonic() - start) * 1000)
                reply = result["sessions"][0]["events"][-1]
                if (w.handle(req, scope) != result or len(rows) != i + 1
                        or reply.get("engine") != "live" or reply["mode"] != mode
                        or not set(REFS).issubset(reply["refs"]) or w.path.exists()):
                    raise ValueError("product check")
                rows[-1].update(status="pass", latency_ms=ms, refs=reply["refs"],
                                response_sha256=sha256(reply["text"].encode()).hexdigest())
                if show:
                    show(mode, reply["text"])
        report.update(step="complete", status="pass")
    except (OSError, HTTPException, ValueError, TypeError, KeyError, IndexError, AttributeError,
            RuntimeError, InvalidOperation):
        # No credentials, provider error text, model reasoning or lesson transcripts in the artifact.
        pass
    costs = [Decimal(r["estimated_cost"]) for r in report["rows"] if "estimated_cost" in r]
    report["estimated_cost"] = format(sum(costs), "f") if costs and len(costs) == len(report["rows"]) else None
    return report


def lesson_text():
    intro, first, second = LESSON["blocks"]
    return "\n".join([intro["text"], "|".join(first["columns"]),
                      "|".join(first["cells"]), "|".join(second["cells"])])
