"""Loopback transport and research-only projections for the M3 study."""
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
from pathlib import Path
import re
from time import monotonic
from zipfile import ZipFile, ZIP_DEFLATED

from src.learning.calibration import ROLES, _template
from src.learning.rotation import prepare_fixed_advice, resolve_advice
from app.study import StudyError

ROOT = Path(__file__).resolve().parents[1]
ASSETS = {"/": ("index.html", "text/html"), "/admin": ("admin.html", "text/html"),
          "/field.css": ("field.css", "text/css"), "/mark.svg": ("mark.svg", "image/svg+xml"),
          **{"/" + n: (n, "text/javascript") for n in ("common.js", "admin.js", "analysis.js", "field.js")}}
LIMIT = 65536
ADMIN_LIMIT = 16 * 1024 * 1024


def _json(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True).encode()


def blind_records(export, secret):
    """Private coordinator index. Only packet and its empty rating form may leave."""
    if not isinstance(secret, bytes) or len(secret) < 32:
        raise ValueError("无效的盲评密钥")
    bank = json.loads((ROOT / "data/learning_v1/tasks_v1.json").read_text(encoding="utf-8"))
    records = []
    for person in export["people"]:
        for attempt in person["attempts"]:
            if attempt["status"] != "submit":
                continue
            phase = attempt["phase"]
            view, audit = prepare_fixed_advice(bank, person["cohort_id"], phase)
            turns = attempt["turns"]
            if audit != attempt["audit"] or not isinstance(turns, list) or len(turns) != 4:
                raise ValueError("作答或轮换信息不完整")
            stimulus = view["stimulus"]
            sources = {p["id"]: p["text"] for p in stimulus["paragraphs"]}
            for table in stimulus["tables"]:
                for row in table["rows"]:
                    sources[table["id"] + "." + row["row_id"]] = row["cells"]
            validity = None
            sources["AI"] = "\n".join(
                f"{entry['display_label']} · {entry['text']}" for entry in view["fixed_ai_advice_pool"]
            ) + "\n采纳选择 · " + (attempt["choice"] or "未选择")
            if attempt["choice"]:
                advice = resolve_advice(bank, audit, attempt["choice"])
                validity = advice["scoring_key"]["validity_label"]
            packet = dict(claim=stimulus["claim"], sources=sources,
                          turns={f"U{i}": t for i, t in enumerate(turns, 1)})
            for role in ROLES:
                binding = [role, person["pid"], phase, attempt["session_id"], audit, packet]
                key = hmac.digest(secret, _json(binding), "sha256").hex()[:32]
                records.append(dict(pid=person["pid"], phase=phase, role=role, validity=validity,
                                    packet_id=key, packet=dict(blind_packet_id=key, **packet)))
    # Sorting by role-specific pseudorandom IDs yields reproducible independent permutations.
    return sorted(records, key=lambda r: r["packet_id"])


def blind_zip(export, secret):
    records = blind_records(export, secret)
    if not records:
        raise StudyError("暂时没有已提交的作答")
    protocol = (ROOT / "docs/measurement/protocol-v1.md").read_text(encoding="utf-8")
    instructions = (ROOT / "docs/m3/fieldwork.md").read_text(encoding="utf-8").split("<!-- rater -->")[1]
    instructions = "请独立评阅本包作答。不要查找编号与身份的对应关系。\n\n" + instructions[instructions.index("1. 用"):]
    instructions += "\n采纳选择为「未选择」只表示该可选项留空。请依据作答判断，不能仅据此判定拒绝建议。\n\n"
    instructions += protocol[protocol.index("## 5. "):protocol.index("### 6.3")]
    bundle = BytesIO()
    with ZipFile(bundle, "w") as outer:
        for role in ROLES:
            packets = [r["packet"] for r in records if r["role"] == role]
            forms = [_template(p["blind_packet_id"], role) for p in packets]
            payload = BytesIO()
            with ZipFile(payload, "w", compression=ZIP_DEFLATED) as inner:
                inner.writestr("packets.json", _json(packets))
                inner.writestr("ratings.json", _json(forms))
                inner.writestr("instructions.md", instructions)
            outer.writestr(role + ".zip", payload.getvalue())
    return bundle.getvalue()


def redacted_export(export):
    """Allowlist coded fields. Replace exact times with elapsed seconds per person."""
    def select(row, names):
        return {k: row[k] for k in names.split() if k in row and
                (row[k] is None or type(row[k]) in (bool, int, float, str))}

    people = []
    for person in export["people"]:
        item = select(person, "pid stage phase status arm assigned_arm stratum pre_score")
        item["attempts"] = [select(a, "phase status elapsed_seconds acknowledged")
                            for a in person["attempts"]]
        people.append(item)
    events, first = [], {}
    for event in export["events"]:
        row = select(event, "pid action phase status arm assigned_arm score stratum offered delivered "
                     "accepted accept mode elapsed_seconds disturbance external_study tool_change "
                     "success cost_micros wait_ms validity from_arm dismissed context_isolated "
                     "ai_error_disclosure_acknowledged consent adult risk contact")
        row["sequence"] = len(events) + 1
        if event.get("verification") in ("spontaneous", "prompted", "none"):
            row["verification"] = event["verification"]
        row["elapsed"] = int(event["at"] - first.setdefault(event["pid"], event["at"]))
        events.append(row)
    return dict(mode=export["mode"], deleted=export["deleted"], people=people, events=events)


def _unique(pairs):
    body = dict(pairs)
    if len(body) != len(pairs):
        raise ValueError
    return body


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_error(self, code, *args):
        self._send(code, {"error": "无效请求"})

    def _send(self, status, result, mime="application/json", filename=None):
        payload = _json(result) if mime == "application/json" else result
        self.send_response(status)
        self.send_header("Content-Type", mime if mime == "application/zip" else mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; "
                         "base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(payload)

    def _local(self):
        host = f"127.0.0.1:{self.server.server_port}"
        origins = self.headers.get_all("Origin", [])
        return (self.headers.get_all("Host") == [host] and
                (origins == ["http://" + host] or (self.command == "GET" and not origins)))

    def do_GET(self):
        if not self._local():
            return self.send_error(403)
        asset = ASSETS.get(self.path)
        if not asset:
            return self.send_error(404)
        try:
            self._send(200, (ROOT / "app/field" / asset[0]).read_bytes(), asset[1])
        except FileNotFoundError:
            self.send_error(404)

    def do_POST(self):
        try:
            lengths = self.headers.get_all("Content-Length", [])
            if len(lengths) != 1 or not re.fullmatch("[0-9]{1,8}", lengths[0]) or "Transfer-Encoding" in self.headers:
                return self.send_error(400)
            size = int(lengths[0])
            auth = re.fullmatch(r"Bearer ([a-zA-Z0-9_-]{1,128})", self.headers.get("Authorization", ""))
            token = auth[1] if auth else ""
            admin = self.path == "/api/admin"
            if admin and (self.server.secret is None or not hmac.compare_digest(token, self.server.admin)):
                return self.send_error(403)
            if not 0 < size <= (ADMIN_LIMIT if admin else LIMIT):
                self.send_error(413)
                # On Windows, closing with unread bytes can reset the connection
                # before the client receives the 413. Bound cleanup by size and time.
                remaining = min(size, 2 * LIMIT)
                deadline = monotonic() + 0.25
                try:
                    while remaining:
                        timeout = deadline - monotonic()
                        if timeout <= 0:
                            break
                        self.connection.settimeout(timeout)
                        chunk = self.rfile.read1(min(remaining, 8192))
                        if not chunk:
                            break
                        remaining -= len(chunk)
                except OSError:
                    pass
                return
            if (not self._local() or self.path not in ("/api/admin", "/api/study")
                    or self.headers.get_content_type() != "application/json"
                    or len(self.headers.get_all("Authorization", [])) > 1):
                return self.send_error(403)
            raw = self.rfile.read(size)
            if len(raw) != size:
                return self.send_error(400)
            req = json.loads(raw.decode(), object_pairs_hook=_unique)
            if not isinstance(req, dict) or not isinstance(req.get("action"), str):
                return self.send_error(400)
            if size > LIMIT and req["action"] not in ("import_ratings", "adjudicate"):
                return self.send_error(413)
            _json(req)  # Reject unpaired surrogates and non-finite numbers.
        except (ValueError, RecursionError, TypeError):
            return self.send_error(400)
        if not admin and req["action"] != "info" and len(token) != 32:
            return self.send_error(403)
        try:
            if self.path == "/api/admin":
                return self._admin(req)
            self._send(200, self.server.study.handle(req, token or None))
        except StudyError as exc:
            self._send(400, {"error": str(exc)})
        except (ValueError, RecursionError):
            self._send(400, {"error": "数据校验失败"})
        except Exception:
            self._send(503, {"error": "请求未完成，请核对本机服务与研究进度。"})

    def _admin(self, req):
        study = self.server.study
        action = req["action"]
        if action in ("import_ratings", "adjudicate", "pending_cases", "report", "budget"):
            return self._analysis(req)
        if action == "grade" and set(req) == {"action", "pid", "score"}:
            return self._send(200, study.grade(req["pid"], req["score"]))
        if action == "followup" and set(req) == {"action", "pid", "status"}:
            return self._send(200, study.followup(req["pid"], req["status"]))
        if action == "advance" and set(req) == {"action", "pid"}:
            return self._send(200, study.advance(req["pid"]))
        if len(req) != 1:
            return self.send_error(400)
        if action == "invite":
            return self._send(200, study.invite())
        if action == "queue":
            return self._send(200, {"people": study.queue()})
        if action == "export":
            return self._send(200, redacted_export(study.export()), filename="events.json")
        if action == "blind":
            return self._send(200, blind_zip(study.export(), self.server.secret),
                              "application/zip", "ratings-kit.zip")
        self.send_error(400)

    def _analysis(self, req):
        from app import field_ratings
        study, secret = self.server.study, self.server.secret
        study._approval()
        action = req["action"]
        if action == "import_ratings" and set(req) == {"action", "r1", "r2", "reviewer_ids"}:
            # The browser forwards each original JSON text so duplicate keys cannot disappear.
            def forms(data):
                if isinstance(data, str):
                    data = json.loads(data, object_pairs_hook=_unique)
                    _json(data)
                if not isinstance(data, list):
                    raise ValueError
                return data
            return self._send(200, field_ratings.import_ratings(
                study, secret, forms(req["r1"]), forms(req["r2"]), req["reviewer_ids"]))
        if action == "adjudicate" and set(req) == {"action", "decisions"}:
            return self._send(200, field_ratings.adjudicate(study, secret, req["decisions"]))
        if len(req) != 1:
            return self.send_error(400)
        if action == "pending_cases":
            return self._send(200, field_ratings.pending_cases(study, secret))
        if action == "report":
            return self._send(200, field_ratings.report(study, secret), filename="analysis.json")
        if action == "budget":
            return self._send(200, study.provider.summary() if study.provider else None)
        self.send_error(400)


class LocalServer(ThreadingHTTPServer):
    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(15)
        return sock, addr


def make_server(study, admin, port=8766, *, secret):
    server = LocalServer(("127.0.0.1", port), Handler)
    server.study, server.admin, server.secret = study, admin, secret
    return server
