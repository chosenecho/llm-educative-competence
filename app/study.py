"""M3 field state machine. Only the participant projection crosses the public API."""
from __future__ import annotations

from contextlib import closing, contextmanager, nullcontext
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import secrets
import sqlite3
import time

from src.learning import tutor
from src.learning.pilot import ARMS, DAY, DISCLOSURE, LESSON
from src.learning.protocol_v1 import load_json, validate_task_bank
from src.learning.rotation import DISPLAY_LABELS, prepare_fixed_advice, resolve_advice

ROOT = Path(__file__).resolve().parents[1]
RELEASE = "m3.field.1"
NOTICE = ("仅供虚构资料演练，尚未开放真人研究。请勿填写姓名、联系方式或其他个人信息。"
          "研究比较一次主动建议与按需帮助。成年、自愿参加，可直接求助、拒绝、切换、跳题或退出。"
          "前测后学习最多 10 分钟，完成即时测验，目标第 7 天复测。"
          "本机研究库保存研究编号、同意、作答、对话、操作、时间、反馈和费用，供协调人检查。"
          "退出停止后续记录和联系，保留已有数据。删除清除本地个人记录，外部副本须另行核实。"
          "演练结束请删除并由主持人清理目录及导出物。不录音，无报酬。")
SECTIONS = ("purpose", "duration", "data", "storage", "retention", "provider_terms",
            "withdrawal", "compensation", "ethics")
CHECKS = ("ethics", "consent", "privacy", "deletion", "provider", "budget", "subject_review",
          "isolation", "version", "withdrawal")
PILOT_CHECKS = ("independent_ratings", "adjudication", "walkthrough_retest", "analysis", "followup")
MODES = ("direct_analysis", "worked_example", "guided_hints", "audit_ai")
PROMPT = "要检查一下两组人原本是否相似吗？"
HINT = "比较两组上月的借阅量，再分别计算各组从上月到本月的变化。"
SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS people (pid TEXT PRIMARY KEY, credential TEXT UNIQUE NOT NULL, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, pid TEXT REFERENCES people ON DELETE CASCADE,
    at INTEGER NOT NULL, action TEXT NOT NULL, fields TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS receipts (
    pid TEXT REFERENCES people ON DELETE CASCADE, op TEXT, digest TEXT, PRIMARY KEY(pid,op));
CREATE TABLE IF NOT EXISTS ratings (
    pid TEXT REFERENCES people ON DELETE CASCADE, key TEXT, value TEXT, PRIMARY KEY(pid,key));
"""


class StudyError(ValueError):
    """Fixed messages safe to return through the loopback handler."""


def _require(ok, message="当前阶段不允许该操作或参数不正确。"):
    if not ok:
        raise StudyError(message)


def _json(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))


def _hash(text):
    return sha256(text.encode()).hexdigest()


def _text(value, limit=2000):
    return (type(value) is str and 0 < len(value.strip()) and len(value) <= limit
            and value.replace("\n", "").replace("\r", "").replace("\t", "").isprintable())


def _outside(path):
    path = Path(path).expanduser().resolve()
    _require(not path.is_relative_to(ROOT), "研究文件必须保存在仓库外。")
    return path


def _read(db, key):
    return json.loads(db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()[0])


def _set(db, key, value):
    db.execute("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, _json(value)))


def _event(db, p, at, action, **fields):
    # Only call-site selected scalar fields. Never log a request, op, credential or free text.
    return db.execute("INSERT INTO events(pid,at,action,fields) VALUES(?,?,?,?)",
                      (p["pid"], at, action, _json(fields))).lastrowid


def _save(db, p, at):
    p["rev"] += 1
    p["last"] = at
    db.execute("UPDATE people SET body=? WHERE pid=?", (_json(p), p["pid"]))


def _person(db, pid):
    _require(type(pid) is str)
    row = db.execute("SELECT body FROM people WHERE pid=?", (pid,)).fetchone()
    _require(row, "编号无效。")
    return json.loads(row[0])


def _draw(db, name, options):
    remaining = _read(db, name)
    if not remaining:
        remaining = list(options)
        secrets.SystemRandom().shuffle(remaining)
    chosen = remaining.pop()
    _set(db, name, remaining)
    return chosen


def _window(p, at):
    anchor = p["anchor"]
    if anchor is None:
        return dict(anchor=None, opens=None, closes=None, followup=None)
    start, end = anchor + 6 * DAY, anchor + 8 * DAY
    return dict(anchor=anchor, opens=start, closes=end,
                followup="early" if at < start else "late" if at > end else "due")


def _delayed_finished(p):
    return any(a["phase"] == "delayed_7d" and a["status"] in ("submit", "skip") for a in p["attempts"])


def _followup_eligible(p):
    return p["anchor"] is not None and p["stage"] not in ("withdrawn", "done") and not _delayed_finished(p)


def _followup_status(p):
    # Legacy databases allowed missed entries during post-test feedback. Preserve the audit event.
    return None if p["status"] == "missed" and _delayed_finished(p) else p["status"]


def _stage(p, at):
    if _followup_eligible(p) and _window(p, at)["followup"] == "late":
        return "late"
    if p["phase"] == "delayed_7d" and p["stage"] in ("waiting", "risk", "assessment"):
        window = _window(p, at)["followup"]
        if window == "due" and p["stage"] == "waiting":
            return "followup"
    return p["stage"]


class Study:
    """Coordinator methods are trusted local calls. handle() is the participant API."""

    def __init__(self, directory, *, clock=time.time, mode="synthetic", approval=None, provider=None,
                 cleanup_only=False):
        _require(mode in ("synthetic", "walkthrough", "pilot"), "未知研究环境。")
        self.directory = _outside(directory)
        self.clock, self.mode, self.provider = clock, mode, provider
        self.service = "live" if provider is not None else "replay"
        self.version = RELEASE
        self.notice = NOTICE + ("使用本机回放，不调用外部模型，无真实费用。" if provider is None
                                else "使用外部适配器，问题可能发送给模型服务并计费。")
        self.approval = None
        self.digest = None
        self.cleanup_only = cleanup_only
        if cleanup_only:
            _require((self.directory / "study.sqlite3").is_file(), "清理模式只能读取已有的研究库。")
            self.notice = "研究已暂停，仅供凭原研究码退出、撤销联系或删除个人记录。"
        elif mode == "synthetic":
            _require(approval is None, "演练不能加载真人签核。")
        else:
            _require(approval, "现场未签核，禁止启动。")
            self.approval = _outside(approval)
            self._approval()
        self.bank = load_json(ROOT / "data/learning_v1/tasks_v1.json")
        _require(not validate_task_bank(self.bank), "题库未通过校验。")
        self.cohorts = [r["cohort_id"] for r in self.bank["rotation_schedule"]["cohorts"]]
        self.directory.mkdir(parents=True, mode=0o700, exist_ok=True)
        self.path = self.directory / "study.sqlite3"
        _require(not self.path.is_symlink() and (not self.path.exists() or self.path.stat().st_nlink == 1),
                 "研究库不能是链接文件。")
        binding = [RELEASE, mode, self.service, self.digest, _hash(_json(self.bank)), LESSON["version"]]
        with self.transaction() as db:
            if cleanup_only:
                previous = _read(db, "binding")
                _require(previous[:3] == binding[:3], "清理模式须匹配原环境与教学服务。")
                return
            for command in SCHEMA.split(";"):
                if command.strip():
                    db.execute(command)
            if db.execute("SELECT 1 FROM settings WHERE key='binding'").fetchone():
                _require(_read(db, "binding") == binding, "目录已绑定其他版本、环境、签核或教学服务。")
            else:
                _set(db, "binding", binding)
                for key in ("rotation", "low", "high"):
                    _set(db, key, [])
                _set(db, "enrolled", 0)
                _set(db, "deleted", 0)

    def _approval(self):
        _require(not self.cleanup_only, "清理模式禁止研究操作。")
        if self.approval is None:
            return
        try:
            raw = self.approval.read_bytes()
            doc = json.loads(raw)
            digest = sha256(raw).hexdigest()
            checks = CHECKS + (PILOT_CHECKS if self.mode == "pilot" else ())
            valid = (self.digest in (None, digest) and doc["release"] == RELEASE
                     and doc["mode"] == self.mode and doc["provider"] == self.service
                     and type(doc["signed_at"]) is int and type(doc["expires"]) is int
                     and 0 < doc["signed_at"] <= self.clock() < doc["expires"]
                     and _text(doc["signed_by"], 100) and _text(doc["version"], 100)
                     and all(_text(doc["notice"][k]) for k in SECTIONS)
                     and all(_text(doc["checks"][k], 500) for k in checks)
                     and (self.mode != "pilot" or type(doc["independent_completions"]) is int
                          and doc["independent_completions"] >= 4))
            if valid:
                self.digest = digest
                self.version = doc["version"]
                self.notice = "\n".join(doc["notice"][k] for k in SECTIONS)
                return
        except (OSError, ValueError, KeyError, TypeError):
            pass
        raise StudyError("现场签核缺失、过期、不完整或已变更。")

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.path, timeout=30, isolation_level=None)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()

    def invite(self):
        self._approval()
        pid, code = "P" + secrets.token_hex(8), secrets.token_urlsafe(24)
        p = dict(pid=pid, rev=0, stage="welcome", phase=None, last=0, contact=False, booked=None,
                 cohort_id=None, assigned_arm=None, arm=None, stratum=None, pre_score=None,
                 anchor=None, status=None, attempts=[], messages=[])
        with self.transaction() as db:
            db.execute("INSERT INTO people VALUES(?,?,?)", (pid, _hash(code), _json(p)))
        return dict(pid=pid, code=code)

    def _now(self, p):
        return int(self.clock()) + p.get("offset", 0)

    def advance(self, pid):
        self._approval()
        _require(self.mode == "synthetic", "仅合成演练可以快进。")
        with self.transaction() as db:
            p = _person(db, pid)
            at = self._now(p)
            _require(_stage(p, at) == "waiting" and "offset" not in p and at >= p["last"])
            target = p["anchor"] + 7 * DAY
            p["offset"] = target - at
            _event(db, p, at, "advance", target=target)
            _save(db, p, target)
            return dict(pid=pid, now=target)

    def _base(self, at):
        return dict(mode=self.mode, provider=self.service, version=self.version, notice=self.notice,
                    disclosure=DISCLOSURE, stage="welcome", now=at, rev=0, cleanup_only=self.cleanup_only)

    def _feedback(self, p):
        if not p["attempts"]:
            return ""
        audit = p["attempts"][-1]["audit"]
        task = next(t for t in self.bank["tasks"] if t["task_id"] == audit["task_id"])
        guide = task["debrief_and_correction"]
        return "\n".join([guide["truth_summary"]] + [
            f"{label} · {guide['advice_corrections'][aid]}"
            for label, aid in audit["display_to_advice_id"].items()])

    def _public(self, p, at):
        stage = _stage(p, at)
        out = self._base(at)
        out.update(pid=p["pid"], rev=p["rev"], stage=stage, phase=p["phase"], contact=p["contact"])
        try:
            self._approval()
        except StudyError:
            out.update(stage="withdrawn" if stage == "withdrawn" else "paused", cleanup_only=True,
                       notice="研究已暂停，仅供退出、撤销联系或删除个人记录。")
            if stage == "withdrawn":
                out["feedback"] = self._feedback(p)
            return out
        if stage == "assessment":
            out["view"] = prepare_fixed_advice(self.bank, p["cohort_id"], p["phase"])[0]
        if stage == "learning":
            for k in ("arm", "initial", "deadline", "messages", "delivered", "hint"):
                out[k] = p[k]
            out["prompt"] = PROMPT if p["pending"] and at < p["deadline"] else ""
            out["expired"] = p["deadline"] is not None and at >= p["deadline"]
            if out["expired"]:
                out.update(lesson=dict(title="学习已结束", blocks=[]), messages=[], hint="", initial="")
            elif p["deadline"] is not None:
                out["lesson"] = deepcopy(LESSON)
            if p.get("help_failed"):
                out["error"] = "本次求助尚未确认成功，请联系主持人核对。"
        if stage in ("waiting", "followup", "late"):
            out.update(**_window(p, at), booked=p["booked"])
        if stage in ("feedback", "withdrawn", "late"):
            out["feedback"] = (self._feedback(p) if p["attempts"] and not
                               p["attempts"][-1]["acknowledged"] else "")
        return out

    def handle(self, req, token=None):
        _require(type(req) is dict and type(req.get("action")) is str)
        if req == {"action": "info"}:
            return self._base(int(self.clock()))
        action = req["action"]
        _require(type(token) is str and re.fullmatch(r"[A-Za-z0-9_-]{32}", token), "研究码无效。")
        with self.transaction() as db:
            row = db.execute("SELECT body FROM people WHERE credential=?", (_hash(token),)).fetchone()
            _require(row, "研究码无效或记录已删除。")
            p = json.loads(row[0])
            at = self._now(p)
            if req == {"action": "state"}:
                return self._public(p, at)
            op, rev = req.get("op"), req.get("rev")
            _require(type(op) is str and re.fullmatch(r"[\w-]{1,128}", op, re.ASCII) and type(rev) is int)
            key, digest = _hash(op), _hash(_json(req))
            pid = p["pid"]
            receipt = db.execute("SELECT digest FROM receipts WHERE pid=? AND op=?", (pid, key)).fetchone()
            if receipt:
                _require(receipt[0] == digest, "操作编号冲突。")
                return self._public(p, at)
            data = {k: v for k, v in req.items() if k not in ("action", "op", "rev")}
            if action == "delete" and not data:
                feedback = (self._feedback(p) if p["attempts"] and not
                            p["attempts"][-1]["acknowledged"] else "")
                if self.provider is not None:
                    try:
                        self.provider.delete(pid)
                    except Exception:
                        # Withdrawal must survive a provider outage. A subsequent delete retries cleanup.
                        if p["stage"] != "withdrawn":
                            self._step(db, p, "withdraw", {}, at)
                            _save(db, p, max(at, p["last"]))
                        return dict(self._public(p, at), error="已停止参与与联系。适配器清理失败，记录尚未删除，请重试删除。")
                if p["cohort_id"]:
                    _set(db, "deleted", _read(db, "deleted") + 1)
                db.execute("DELETE FROM people WHERE pid=?", (pid,))
                return dict(self._base(at), stage="deleted", feedback=feedback, contact=False)
            if action != "withdraw":
                _require(rev == p["rev"], "记录已更新，请刷新后重试。")
            if action != "withdraw" and not (action == "contact" and data.get("contact") is False):
                self._approval()
                _require(at >= p["last"], "服务器时间异常。")
            reservation = self._step(db, p, action, data, at)
            _save(db, p, max(at, self._now(p), p["last"]))
            db.execute("INSERT INTO receipts VALUES(?,?,?)", (pid, key, digest))
            if reservation is None:
                return self._public(p, p["last"])
        # The receipt and conservative audit entry are durable before network I/O.
        return self._external_help(pid, p["rev"], key, reservation, **data)

    def _external_help(self, pid, rev, key, event_id, mode, message):
        start = time.monotonic()
        try:
            reply = getattr(self.provider, "reply_for_study", self.provider.reply)(pid, key, mode, message)
            text, refs, cost = reply["text"], reply["citations"], reply["cost_micros"]
            _require(_text(text, 16000) and type(refs) is list and refs and set(refs) <= {
                b["id"] for b in LESSON["blocks"]} and type(cost) is int and cost >= 0)
        except Exception:
            cost = None
        elapsed = round(1000 * (time.monotonic() - start))
        with self.transaction() as db:
            p = _person(db, pid)
            at = self._now(p)
            if p["rev"] != rev or p["stage"] != "learning":
                return self._public(p, at)
            self._approval()
            _require(at >= p["last"], "服务器时间异常。")
            late = at >= p["deadline"]
            p["help_failed"] = cost is None
            p["wait_ms"] += elapsed
            if cost is not None and not late:
                p["messages"].append(dict(mode=mode, message=message, text=text, citations=refs))
            fields = dict(mode=mode, wait_ms=elapsed, cost_micros=cost, success=cost is not None, late=late)
            updated = db.execute("UPDATE events SET fields=? WHERE id=? AND pid=? AND action='help'",
                                 (_json(fields), event_id, pid))
            _require(updated.rowcount == 1)
            _save(db, p, at)
            return self._public(p, at)

    def _step(self, db, p, action, d, at):
        stage, phase = _stage(p, at), p["phase"]
        keys = d.keys()
        if action == "withdraw" and not d:
            _require(stage != "withdrawn")
            if p["attempts"] and p["attempts"][-1]["status"] == "open":
                attempt = p["attempts"][-1]
                attempt.update(status="withdraw", elapsed_seconds=max(0, at - attempt["started"]))
            p.update(stage="withdrawn", contact=False, booked=None)
            _event(db, p, at, action, phase=phase, previous_stage=stage)
            return
        _require(stage != "withdrawn", "已经退出。")
        if action == "ack_feedback" and not d and stage in ("feedback", "late"):
            _require(p["attempts"] and not p["attempts"][-1]["acknowledged"])
            attempt = p["attempts"][-1]
            attempt["acknowledged"] = True
            if stage == "feedback":
                if phase == "pre" and attempt["status"] == "submit":
                    p["stage"] = "grading"
                elif phase == "immediate":
                    p.update(phase="delayed_7d", stage="waiting")
                else:
                    p["stage"] = "done"
            if stage == "late":
                if attempt["status"] == "open":
                    attempt.update(status="late", elapsed_seconds=at - attempt["started"])
                p["stage"] = "late"
            _event(db, p, at, action, phase=phase, session_id=attempt["session_id"])
            return
        if action == "enroll" and stage == "welcome":
            _require(keys == {"adult", "consent", "risk", "contact", "version"}
                     and all(d[k] is True for k in ("adult", "consent", "risk"))
                     and type(d["contact"]) is bool and d["version"] == self.version, "须确认成年、自愿同意和风险。")
            count = _read(db, "enrolled")
            _require(count < (6 if self.mode == "walkthrough" else 24), "本批名额已满。")
            _set(db, "enrolled", count + 1)
            p.update(stage="risk", phase="pre", cohort_id=_draw(db, "rotation", self.cohorts),
                     consent_version=self.version, contact=d["contact"], enrolled_at=at)
            _event(db, p, at, action, cohort_id=p["cohort_id"], version=self.version, consent=True,
                   adult=True, risk=True, contact=p["contact"])
            return
        _require(stage != "welcome")
        if action == "contact" and keys == {"contact"} and type(d["contact"]) is bool:
            p["contact"] = d["contact"]
            if not d["contact"]:
                p["booked"] = None
            _event(db, p, at, action, contact=p["contact"])
            return
        if action == "book" and stage in ("waiting", "followup") and keys == {"at"}:
            window = _window(p, at)
            _require(p["contact"] and type(d["at"]) is int and max(window["opens"], at) <= d["at"] <= window["closes"],
                     "须同意联系并选择随访窗口内的时间。")
            p["booked"] = d["at"]
            _event(db, p, at, action, booked=d["at"])
            return
        if stage == "followup" and action == "context":
            _require(keys == {"external_study", "tool_change"} and all(
                value is None or type(value) is bool for value in d.values()))
            p.update(stage="risk", external_study=d["external_study"], tool_change=d["tool_change"])
            _event(db, p, at, action, external_study=d["external_study"], tool_change=d["tool_change"])
            return
        if stage == "risk" and action == "open":
            _require(keys == {"phase", "ack", "version"} and d["phase"] == phase and d["ack"] is True
                     and d["version"] == self.version, "请确认本次测验的错误风险。")
            _, audit = prepare_fixed_advice(self.bank, p["cohort_id"], phase)
            session_id = "ses_" + secrets.token_hex(12)
            p["attempts"].append(dict(session_id=session_id, phase=phase, started=at, audit=audit,
                                      status="open", elapsed_seconds=None, turns=None, choice=None,
                                      validity=None, acknowledged=False, tool_condition="ai_fixed_advice"))
            p["stage"] = "assessment"
            _event(db, p, at, action, phase=phase, session_id=session_id, task_id=audit["task_id"],
                   tool_condition="ai_fixed_advice", context_isolated=True, version=self.version,
                   ai_error_disclosure_acknowledged=True)
            return
        if stage == "assessment" and action in ("submit", "skip"):
            attempt = p["attempts"][-1]
            if action == "submit":
                turns, choice = d.get("turns"), d.get("choice")
                _require(keys == {"turns", "choice"} and type(turns) is list and len(turns) == 4
                         and all(t == "" or _text(t) for t in turns) and _text(turns[-1])
                         and choice in ("", *DISPLAY_LABELS), "请核对四项作答和建议选择，终判不能为空。")
                attempt.update(turns=turns, choice=choice)
                if choice:
                    advice = resolve_advice(self.bank, attempt["audit"], choice)
                    attempt["validity"] = advice["scoring_key"]["validity_label"]
            else:
                _require(not d)
            attempt.update(status=action, elapsed_seconds=at - attempt["started"], ended=at)
            p["stage"] = "feedback"
            if phase == "immediate":
                p["anchor"] = at
            elif phase == "delayed_7d":
                p["booked"] = None
            _event(db, p, at, action, phase=phase, session_id=attempt["session_id"],
                   elapsed_seconds=attempt["elapsed_seconds"], choice=attempt["choice"], validity=attempt["validity"])
            return
        _require(stage == "learning")
        return self._learn(db, p, action, d, at)

    def _learn(self, db, p, action, d, at):
        if action == "start" and not d and p["deadline"] is None:
            p.update(started=at, deadline=at + 600)
            _event(db, p, at, action, deadline=p["deadline"])
            return
        if action == "switch" and d.keys() == {"arm"}:
            _require(p["deadline"] is None or at < p["deadline"])
            _require(d["arm"] in ARMS and d["arm"] != p["arm"])
            _event(db, p, at, action, from_arm=p["arm"], arm=d["arm"], dismissed=p["pending"])
            p.update(arm=d["arm"], pending=False)
            return
        _require(p["deadline"] is not None)
        if action == "end" and d.keys() in ({"disturbance"}, {"disturbance", "verification"}):
            value = d["disturbance"]
            _require(value is None or type(value) is int and 0 <= value <= 3)
            verification = d.get("verification")
            _require(verification in (None, "spontaneous", "prompted", "none"))
            elapsed = min(600, at - p["started"])
            p.update(stage="risk", phase="immediate", disturbance=value, verification=verification,
                     learning_seconds=elapsed, pending=False)
            _event(db, p, at, action, elapsed_seconds=elapsed, disturbance=value, wait_ms=p["wait_ms"],
                   verification=verification)
            return
        _require(at < p["deadline"], "学习时间已到，请结束学习。")
        p["help_failed"] = False
        if action == "initial" and d.keys() == {"answer"} and not p["initial"]:
            _require(_text(d["answer"]))
            p.update(initial=d["answer"].strip(), pending=p["arm"] == "proactive")
            _event(db, p, at, action, offered=p["pending"], arm=p["arm"])
        elif action == "delivered" and not d and p["pending"] and not p["delivered"]:
            p["delivered"] = True
            _event(db, p, at, action)
        elif action == "decide" and p["pending"] and p["delivered"]:
            _require(d.keys() == {"accept"} and type(d["accept"]) is bool)
            p.update(pending=False, hint=HINT if d["accept"] else "")
            _event(db, p, at, action, accept=d["accept"])
        elif action == "help" and d.keys() == {"mode", "message"}:
            mode, message = d["mode"], d["message"]
            _require(mode in MODES and _text(message, 4000) and len(p["messages"]) < 100)
            if self.provider is not None:
                p["help_failed"] = True
                return _event(db, p, at, action, mode=mode, wait_ms=None, cost_micros=None,
                              success=False, late=None)
            start = time.monotonic()
            history = [dict(mode=m["mode"], kind="message", contributor="ai") for m in p["messages"]]
            reply = tutor.reply(dict(material=LESSON, events=history, mode=mode), message)
            elapsed = round(1000 * (time.monotonic() - start))
            p["wait_ms"] += elapsed
            late = self._now(p) >= p["deadline"]
            if not late:
                p["messages"].append(dict(mode=mode, message=message, text=reply["text"], citations=reply["refs"]))
            _event(db, p, at, action, mode=mode, wait_ms=elapsed, cost_micros=0, success=True, late=late)
        else:
            raise StudyError("当前阶段不允许该操作或参数不正确。")

    def grade(self, pid, score):
        self._approval()
        _require(type(score) is int and 0 <= score <= 8, "请输入 0–8 整数分。")
        with self.transaction() as db:
            p = _person(db, pid)
            at = self._now(p)
            _require(p["stage"] == "grading" and at >= p["last"], "前测尚未完成或已经分组。")
            stratum = "low" if score <= 4 else "high"
            arm = _draw(db, stratum, ARMS)
            p.update(stage="learning", phase=None, pre_score=score, stratum=stratum,
                     assigned_arm=arm, arm=arm, pending=False, delivered=False, initial="", hint="",
                     deadline=None, wait_ms=0)
            _event(db, p, at, "grade", score=score, stratum=stratum, arm=arm)
            _save(db, p, at)
            return dict(pid=pid, stage=p["stage"])

    def followup(self, pid, status):
        self._approval()
        _require(status in ("missed", "unreachable", "declined", "technical", "scheduled"))
        with self.transaction() as db:
            p = _person(db, pid)
            at = self._now(p)
            _require(_followup_eligible(p) and at >= p["last"])
            if status in ("scheduled", "unreachable"):
                _require(p["contact"] and _window(p, at)["followup"] != "late", "当前不可随访联系。")
            if status == "missed":
                _require(_window(p, at)["followup"] == "late", "尚未超过随访截止时间。")
            if status == "declined":
                p.update(contact=False, booked=None)
            p["status"] = status
            _event(db, p, at, "followup", status=status)
            _save(db, p, at)
            return dict(pid=pid, status=status)

    def queue(self):
        self._approval()
        rows = []
        with self.transaction() as db:
            for (body,) in db.execute("SELECT body FROM people ORDER BY rowid"):
                p = json.loads(body)
                at = self._now(p)
                row = {k: p[k] for k in ("pid", "phase", "contact", "booked")}
                row.update(**_window(p, at), status=_followup_status(p), stage=_stage(p, at), pre=None)
                if row["stage"] == "grading":
                    attempt = p["attempts"][0]
                    row["pre"] = dict(view=prepare_fixed_advice(self.bank, p["cohort_id"], "pre")[0],
                                      turns=attempt["turns"], choice=attempt["choice"])
                row["followup_eligible"] = _followup_eligible(p)
                if not row["followup_eligible"] or row["followup"] == "late" or not row["contact"]:
                    row.update(followup=None, booked=None)
                rows.append(row)
        return rows

    def export(self, db=None):
        self._approval()
        with (self.transaction() if db is None else nullcontext(db)) as db:
            at = int(self.clock())
            people = []
            for (body,) in db.execute("SELECT body FROM people ORDER BY rowid"):
                p = json.loads(body)
                if p["cohort_id"]:
                    p["stage"] = _stage(p, self._now(p))
                    p["status"] = _followup_status(p)
                    people.append(p)
            events = [dict(event_id=f"evt_{num:06d}", pid=pid, at=stamp, action=action, **json.loads(fields))
                      for num, pid, stamp, action, fields in db.execute(
                          "SELECT id,pid,at,action,fields FROM events ORDER BY id")]
            return dict(mode=self.mode, version=self.version, release=RELEASE, provider=self.service,
                        at=at, people=people, events=events, deleted=_read(db, "deleted"))
