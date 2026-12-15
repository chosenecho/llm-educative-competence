"""Learning v1 counterbalancing and server-side fixed-advice delivery."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from typing import Any

from .protocol_v1 import ADVICE_VALIDITY_LABELS, PHASES


DISPLAY_LABELS = ("建议 A", "建议 B", "建议 C")
ROTATION_REVISION = "m1-r2"


def validate_rotation(bank: dict[str, Any]) -> list[str]:
    """Check a complete block, not just the marginal distribution of sets."""
    schedule = bank.get("rotation_schedule")
    if not isinstance(schedule, dict) or schedule.get("revision") != ROTATION_REVISION:
        return ["Unsupported rotation_schedule revision"]
    rows = schedule.get("cohorts")
    if not isinstance(rows, list) or len(rows) != 12:
        return ["rotation_schedule.cohorts must contain 12 assignments"]

    tasks = bank.get("tasks")
    if not isinstance(tasks, list) or len(tasks) != 12:
        return ["Rotation requires 12 tasks"]
    set_ids = {"Set_A", "Set_B", "Set_C", "Set_D"}
    task_sets = {}
    validity = {}
    positions = {p: Counter() for p in (*PHASES, "static")}
    for task in tasks:
        if not isinstance(task, dict) or not isinstance(task.get("task_id"), str):
            return ["Rotation requires a task_id per task"]
        tid = task["task_id"]
        task_sets[tid] = task.get("set_id")
        pool = task.get("fixed_ai_advice_pool")
        if not isinstance(pool, list) or len(pool) != 3:
            return [f"{tid}: expected three advice candidates"]
        validity[tid] = {}
        for label, candidate in zip(DISPLAY_LABELS, pool):
            if not isinstance(candidate, dict) or candidate.get("display_label") != label:
                return [f"{tid}: static labels must follow display order"]
            key = candidate.get("scoring_key")
            quality = key.get("validity_label") if isinstance(key, dict) else None
            aid = candidate.get("advice_id")
            if not isinstance(aid, str) or quality not in ADVICE_VALIDITY_LABELS:
                return [f"{tid}: missing advice ID or validity"]
            validity[tid][aid] = quality
            positions["static"][label, quality] += 1
        if set(validity[tid].values()) != set(ADVICE_VALIDITY_LABELS):
            return [f"{tid}: expected three distinct advice IDs and qualities"]

    errors = []
    seen_rows = set()
    coverage = {p: Counter() for p in PHASES}
    reserve = Counter()
    used_positions = Counter()
    for row in rows:
        if not isinstance(row, dict):
            return ["Invalid rotation row"]
        cid = row.get("cohort_id")
        if not isinstance(cid, str) or not cid or cid in seen_rows:
            return [f"Invalid or duplicate cohort_id: {cid!r}"]
        seen_rows.add(cid)
        spare = row.get("reserve_set_id")
        if not isinstance(spare, str) or spare not in set_ids:
            return [f"{cid}: invalid reserve_set_id"]
        reserve[spare] += 1
        used_sets = {spare}
        for phase in PHASES:
            slot = row.get(phase)
            if not isinstance(slot, dict):
                return [f"{cid}: missing {phase} slot"]
            tid, sid = slot.get("task_id"), slot.get("set_id")
            if (not isinstance(tid, str) or not isinstance(sid, str)
                    or sid not in set_ids or task_sets.get(tid) != sid):
                return [f"{cid}.{phase}: task {tid!r} does not belong to {sid!r}"]
            used_sets.add(sid)
            coverage[phase][tid] += 1
            order = slot.get("advice_order")
            if (not isinstance(order, list) or len(order) != 3
                    or not all(isinstance(aid, str) for aid in order)
                    or set(order) != validity[tid].keys()):
                return [f"{cid}.{phase}: advice_order must be a permutation of {tid}'s IDs"]
            for label, aid in zip(DISPLAY_LABELS, order):
                positions[phase][label, validity[tid][aid]] += 1
                used_positions[tid, aid, label] += 1
        if used_sets != set_ids:
            errors.append(f"{cid}: repeated set across phases or reserve")

    for phase, counts in coverage.items():
        if counts != dict.fromkeys(task_sets, 1):
            errors.append(f"{phase}: each individual task must appear exactly once")
    if reserve != dict.fromkeys(set_ids, 3):
        errors.append("Unbalanced reserve sets")
    for phase, counts in positions.items():
        if any(counts[label, quality] != 4
               for label in DISPLAY_LABELS for quality in ADVICE_VALIDITY_LABELS):
            errors.append(f"{phase}: unbalanced advice positions")
    if any(count != 1 for count in used_positions.values()):
        errors.append("Each task must display each advice ID once at every position")
    return errors


def _assignment(bank: dict, cohort_id: str, phase: str) -> tuple[dict, dict]:
    errors = validate_rotation(bank)
    if errors:
        raise ValueError("; ".join(errors))
    rows = bank["rotation_schedule"]["cohorts"]
    row = next((r for r in rows if r["cohort_id"] == cohort_id), None)
    if row is None or phase not in PHASES:
        raise ValueError("Unknown cohort or phase")
    slot = row[phase]
    task = next(t for t in bank["tasks"] if t["task_id"] == slot["task_id"])
    audit = {
        "task_bank_version": bank["task_bank_version"],
        "rotation_revision": bank["rotation_schedule"]["revision"],
        "cohort_id": cohort_id,
        "phase": phase,
        "task_id": task["task_id"],
        "display_to_advice_id": dict(zip(DISPLAY_LABELS, slot["advice_order"])),
    }
    return task, audit


def prepare_fixed_advice(bank: dict, cohort_id: str, phase: str) -> tuple[dict, dict]:
    """Return (learner view, private audit). Persist only the latter with the attempt.

    Never send the audit, original bank or internal IDs to a learner or tutor.
    """
    task, audit = _assignment(bank, cohort_id, phase)
    pool = {a["advice_id"]: a for a in task["fixed_ai_advice_pool"]}
    stimulus = task["stimulus"]
    view = {
        "stimulus": {
            "title": stimulus["title"],
            "claim": stimulus["claim"],
            "paragraphs": [{"id": p["id"], "text": p["text"]} for p in stimulus["paragraphs"]],
            "tables": [
                {
                    "id": table["id"],
                    "title": table["title"],
                    "columns": list(table["columns"]),
                    "rows": [
                        {"row_id": row["row_id"],
                         "cells": {col: row["cells"][col] for col in table["columns"]}}
                        for row in table["rows"]
                    ],
                }
                for table in stimulus["tables"]
            ],
        },
        "learner_prompt": task["learner_prompt"],
        "fixed_ai_advice_pool": [
            {"display_label": label, "text": pool[aid]["text"]}
            for label, aid in audit["display_to_advice_id"].items()
        ],
    }
    return view, audit


def resolve_advice(bank: dict, audit: dict, display_label: str) -> dict:
    """Resolve an observed display label against the saved assignment for internal grading."""
    task, expected = _assignment(bank, audit.get("cohort_id"), audit.get("phase"))
    if audit != expected or display_label not in DISPLAY_LABELS:
        raise ValueError("Invalid advice audit or display label")
    aid = audit["display_to_advice_id"][display_label]
    candidate = next(a for a in task["fixed_ai_advice_pool"] if a["advice_id"] == aid)
    return {**deepcopy(candidate), "display_label": display_label}
