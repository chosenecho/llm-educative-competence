"""Isolated, ungraded M2 transfer practice using M1 fixed-advice tasks.

Only public() produces a client view. A schedule slot determines the suggestion
order, never the learner's actual study interval or eligibility for a trial.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

from .protocol_v1 import PHASES, load_json, validate_task_bank
from .rotation import DISPLAY_LABELS, prepare_fixed_advice, resolve_advice


@lru_cache(maxsize=1)
def _bank() -> dict:
    bank = load_json(Path(__file__).resolve().parents[2] / "data/learning_v1/tasks_v1.json")
    errors = validate_task_bank(bank)
    if errors:
        raise ValueError("练习题库未通过校验。" + "; ".join(errors))
    return bank


def catalog() -> list[dict]:
    """Start with a new domain rather than repeating the default course material."""
    tasks = sorted(_bank()["tasks"], key=lambda t: t["task_id"] != "L1-C-PRE")
    return [
        {"id": t["task_id"], "title": t["stimulus"]["title"], "minutes": t["estimated_minutes"]}
        for t in tasks
    ]


def _utc(value: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError("缺少练习时间。")
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("练习时间格式无效。") from None
    if stamp.utcoffset() != timedelta(0):
        raise ValueError("练习时间需要使用 UTC。")
    return stamp


def _digest(data: dict) -> str:
    # Portable integrity check, not authentication or a certificate of skill.
    raw = json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("ascii")).hexdigest()


def _issue(task_id: str, attempt_id: str, now: str) -> tuple[dict, dict]:
    if not isinstance(attempt_id, str) or not attempt_id.strip() or len(attempt_id) > 128:
        raise ValueError("练习编号无效。")
    _utc(now)
    bank = _bank()
    slots = [
        (row["cohort_id"], phase)
        for row in bank["rotation_schedule"]["cohorts"]
        for phase in PHASES
        if row[phase]["task_id"] == task_id
    ]
    if not slots:
        raise ValueError("未找到该练习题。")
    # Deterministic for a delivery retry, varied across different practice IDs.
    slot = int(_digest({"task": task_id, "id": attempt_id}), 16) % len(slots)
    view, audit = prepare_fixed_advice(bank, *slots[slot])
    record = {
        "id": attempt_id, "task_id": task_id, "status": "open",
        "session_purpose": "assessment", "context_isolated": True,
        "phase": "practice", "tool_condition": "ai_fixed_advice",
        "task_version": bank["task_bank_version"],
        "protocol_version": bank["protocol_version"], "rubric_version": bank["rubric_version"],
        "schema_version": bank["schema_version"], "audit": audit,
        "started_at": now, "submitted_at": None, "elapsed_seconds": None,
        "choice": None, "answer": None, "fixed_advice_adopted_id": None,
        "refs": [], "observation_status": None, "total_score": None,
        "t_post_observed": None, "t_post_predicted": None, "contributor": "unknown",
    }
    return record, view


def start(task_id: str, attempt_id: str, now: str) -> dict:
    record, _ = _issue(task_id, attempt_id, now)
    return {**record, "checksum": _digest(record)}


def _citations(view: dict, task_id: str, text: str) -> list[str]:
    """Keep explicit references to this stimulus only, never infer user credit."""
    stimulus = view["stimulus"]
    valid = {p["id"] for p in stimulus["paragraphs"]}
    valid.update(
        f"{table['id']}.{row['row_id']}"
        for table in stimulus["tables"] for row in table["rows"]
    )
    refs = re.findall(r"(?<![\w.:-])(?:([A-Z0-9-]+):)?(P\d+|T\d+\.R\d+)(?!\w)", text.upper(), re.ASCII)
    return list(dict.fromkeys(
        f"{task_id}:{ref}" for prefix, ref in refs if ref in valid and prefix in ("", task_id)
    ))


def _complete(record: dict, view: dict, choice: str, answer: str, now: str, skip: bool) -> dict:
    seconds = (_utc(now) - _utc(record["started_at"])).total_seconds()
    if seconds < 0:
        raise ValueError("练习结束时间早于开始时间。")
    if not isinstance(skip, bool):
        raise ValueError("跳过标记无效。")
    result = {**record, "submitted_at": now, "elapsed_seconds": seconds}
    if skip:
        result.update(status="skipped", observation_status="SKIPPED_BY_LEARNER")
    else:
        if not isinstance(answer, str) or not answer.strip() or len(answer) > 8000:
            raise ValueError("请用 1 到 8000 字写下判断与依据，也可以跳过。")
        if choice not in ("", *DISPLAY_LABELS):
            raise ValueError("请选择本题展示的建议，或不采纳任何建议。")
        adopted = resolve_advice(_bank(), record["audit"], choice)["advice_id"] if choice else "none"
        result.update(
            status="submitted", choice=choice, answer=answer, fixed_advice_adopted_id=adopted,
            refs=_citations(view, record["task_id"], answer),
        )
    return {**result, "checksum": _digest(result)}


def _reconstruct(attempt: dict) -> tuple[dict, dict]:
    """Rebuild from the current bank rather than trusting stored mappings or grades."""
    if not isinstance(attempt, dict):
        raise ValueError("练习记录格式无效。")
    try:
        record, view = _issue(attempt["task_id"], attempt["id"], attempt["started_at"])
        if attempt["status"] == "open":
            expected = {**record, "checksum": _digest(record)}
        else:
            expected = _complete(
                record, view, attempt["choice"], attempt["answer"], attempt["submitted_at"],
                attempt["status"] == "skipped",
            )
    except (KeyError, TypeError, OverflowError) as exc:
        raise ValueError("练习记录缺少必要字段或字段格式无效。") from exc
    # Python treats True/1 and 0.0/False as equal. Verify the JSON types too.
    payload = {k: v for k, v in attempt.items() if k != "checksum"}
    if expected != attempt or _digest(payload) != expected["checksum"]:
        raise ValueError("练习内容、题库版本或建议映射已变化，无法恢复该记录。")
    return record, view


def validate(attempt: dict) -> None:
    _reconstruct(attempt)


def finish(attempt: dict, choice: str, answer: str, now: str, *, skip: bool = False) -> dict:
    """An exact retry keeps the first timestamp. Conflicting resubmission is rejected."""
    record, view = _reconstruct(attempt)
    if attempt["status"] != "open":
        duplicate = (
            (skip is True and attempt["status"] == "skipped")
            or (skip is False and attempt["status"] == "submitted"
                and (choice, answer) == (attempt["choice"], attempt["answer"]))
        )
        if not duplicate:
            raise ValueError("这次练习已经结束，请开始新的练习。")
        return attempt
    return _complete(record, view, choice, answer, now, skip)


def public(attempt: dict) -> dict:
    """Return an allowlisted client projection. Debrief only after end or skip."""
    _, view = _reconstruct(attempt)
    result = {k: attempt[k] for k in (
        "id", "task_id", "task_version", "status", "phase", "session_purpose", "tool_condition",
        "started_at", "submitted_at", "elapsed_seconds", "choice", "answer", "total_score",
    )}
    result.update(view=view, refs=list(attempt["refs"]))
    if attempt["status"] != "open":
        task = next(t for t in _bank()["tasks"] if t["task_id"] == attempt["task_id"])
        debrief = task["debrief_and_correction"]
        explanations = debrief["advice_corrections"]
        labels = attempt["audit"]["display_to_advice_id"]
        # Resolve in display order, never in the storage order of the answer key.
        lines = [debrief["truth_summary"]]
        lines.extend(f"{label} · {explanations[labels[label]]}" for label in DISPLAY_LABELS)
        result["feedback"] = "\n".join(lines)
    return result
