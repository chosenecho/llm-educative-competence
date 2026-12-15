"""Single-user tutor. One atomic, revision-checked change per UI action."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import tempfile
from threading import RLock
import time
from uuid import uuid4

from src.learning import archive, assessment, tutor

VERSION = "m2.1"
MODES = ("direct_analysis", "worked_example", "guided_hints", "audit_ai")
CONTRIBUTORS = ("ai", "learner", "co_constructed", "unknown")
LIMIT = 8 * 1024 * 1024


class Conflict(ValueError):
    """The caller must refresh before making a new change."""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def uid():
    return uuid4().hex


def require(condition, message="档案格式不正确，未修改任何记录"):
    if not condition:
        raise ValueError(message)


def clean(value, limit=8000):
    require(isinstance(value, str) and 0 < len(value.strip()) <= limit, f"请填写 1 至 {limit} 个字符")
    return value.strip()


def blank():
    return {"revision": "empty", "sessions": [], "decisions": {}, "receipts": []}


def find(items, key):
    result = next((item for item in items if item["id"] == key), None)
    require(result is not None, "未找到记录，请刷新后重试")
    return result


def check_settings(s):
    clean(s["goal"], 240)
    require(type(s["minutes"]) is int and 1 <= s["minutes"] <= 240, "时间需为 1 至 240 分钟")
    require(s["mode"] in MODES, "请选择协作方式")


def validate_import(bundle):
    require(bundle.get("version") == VERSION, "档案版本不兼容")
    require(set(bundle) == {"version", "sessions", "decisions"})
    sessions, decisions = bundle["sessions"], bundle["decisions"]
    require(isinstance(sessions, list) and isinstance(decisions, dict))
    require(all(v in ("accepted", "skipped", "declined") for v in decisions.values()))
    seen = set()

    def unique(record):
        key = record["id"]
        require(isinstance(key, str) and re.fullmatch("[a-f0-9]{32}", key))
        require(key not in seen, "档案中存在重复编号")
        seen.add(key)

    for s in sessions:
        unique(s)
        require(s.get("demo_kind") in (None, "answer", "correction"))
        check_settings(s)
        datetime.fromisoformat(s["created_at"])
        require(isinstance(s["events"], list) and isinstance(s["assessments"], list))
        mat = s["material"]
        tutor.validate_material(mat)
        ids = {b["id"] for b in mat["blocks"]}
        for e in s["events"]:
            unique(e)
            require(e["kind"] in ("message", "decision", "calculation"))
            require(e["mode"] in MODES and e["contributor"] in CONTRIBUTORS)
            if e["kind"] == "calculation":
                require(type(e["success"]) is bool)
            if "corrected" in e or "original_contributor" in e:
                require(e["kind"] == "message" and e.get("corrected") is True
                        and e.get("original_contributor") in CONTRIBUTORS)
            datetime.fromisoformat(e["time"])
            clean(e["text"], 80000)
            require(isinstance(e["refs"], list) and len(e["refs"]) == len(set(e["refs"]))
                    and set(e["refs"]) <= ids, "档案中的材料引用已失效")
        for a in s["assessments"]:
            unique(a)
            assessment.validate(a)
        require(sum(a["status"] == "open" for a in s["assessments"]) <= 1)
    require(set(decisions) <= {rid for s in sessions for rid in archive.decision_ids(s)})
    archive.derive(sessions, decisions)


def pack(data):
    # Derived judgements and recommendations are always rebuilt from evidence.
    return {"version": VERSION, "sessions": data["sessions"], "decisions": data["decisions"]}


def record(s, kind, contributor, text, refs=(), **fields):
    event = dict(id=uid(), time=now(), kind=kind, mode=s["mode"], contributor=contributor,
                 text=text, refs=list(refs), **fields)
    s["events"].append(event)
    return event


def mutate(state, req, live):
    op = req["op"]
    sessions = state["sessions"]
    if op == "restore":
        require(not sessions, "恢复需要空档案。请先导出当前记录，再清空。")
        validate_import(req["bundle"])
        state.update(deepcopy(req["bundle"]))
        state.pop("version")
        return
    if op == "clear":
        state.update(blank())
        return
    if op == "new":
        mat = tutor.sample_material() if req.get("sample") else tutor.parse_material(
            clean(req["title"], 150), clean(req["text"], 20000))
        s = dict(id=uid(), goal=clean(req["goal"], 240), minutes=req["minutes"], mode=req["mode"],
                 created_at=now(), material=mat, events=[], assessments=[])
        check_settings(s)
        sessions.append(s)
        return
    if op == "demo":
        require(req.get("kind") in ("answer", "correction"))
        sessions.append(archive.demo(req["kind"]))
        return
    if op == "decide":
        rec = archive.derive(sessions, state["decisions"])["recommendation"]
        require(rec and rec["id"] == req["recommendation_id"], "这条建议已失效")
        require(req["decision"] in ("accepted", "skipped", "declined"))
        state["decisions"][rec["id"]] = req["decision"]
        return
    if not sessions and op in ("chat", "settings", "calculate", "start") and not req.get("session"):
        mutate(state, dict(op="new", sample=True, goal="判断是否值得推荐报名",
                           minutes=10, mode="guided_hints"), live)
        s = sessions[-1]
    else:
        s = find(sessions, req["session"])
    if op == "delete":
        sessions.remove(s)
        for rid in archive.decision_ids(s):
            state["decisions"].pop(rid, None)
        return
    if op == "correct":
        require(req["contributor"] in CONTRIBUTORS)
        corrected = archive.correct(s, req["event"], req["contributor"])
        for rid in archive.decision_ids(s) - archive.decision_ids(corrected):
            state["decisions"].pop(rid, None)
        sessions[sessions.index(s)] = corrected
        return
    if op == "settings":
        s.update(goal=clean(req["goal"], 240), minutes=req["minutes"], mode=req["mode"])
        check_settings(s)
        record(s, "decision", "learner", f"学习目标 · {s['goal']} · {s['minutes']} 分钟")
    elif op == "chat":
        msg = clean(req["message"], 4000)
        refs = req.get("refs", [])
        require(isinstance(refs, list) and len(refs) == len(set(refs))
                and set(refs) <= {b["id"] for b in s["material"]["blocks"]})
        # Only the current lesson goes to the tutor. Never include assessments or the archive.
        context = {k: s[k] for k in ("id", "goal", "minutes", "mode", "created_at", "material", "events")}
        context["selected_refs"] = refs
        result = tutor.reply(context, msg, live=live)
        require(set(result["refs"]) <= {b["id"] for b in s["material"]["blocks"]})
        record(s, "message", "learner", msg, refs)
        record(s, "message", "ai", clean(result["text"], 80000), result["refs"],
               engine="live" if live else "replay")
    elif op == "calculate":
        expr = clean(req["expression"], 160)
        try:
            value = tutor.calculate(expr)
        except (ValueError, ArithmeticError):
            record(s, "calculation", "unknown", f"{expr} · 计算失败，请检查算式", success=False)
        else:
            record(s, "calculation", "co_constructed", f"{expr} = {value}", success=True)
    elif op == "start":
        require(not any(a["status"] == "open" for a in s["assessments"]), "请先完成或跳过当前任务")
        s["assessments"].append(assessment.start(req["task_id"], uid(), now()))
    elif op == "finish":
        attempts = s["assessments"]
        a = find(attempts, req["attempt"])
        require(a["status"] == "open", "这道题已提交")
        attempts[attempts.index(a)] = assessment.finish(
            a, req.get("choice", ""), req.get("answer", ""), now(), skip=req.get("skip") is True)
    else:
        raise ValueError("未知操作")
    sessions.remove(s)
    sessions.append(s)


class Workspace:
    """Single server process. Temporary sessions are separate, memory-only workspaces."""

    def __init__(self, path: Path, *, live=False):
        self.path, self.live = path, live
        self.lock = RLock()
        self.temp = {}
        self.saved = blank()
        if path.exists():
            raw = json.loads(path.read_text(encoding="utf-8"))
            require(raw.pop("version") == VERSION, "本地档案版本不兼容")
            validate_import(pack(raw))
            self.saved = raw

    def _read(self, scope):
        cutoff = time.monotonic() - 3600
        self.temp = {k: pair for k, pair in self.temp.items() if pair[0] >= cutoff}
        if not scope:
            return self.saved
        require(re.fullmatch("[a-f0-9]{32}", scope))
        data = self.temp.get(scope, (0, blank()))[1]
        self.temp[scope] = time.monotonic(), data
        return data

    def _save(self, data, scope):
        payload = json.dumps({"version": VERSION, **data}, ensure_ascii=False, allow_nan=False).encode()
        require(len(payload) < LIMIT, "档案超过 8 MB，请导出后清理旧记录")
        if scope:
            self.temp[scope] = time.monotonic(), data
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, filename = tempfile.mkstemp(dir=self.path.parent)
        try:
            with os.fdopen(fd, "wb") as out:
                out.write(payload)
                out.flush()
                os.fsync(out.fileno())
            os.replace(filename, self.path)
        finally:
            Path(filename).unlink(missing_ok=True)
        self.saved = data

    def _view(self, data, scope):
        sessions = data["sessions"]
        return {
            "version": VERSION, "revision": data["revision"], "live": self.live,
            "saved": not scope, "sample": tutor.sample_material(), "catalog": assessment.catalog(),
            "sessions": [{**s, "assessments": [assessment.public(a) for a in s["assessments"]]} for s in sessions],
            **archive.derive(sessions, data["decisions"]),
        }

    def handle(self, req, scope=""):
        with self.lock:
            state = self._read(scope)
            if req["op"] == "state":
                return self._view(state, scope)
            if req["op"] == "export":
                require(not scope, "临时学习不会写入档案")
                return pack(state)
            if req["op"] == "restore":
                require(not scope, "请先切换到本机档案")
            key = req["request_id"]
            require(isinstance(key, str) and re.fullmatch("[a-f0-9]{32}", key), "请求编号无效")
            if key in state["receipts"]:
                return self._view(state, scope)
            if req["revision"] != state["revision"]:
                raise Conflict("档案已更新，请刷新确认最新记录")
            data = deepcopy(state)
            mutate(data, req, self.live)
            data["revision"] = uid()
            data["receipts"] = (data["receipts"] + [key])[-256:]
            view = self._view(data, scope)
            self._save(data, scope)
            return view
