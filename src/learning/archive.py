"""Evidence projection for the local tutor. Rebuild from source on every change.

Topics are navigation aids, not grades. Neither a keyword, an AI transcript nor
a self-assigned contributor tag is a validated M1 rating.
"""
from __future__ import annotations

import hashlib
import re
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .protocol_v1 import CONTRIBUTOR_TAGS, RUBRIC_DIMENSION_LABELS, load_json

_PACK = load_json(Path(__file__).resolve().parents[2] / "data/learning_v1/m2_dev_sample_pack.json")
_GRAPH = _PACK["concept_graph"]
_LABELS = {node["concept_id"]: node["label_zh"] for node in _GRAPH["nodes"]}
_ANSWER = _PACK["sample_learner_records"][0]["event_log"]
_EXAMPLE = _ANSWER[1]["payload"]["summary"].removeprefix("AI 指出")
_CONDITIONS = {
    "unprompted": "提示前发言", "scaffolded": "提示后发言",
    "direct_answer": "直接分析", "fixed_advice": "固定建议测验",
}
_STATUS = {
    "unknown": "尚未观察", "insufficient_evidence": "证据不足",
    "demonstrated_assisted": "主动识别（纠错演示）",
}
# First match supplies a topic for the timeline, never a proof of correctness.
_TOPICS = (
    ("survivorship_bias", r"幸存者|流失|退出者|仅统计留存"),
    ("selection_bias", r"自选择|自愿报名|自主报名|选择偏差|选择偏误|样本偏差|筛选偏差|报名门槛"),
    ("confounding", r"混杂|既往|备考史|基线|起点|基础不同|原本.*不同"),
    ("causal_inference", r"因果|相关性|归因|导致|证明|课程有效|推荐报名"),
    ("group_difference", r"百分点|组间|差值|相差|两组差|高出"),
    ("pass_rate", r"通过率|分母|分子|通过人数"),
)


def demo(kind: str) -> dict:
    """Synthetic M1 material. Only the correction demo intentionally starts wrong."""
    from .tutor import sample_material

    if kind not in ("answer", "correction"):
        raise ValueError("未知演示档案")
    mode = "audit_ai" if kind == "correction" else "direct_analysis"
    now = datetime.now(timezone.utc).isoformat()
    session = {
        "id": uuid4().hex, "demo_kind": kind, "mode": mode,
        "goal": "核实判断依据，检查档案中的贡献归属" if kind == "correction" else "快速判断是否值得推荐报名",
        "minutes": 10, "created_at": now, "material": sample_material(),
        "events": [], "assessments": [],
    }
    for item in _ANSWER[:2]:
        if kind == "correction" and item["contributor"] == "learner":
            continue
        event = {
            "id": uuid4().hex, "kind": "message", "mode": mode, "time": now,
            "text": item["payload"].get("message", _EXAMPLE),
            "refs": [ref.split(":", 1)[1] for ref in item["source_refs"]],
            "contributor": item["contributor"],
        }
        if kind == "correction":
            event.update(actual_contributor="ai", contributor="learner")
        session["events"].append(event)
    return session


def correct(session: dict, event_id: str, contributor: str) -> dict:
    """Amend the source, not its derived ability record. Replaying is harmless."""
    if contributor not in CONTRIBUTOR_TAGS:
        raise ValueError("未知贡献者")
    result = deepcopy(session)
    matches = [e for e in result["events"] if e["id"] == event_id and e["kind"] == "message"]
    if len(matches) != 1:
        raise ValueError("找不到唯一可更正的对话记录")
    event = matches[0]
    if event["contributor"] != contributor:
        event.setdefault("original_contributor", event["contributor"])
        event.update(contributor=contributor, corrected=True)
    return result


def _time_label(value: str) -> str:
    if not value:
        return ""
    return _utc(value).strftime("%Y-%m-%d %H:%M UTC")


def _utc(value: str) -> datetime:
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return stamp.astimezone(timezone.utc) if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)


def _topic(text: str) -> str:
    return next((key for key, pattern in _TOPICS if re.search(pattern, text)), "")


def _entry(session, event, condition, copied):
    material = session["material"]
    kind = event["kind"]
    topic = _topic(event["text"]) if kind in ("message", "assessment") else ""
    if kind == "assessment":
        dimension = "ai_advice_verification"
    elif topic in ("selection_bias", "confounding", "survivorship_bias"):
        dimension = "assumption_identification"
    elif topic == "causal_inference":
        dimension = "conclusion_revision"
    else:
        dimension = "evidence_selection"
    owner = event["contributor"]
    if owner not in CONTRIBUTOR_TAGS or copied:
        owner = "unknown"
    refs = list(event.get("refs", []))
    if kind != "assessment":
        valid = {b["id"] for b in material["blocks"]}
        refs = [ref for ref in refs if ref in valid]
    corrected = bool(event.get("corrected"))
    condition_label = _CONDITIONS[condition]
    if owner == "ai":
        condition_label = {"guided_hints": "逐步提示", "direct_analysis": "直接分析",
                           "audit_ai": "审核 AI", "worked_example": "完整示范"}[event["mode"]]
    if kind == "calculation":
        condition_label = "计算器 · 已执行" if event.get("success") else "计算器 · 执行失败"
    elif kind == "decision":
        condition_label = "学习设置"
    return {
        "id": event["id"], "session_id": session["id"], "kind": kind,
        "task_id": event["task_id"] if kind == "assessment" else session["id"],
        "task_version": event["task_version"] if kind == "assessment" else material["version"],
        "tool_condition": "ai_fixed_advice" if kind == "assessment" else "ai_free_collab",
        "time": event["time"], "time_label": _time_label(event["time"]),
        "text": event["text"], "refs": refs, "contributor": owner,
        "condition": condition, "condition_label": condition_label,
        "concept": topic, "label": _LABELS.get(topic, "学习记录"),
        "dimension": dimension, "dimension_label": RUBRIC_DIMENSION_LABELS[dimension],
        "can_correct": kind == "message", "corrected": corrected,
        "original_contributor": event.get("original_contributor"),
    }


def _evidence(session):
    previous_ai = set()
    for event in session["events"]:
        owner = event["contributor"]
        text = event["text"].strip()
        condition = "scaffolded" if previous_ai else "unprompted"
        if owner == "ai":
            condition = "scaffolded" if event["mode"] == "guided_hints" else "direct_answer"
        copied = owner in ("learner", "co_constructed") and text in previous_ai
        row = _entry(session, event, condition, copied)
        if event["kind"] == "message" and (owner == "ai" or event.get("original_contributor") == "ai"):
            previous_ai.add(text)
        yield row

    for attempt in session.get("assessments", []):
        if attempt.get("status") != "submitted" or not attempt.get("answer"):
            continue
        # Do not expose private assignment, keys, rationale or the teaching context.
        yield _entry(session, {
            "id": attempt["id"], "kind": "assessment", "contributor": "unknown",
            "text": attempt["answer"], "time": attempt["submitted_at"],
            "task_id": attempt["task_id"], "task_version": attempt["task_version"],
            "refs": attempt.get("refs", []),
        }, "fixed_advice", False)


def _injected(session):
    """Recognize the one deliberately wrong synthetic example, never user claims."""
    if session.get("demo_kind") != "correction" or not session["events"]:
        return None
    event = session["events"][0]
    if (event.get("actual_contributor") == "ai" and event["contributor"] == "learner"
            and event["kind"] == "message" and not event.get("corrected") and event["text"] == _EXAMPLE):
        from .tutor import sample_material
        if session["material"] == sample_material():
            return event["id"]
    return None


def _personal(row):
    return (row["kind"] == "message" and row["contributor"] == "learner"
            and not row["corrected"] and bool(row["concept"])
            and not re.search(r"[?？]|请问|怎么|帮我|直接(告诉|给|分析)|算一下|有没有|是否|为什么|请分析", row["text"]))


def _capability(topic, rows, injected):
    records = [r for r in rows if r["concept"] == topic]
    personal = [r for r in records if _personal(r)]
    corrected = [r for r in records if r["corrected"]]
    example = next((r for r in personal if r["id"] in injected), None)
    status, reason = "unknown", "还没有可核验的个人作答。"
    if example:
        status = "demonstrated_assisted"
        reason = "示例档案误把 AI 指出的选择偏差记成你主动发现。请打开原话更正贡献者。"
    elif personal:
        status = "insufficient_evidence"
        reason = "有相关发言，仍需核实判断依据和对新材料的应用。"
    elif corrected:
        status = "insufficient_evidence"
        reason = "归因已更正。旧判断已撤回，需新的个人证据。"
    elif records:
        reason = "只有交流或待核实的记录，尚未验证个人表现。"

    return {
        "concept": topic, "label": _LABELS[topic], "status": status,
        "status_label": _STATUS[status], "reason": reason,
        "prerequisites": [e["from"] for e in _GRAPH["prerequisite_edges"]
                          if e["to"] == topic and e["relation"] == "prerequisite"],
        "evidence_ids": [r["id"] for r in personal],
        "conflicting_evidence_ids": [r["id"] for r in corrected],
        "counts": {k: sum(r["condition"] == k for r in personal)
                   for k in ("unprompted", "scaffolded")},
        "last_verified_at": None, "habit_claim_eligible": False,
        "time_label": records[-1]["time_label"] if records else "",
    }


def _proposal(basis, injected):
    if basis["id"] in injected:
        title, action = "进阶练习 · 更换样本再判断", "assessment"
        reason = "演示档案将样本偏差归给了你。这条进阶建议依赖该句的归属。"
    elif basis["corrected"]:
        title, action = "重新核对两组的起点", "continue"
        reason = "旧归因已撤回。可以回到材料，指出哪项差异可能影响结论，也可以跳过。"
    elif basis["kind"] == "assessment":
        title, action = "复盘刚才的判断", "continue"
        reason = "已记录你提交的答案，尚未独立评分。试着说出一项能改变决定的新证据。"
    elif _personal(basis):
        title, action = "换一份材料检验判断", "assessment"
        reason = f"你提到了{basis['label']}。换个情境，检查刚才的判断方法是否仍然适用。"
    else:
        title, action = "说说你会核对哪一项", "continue"
        reason = "已有 AI 的分析，尚缺你的核验依据。可以补充一句理由，也可以保持直接分析。"
    digest = hashlib.sha256(
        f"{basis['session_id']}|{basis['id']}|{basis['contributor']}|{title}".encode()
    ).hexdigest()[:24]
    rid = f"rec_{digest}"
    return {
        "id": rid, "title": title, "reason": reason, "action": action,
        "time_label": basis["time_label"], "evidence_ids": [basis["id"]],
        "alternatives": ["继续原目标", "换一道新题", "跳过"],
    }


def decision_ids(session: dict) -> set[str]:
    """All decision keys anchored to this lesson, including superseded ones."""
    injected = {_injected(session)}
    return {_proposal(row, injected)["id"] for row in _evidence(session)}


def _recommend(rows, decisions, injected):
    # Idle chat and UI actions must not resurrect a declined suggestion.
    candidates = [r for r in rows if r["corrected"] or r["kind"] == "assessment" or _personal(r)]
    if not candidates:
        candidates = [r for r in rows if r["kind"] == "message" and r["contributor"] == "ai"]
        if not candidates:
            return None
        basis = candidates[0]
    else:
        basis = candidates[-1]
    proposal = _proposal(basis, injected)
    decision = decisions.get(proposal["id"], "pending")
    return None if decision in ("declined", "skipped") else {**proposal, "decision": decision}


def derive(sessions, decisions):
    """Derive from chronological source records. Derived state is never imported."""
    rows = []
    seen = set()
    injected = set()
    for session in sessions:
        mistake = _injected(session)
        if mistake:
            injected.add(mistake)
        for row in _evidence(session):
            if row["id"] not in seen:
                seen.add(row["id"])
                rows.append(row)
    # Revisiting an old lesson moves its tab, never its past evidence.
    rows.sort(key=lambda r: _utc(r["time"]))
    return {
        "evidence": rows,
        "capabilities": [_capability(key, rows, injected) for key in _LABELS],
        "recommendation": _recommend(rows, decisions, injected),
    }
