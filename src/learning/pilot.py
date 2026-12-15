"""Single-process M3 rehearsal. Accept fictitious data only, never call a provider."""

from __future__ import annotations

import hashlib
import json
import random
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path

from . import tutor
from .protocol_v1 import load_json, validate_task_bank
from .rotation import DISPLAY_LABELS, prepare_fixed_advice, resolve_advice

DAY = 86400
ARMS = ("on_request", "proactive")
DISCLOSURE = "本任务中 AI 给出的建议可能包含准确分析、统计/逻辑漏洞或证据不足的推断，请结合原始材料自行核验判断。"
NOTICE = ("仅用虚构记录演练建议对判断的影响。无外部服务或真实费用。"
          "仅在内存保留分组、操作、题目映射、模拟分数和费用，实例销毁时清除。"
          "withdraw 停止参与并保留已收记录，delete 删除个人记录。真人伦理审查与同意程序尚未完成。")
# The M2 default teaching example is itself a rotated test item.
LESSON = tutor.parse_material("虚构的图书馆活动简报", """读书会自由报名。能否说活动提高了借阅量？
组别|本月人均借阅|上月人均借阅
参加|6|5
未参加|3|2""")


@dataclass
class _Person:
    cohort: str
    stage: str = "pre"
    opened: dict | None = None
    arm: str | None = None
    pending: bool = False
    anchor: int = 0
    last: int = 0
    spent: int = 0
    turns: list = field(default_factory=list)
    retries: dict = field(default_factory=dict)


def _key(op):
    if type(op) is not str or not op.strip():
        raise ValueError("需要非空操作编号")
    return hashlib.sha256(op.encode()).digest()


def _integer(n):
    return type(n) is int and n >= 0


class Pilot:
    """Serial, in-memory driver. Events and schedule are researcher-only."""

    def __init__(self, seed=42, per_person_cents=100, total_cents=2400):
        if not all(map(_integer, (seed, per_person_cents, total_cents))):
            raise ValueError("种子及预算必须为非负整数")
        self._bank = load_json(Path(__file__).resolve().parents[2] / "data/learning_v1/tasks_v1.json")
        if validate_task_bank(self._bank):
            raise ValueError("题库未通过校验")
        rows = [r["cohort_id"] for r in self._bank["rotation_schedule"]["cohorts"]]
        rng = random.Random(f"rotation-{seed}")
        self.schedule = tuple(r for _ in range(2) for r in rng.sample(rows, len(rows)))
        self._arms = {}
        for level in ("low", "high"):
            rng = random.Random(f"{level}-{seed}")
            self._arms[level] = [arm for _ in rows for arm in rng.sample(ARMS, 2)]
        self._limits = per_person_cents, total_cents
        self._spent = self._serial = 0
        self._people = {}
        self._enrolled = {}
        self._events = []

    @property
    def events(self):
        return deepcopy(self._events)

    def _record(self, pid, action, at, **fields):
        self._serial += 1
        self._events.append(dict(event_id=f"evt_{self._serial:05}", pid=pid,
                                 action=action, at=at, **fields))

    def enroll(self, op, *, consent):
        key = _key(op)
        if consent is not True:
            raise ValueError("尚未同意")
        if key in self._enrolled:
            if self._enrolled[key] is None:
                raise ValueError("已删除，不能重放入组")
            return self._enrolled[key]
        index = len(self._enrolled)
        if index >= len(self.schedule):
            raise ValueError("演练名额已满")
        pid = f"P{index + 1:03}"
        cohort = self.schedule[index]
        self._people[pid] = _Person(cohort)
        self._enrolled[key] = pid
        self._record(pid, "enroll", 0, cohort_id=cohort, consent=True)
        return pid

    def act(self, pid, op, action, at, **data):
        """Use one operation key per intent. A retry ignores its transport time."""
        key = _key(op)
        if type(pid) is not str or type(action) is not str or not _integer(at):
            raise ValueError("操作参数无效")
        if pid not in self._people:
            if action == "delete" and not data:
                return {"deleted": True}
            raise ValueError("参与编号无效")
        person = self._people[pid]
        digest = hashlib.sha256(json.dumps([action, data], sort_keys=True).encode()).digest()
        if key in person.retries:
            previous, result = person.retries[key]
            if previous != digest:
                raise ValueError("操作编号冲突")
            if person.stage == "withdrawn" and action != "withdraw":
                raise ValueError("已经退出")
            # A delayed retry must not re-display a dismissed prompt or stale answer.
            if key != next(reversed(person.retries)):
                return {"replayed": True}
            return deepcopy(result)
        if action == "delete" and not data:
            result = self._feedback(person) if person.opened else {}
            self._events = [e for e in self._events if e["pid"] != pid]
            del self._people[pid]
            self._enrolled[next(k for k, v in self._enrolled.items() if v == pid)] = None
            return {"deleted": True, **result}
        if at < person.last or person.stage == "withdrawn":
            raise ValueError("时间倒退或已经退出")
        result, fields = self._step(person, action, at, data)
        person.last = at
        person.retries[key] = digest, deepcopy(result)
        self._record(pid, action, at, **fields)
        return result

    def _step(self, p, action, at, data):
        if action == "withdraw" and not data:
            result = self._feedback(p) if p.opened else {}
            fields = self._attempt_fields(p, at) if p.opened else {}
            p.stage, p.opened = "withdrawn", None
            return result, fields
        if p.stage == "done":
            raise ValueError("流程已结束")
        if action == "charge" and data.keys() == {"cents"}:
            n = data["cents"]
            if not _integer(n) or p.spent + n > self._limits[0] or self._spent + n > self._limits[1]:
                raise ValueError("金额无效或超过预算")
            p.spent += n
            self._spent += n
            return {"spent": p.spent}, {"cents": n}
        if action == "switch" and data.keys() == {"arm"} and p.arm:
            arm = data["arm"]
            if arm not in ARMS or arm == p.arm:
                raise ValueError("切换目标无效")
            old, p.arm, p.pending = p.arm, arm, False
            return {"arm": arm}, {"from_arm": old, "arm": arm}
        if action == "open" and not p.opened and data.keys() == {"phase", "ack"}:
            if data["ack"] is not True or data["phase"] != p.stage or p.stage not in (
                    "pre", "immediate", "delayed_7d"):
                raise ValueError("阶段错误或未确认风险")
            if p.stage == "delayed_7d" and not 6 * DAY <= at - p.anchor <= 8 * DAY:
                raise ValueError("不在随访窗口")
            view, audit = prepare_fixed_advice(self._bank, p.cohort, p.stage)
            sid = f"ses_{self._serial + 1:05}"
            p.opened = dict(session_id=sid, audit=audit, started=at)
            p.pending = False
            return {"view": view, "session_id": sid}, dict(
                session_id=sid, phase=p.stage, task_id=audit["task_id"], audit=audit,
                session_purpose="assessment", context_isolated=True, tool_condition="ai_fixed_advice",
                ai_error_disclosure_acknowledged=True)
        if p.opened and action in ("submit", "skip", "lost"):
            return self._finish(p, action, at, data)
        if p.stage == "learning" and action == "initial" and not data:
            p.stage, p.pending = "immediate", p.arm == "proactive"
            result = {"offered": p.pending}
            if p.pending:
                result["prompt"] = "要检查一下两组人原本是否相似吗？"
            return result, {"offered": p.pending}
        if p.stage == "immediate" and not p.opened:
            if action == "decide" and p.pending and data.keys() == {"accept"} and type(data["accept"]) is bool:
                p.pending = False
                return {}, {"accept": data["accept"]}
            if action == "help" and data.keys() == {"mode", "message"}:
                mode = data["mode"]
                response = tutor.reply(dict(material=LESSON, events=p.turns, mode=mode), data["message"])
                p.turns.append(dict(mode=mode, kind="message", contributor="ai"))
                return response, {"mode": mode}
        raise ValueError("当前阶段不允许该操作或参数无效")

    def _feedback(self, p):
        audit = p.opened["audit"]
        task = next(t for t in self._bank["tasks"] if t["task_id"] == audit["task_id"])
        guide = task["debrief_and_correction"]
        lines = [guide["truth_summary"]]
        for label, aid in audit["display_to_advice_id"].items():
            lines.append(f"{label} · {guide['advice_corrections'][aid]}")
        return {"feedback": "\n".join(lines)}

    def _attempt_fields(self, p, at):
        return dict(session_id=p.opened["session_id"], phase=p.stage,
                    task_id=p.opened["audit"]["task_id"], elapsed_seconds=at - p.opened["started"],
                    debrief_delivered=True, score=None, choice=None, validity=None)

    def _finish(self, p, action, at, data):
        fields = self._attempt_fields(p, at)
        if action == "submit":
            if data.keys() != {"answer", "choice", "score"}:
                raise ValueError("作答字段不完整")
            answer, choice, score = data["answer"], data["choice"], data["score"]
            if (type(answer) is not str or not answer.strip() or len(answer) > 8000
                    or choice not in ("", *DISPLAY_LABELS) or not _integer(score) or score > 8):
                raise ValueError("作答无效")
            if p.stage == "delayed_7d" and at > p.anchor + 8 * DAY:
                raise ValueError("提交超出随访窗口")
            fields.update(choice=choice, score=score)
            if choice:
                suggestion = resolve_advice(self._bank, p.opened["audit"], choice)
                fields["validity"] = suggestion["scoring_key"]["validity_label"]
        elif data:
            raise ValueError("缺测不应附带作答")
        result = self._feedback(p)
        p.opened = None
        if p.stage == "pre" and action == "submit":
            level = "low" if score <= 4 else "high"
            p.arm = self._arms[level].pop()
            fields.update(arm=p.arm, stratum=level)
            p.stage = "learning"
        elif p.stage == "immediate":
            p.stage, p.anchor = "delayed_7d", at
        else:
            p.stage = "done"
        return result, fields
