"""Opt-in field teaching. A durable reservation precedes any network I/O."""
from contextlib import closing, contextmanager
from decimal import Decimal, ROUND_CEILING
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import re
import secrets
import sqlite3
import subprocess
from threading import Thread

from app.study import MODES, ROOT, StudyError, _outside, _text
from src.learning.live_check import GOAL, REFS, ROUTE, gateway, measure, prices
from src.learning.pilot import LESSON

DEFAULT = dict(person_limit_micros=1_000_000, batch_limit_micros=24_000_000, reserve_micros=10_000)
MAX_OUTPUT = 2048


def _hash(value):
    return sha256(value.encode()).hexdigest()


def _budget(mode, approval):
    if mode == "synthetic" and approval is None:
        return DEFAULT.copy()
    if mode in ("walkthrough", "pilot") and approval:
        try:
            doc = json.loads(_outside(approval).read_bytes())
            budget = doc["budget"]
            if (doc["mode"] == mode and doc["provider"] == "live" and budget.keys() == DEFAULT.keys()
                    and all(type(n) is int and 0 < n <= 10**12 for n in budget.values())
                    and budget["reserve_micros"] <= min(budget["person_limit_micros"], budget["batch_limit_micros"])):
                return budget
        except (ValueError, OSError, KeyError, TypeError, AttributeError):
            pass
    raise StudyError("在线教学需要与现场签核一致的有效额度。")


def _micros(amount):
    return int((amount * 10**6).to_integral_value(rounding=ROUND_CEILING))


def _teach(mode, message, reserve, meter):
    """Run the frozen product entry point with a child-only one-shot relay credential."""
    payload = dict(goal=GOAL, minutes=10, mode=mode, title=LESSON["title"], selected_refs=REFS,
                   blocks=[dict(id=b["id"], text=b["text"]) for b in LESSON["blocks"]],
                   history=[], message=message)
    key = os.environ.get("LLM_API_KEY", "")
    rates = prices(gateway("GET", "models", None, key))
    token = secrets.token_hex(32)

    class Relay(BaseHTTPRequestHandler):
        timeout = 5

        def log_message(self, *_):
            pass

        def do_POST(self):
            try:
                if (self.path != "/v1/chat/completions" or self.headers.get("Authorization") != "Bearer " + token
                        or meter.get("sent") or not 0 < int(self.headers["Content-Length"]) <= 65536):
                    raise ValueError()
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                system, user = body["messages"]
                if (body.keys() != {"model", "messages", "stream"} or body["model"] != ROUTE
                        or body["stream"] is not False or system.keys() != {"role", "content"}
                        or system["role"] != "system" or not system["content"].startswith("你是成人数据判断导师。")
                        or user.keys() != {"role", "content"} or user["role"] != "user"
                        or json.loads(user["content"]) != payload):
                    raise ValueError()
                body["max_tokens"] = MAX_OUTPUT
                raw = json.dumps(body, ensure_ascii=False).encode()
                # Conservative estimate using UTF-8 bytes plus a template allowance.
                if _micros((len(raw) + 512) * rates["prompt"] + MAX_OUTPUT * rates["completion"]) > reserve:
                    raise ValueError()
                meter["sent"] = True
                reply = gateway("POST", "chat/completions", raw, key)
                measured = measure(reply, rates)
                meter["cost"] = _micros(Decimal(measured["estimated_cost"]))
                content = reply["choices"][0]["message"]["content"]
                data = json.dumps(dict(choices=[dict(message=dict(content=content))])).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except Exception:
                self.send_error(502)

    with HTTPServer(("127.0.0.1", 0), Relay) as server:
        thread = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            env = dict(os.environ, LLM_BASE_URL=f"http://127.0.0.1:{server.server_port}/v1",
                       NODE_USE_ENV_PROXY="0", NO_PROXY="127.0.0.1",
                       LLM_API_KEY=token, LLM_MODEL=ROUTE)
            result = subprocess.run(["node", str(ROOT / "pi_bench/product_tutor.mjs")],
                                    input=json.dumps(payload), env=env, capture_output=True,
                                    encoding="utf-8", timeout=45, check=True)
        finally:
            server.shutdown()
            thread.join()
    answer = json.loads(result.stdout)
    text, refs = answer["text"], answer["refs"]
    actual = list(dict.fromkeys(re.findall(r"\[(P\d+|T\d+\.R\d+)\]", text)))
    if (not _text(text, 16000) or not refs or refs != actual
            or not set(refs) <= {b["id"] for b in LESSON["blocks"]}):
        raise ValueError()
    return dict(text=text, citations=refs, cost_micros=meter["cost"])


class FieldProvider:
    def __init__(self, directory, cleanup_only=False, *, mode="synthetic", approval=None):
        directory = _outside(directory)
        self.path = directory / "provider.sqlite3"
        self.cleanup_only = cleanup_only
        self.mode, self.approval = mode, approval
        existing = self.path.exists()
        if (self.path.is_symlink() or existing and self.path.stat().st_nlink != 1
                or not existing and (cleanup_only or (directory / "study.sqlite3").exists())):
            raise StudyError("请核对原在线教学账本。")
        budget = None if cleanup_only else _budget(mode, approval)
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self._db(create=not existing) as db:
            if not existing:
                db.execute("CREATE TABLE config(mode TEXT, budget TEXT)")
                db.execute("INSERT INTO config VALUES(?,?)", (mode, json.dumps(budget)))
                db.execute("CREATE TABLE erased(person TEXT PRIMARY KEY)")
                db.execute("""CREATE TABLE calls(
                    person TEXT, op TEXT, digest TEXT, result TEXT, cost INTEGER, held INTEGER,
                    success INTEGER DEFAULT 0, UNIQUE(person,op))""")
            stored_mode, stored = db.execute("SELECT mode,budget FROM config").fetchone()
            self.budget = json.loads(stored)
            if not cleanup_only and (stored_mode != mode or budget != self.budget):
                raise StudyError("在线教学账本与签核额度或模式不一致。")

    @contextmanager
    def _db(self, *, create=False):
        if create:
            os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, isolation_level=None)) as db:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()

    def reply_for_study(self, pid, op, mode, message):
        # Study owns the receipt. Never persist a response here after withdrawal.
        return self.reply(pid, op, mode, message, cache=False)

    def reply(self, pid, op, mode, message, *, cache=True):
        if self.cleanup_only or mode not in MODES or not _text(message, 4000):
            raise StudyError("当前不可使用在线教学。")
        if self.budget != _budget(self.mode, self.approval):
            raise StudyError("在线额度已变更。")
        person, op = _hash(pid), _hash(op)
        digest = _hash(json.dumps([mode, message]))
        reserve = self.budget["reserve_micros"]
        with self._db() as db:
            if db.execute("SELECT 1 FROM erased WHERE person=?", (person,)).fetchone():
                raise StudyError("记录已删除。")
            row = db.execute("SELECT digest,result FROM calls WHERE person=? AND op=?", (person, op)).fetchone()
            if row:
                if row[0] == digest and row[1]:
                    return json.loads(row[1])
                raise StudyError("操作冲突、未完成或已失败。")
            total, individual = db.execute(
                "SELECT coalesce(sum(held),0),coalesce(sum(held) FILTER(WHERE person=?),0) FROM calls",
                (person,)).fetchone()
            if (total + reserve > self.budget["batch_limit_micros"]
                    or individual + reserve > self.budget["person_limit_micros"]):
                raise StudyError("额度不足。")
            db.execute("INSERT INTO calls(person,op,digest,held) VALUES(?,?,?,?)", (person, op, digest, reserve))
        meter = {}
        try:
            answer = _teach(mode, message, reserve, meter)
        except Exception:
            answer = None
        cost = meter.get("cost")
        if cost is None or cost > reserve:
            answer = None
        with self._db() as db:
            changed = db.execute("""UPDATE calls SET result=?,cost=?,held=?,success=?
                                    WHERE person=? AND op=?""",
                                 (json.dumps(answer) if answer and cache else None, cost,
                                  reserve if cost is None else cost, int(bool(answer)), person, op))
            if not changed.rowcount or not answer:
                answer = None
        if not answer:
            raise StudyError("在线教学失败，请核对额度和服务状态。")
        return answer

    def delete(self, pid):
        person = _hash(pid)
        with self._db() as db:
            db.execute("INSERT OR IGNORE INTO erased VALUES(?)", (person,))
            db.execute("UPDATE calls SET person=NULL, op=NULL, digest=NULL, result=NULL WHERE person=?", (person,))

    def summary(self):
        with self._db() as db:
            n, ok, unknown, known, held = db.execute("""SELECT count(*),coalesce(sum(success),0),
                count(*)-count(cost),coalesce(sum(cost),0),coalesce(sum(held) FILTER(WHERE cost IS NULL),0)
                FROM calls""").fetchone()
        return dict(route=ROUTE, calls=n, successes=ok, unknown=unknown, known_micros=known,
                    reserved_micros=held, estimated_micros=None if unknown else known, **self.budget)
