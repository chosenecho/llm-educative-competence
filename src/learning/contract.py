"""Structural checks shared by the public task bank and M2 example records."""

from __future__ import annotations

from typing import Any


# Keep names identical to the storage table in data-dictionary-v1.md §3.1.
TASK_FIELDS = {
    "task_id", "set_id", "default_phase", "task_version", "domain", "pitfall_type",
    "concepts", "estimated_minutes", "stimulus", "learner_prompt",
    "tool_conditions_supported", "fixed_ai_advice_pool", "free_collab_observation_hooks",
    "optional_no_ai_diagnostic", "debrief_and_correction", "observation_opportunities",
    "rubric_anchors",
}
_PHASE_SUFFIX = {"pre": "PRE", "immediate": "IMM", "delayed_7d": "DEL"}


def validate_task_contract(bank: dict[str, Any]) -> list[str]:
    """Enforce storage keys and cross-field invariants beyond the rubric checks."""
    errors = []
    tasks = bank.get("tasks")
    if not isinstance(tasks, list):
        return ["tasks must be an array"]
    for i, task in enumerate(tasks):
        if not isinstance(task, dict):
            errors.append(f"tasks[{i}] must be an object")
            continue
        tid = task.get("task_id")
        missing = TASK_FIELDS - task.keys()
        extra = task.keys() - TASK_FIELDS
        if missing or extra:
            errors.append(f"tasks[{i}] field mismatch: missing={sorted(missing)}, extra={sorted(extra)}")
        group = task.get("set_id")
        suffix = _PHASE_SUFFIX.get(str(task.get("default_phase")))
        if group not in ("Set_A", "Set_B", "Set_C", "Set_D") or not suffix or tid != f"L1-{group[-1]}-{suffix}":
            errors.append(f"tasks[{i}] task_id {tid!r} inconsistent with set_id and default_phase")
        stimulus = task.get("stimulus")
        if not isinstance(stimulus, dict):
            continue
        for table in stimulus.get("tables") or []:
            if not isinstance(table, dict):
                continue
            columns = table.get("columns")
            if not isinstance(columns, list) or not all(isinstance(c, str) and c.strip() for c in columns):
                errors.append(f"{tid}: invalid table columns")
                continue
            if len(set(columns)) != len(columns):
                errors.append(f"{tid}: duplicate table columns")
            for row in table.get("rows") or []:
                cells = row.get("cells") if isinstance(row, dict) else None
                if isinstance(cells, dict) and set(columns) - cells.keys():
                    errors.append(f"{tid}: row {row.get('row_id')} missing declared columns")
    return errors


def validate_pack_links(pack: dict[str, Any], bank: dict[str, Any]) -> list[str]:
    """A sample is a projection, never a second editable definition of the task."""
    errors = []
    tasks = {t["task_id"]: t for t in bank.get("tasks", []) if isinstance(t, dict) and "task_id" in t}
    samples = {}
    for sample in pack.get("sample_tasks") or []:
        tid = sample.get("task_id")
        if tid in samples:
            errors.append(f"duplicate M2 sample {tid}")
        task = tasks.get(tid)
        if not task:
            errors.append(f"unknown M2 task {tid}")
            continue
        samples[tid] = sample
        for key in ("set_id", "default_phase", "task_version", "domain", "pitfall_type", "concepts"):
            if sample.get(key) != task.get(key):
                errors.append(f"M2 {tid}: {key} differs from bank")
        for key in ("title", "claim"):
            if sample.get("stimulus_summary", {}).get(key) != task.get("stimulus", {}).get(key):
                errors.append(f"M2 {tid}: stimulus_summary.{key} differs from bank")
        ids = [a.get("advice_id") for a in task.get("fixed_ai_advice_pool", [])]
        refs = sample.get("fixed_ai_advice_ids", [])
        if len(refs) != len(ids) or set(refs) != set(ids):
            errors.append(f"M2 {tid}: fixed_ai_advice_ids differ from bank")

    event_ids = set()
    for record in pack.get("sample_learner_records") or []:
        rid = record.get("record_id")
        summary = record.get("attempt_summary", {})
        sample = samples.get(summary.get("task_id"))
        if not sample or sample.get("task_version") != summary.get("task_version"):
            errors.append(f"{rid}: attempt_summary has no matching sample version")
            continue
        if record.get("learner_id") != record.get("goal_and_consent", {}).get("learner_id"):
            errors.append(f"{rid}: learner_id differs from consent")
        local_ids = set()
        for evt in record.get("event_log", []):
            eid = evt.get("event_id")
            if not eid or eid in event_ids:
                errors.append(f"{rid}: missing or duplicate event_id {eid}")
            event_ids.add(eid)
            local_ids.add(eid)
            for key in ("attempt_id", "task_id", "task_version", "tool_condition"):
                if not evt.get(key) or evt[key] != summary.get(key):
                    errors.append(f"{rid}: event {eid} has inconsistent {key}")
            if set(evt.get("source_refs", [])) - set(sample.get("provenance_refs", [])):
                errors.append(f"{rid}: event {eid} has unlisted source_refs")
        refs = record.get("next_step_recommendation", {}).get("evidence_basis_refs", [])
        if not refs or set(refs) - local_ids:
            errors.append(f"{rid}: recommendation requires evidence from its own event_log")
    return errors
