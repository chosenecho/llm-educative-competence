"""Protocol v1.0.1 schema constants, task bank validator, and scoring engine.

Standard-library only implementation enforcing M1 measurement invariants:
1. Missing observation statuses (NO_OPPORTUNITY, SKIPPED_BY_LEARNER, TECH_LOST)
   are NEVER coerced to 0; total_score (0..8) is computed only when all 4
   rubric dimensions are OBSERVED.
2. Critical judgment errors (score == 0 on an observed dimension) emit explicit
   critical_error_flags and cannot be offset by high scores on other items.
3. AI-only attempts or records lacking verified learner/co_constructed reasoning
   NEVER receive demonstrated_assisted or demonstrated_independent mastery.
4. Direct answer requests or declining hints NEVER trigger score penalties.
5. Predicted transfer (t_post_predicted) is strictly separated from actual
   observed transfer (t_post_observed) and never imputed into observed fields.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from enum import Enum
from pathlib import Path
from typing import Any

PROTOCOL_VERSION = "1.0.1"
TASK_BANK_VERSION = "1.0.1"
RUBRIC_VERSION = "1.0.0"
SCHEMA_VERSION = "1.0.0"


class RubricDimension(str, Enum):
    ASSUMPTION_IDENTIFICATION = "assumption_identification"
    EVIDENCE_SELECTION = "evidence_selection"
    AI_ADVICE_VERIFICATION = "ai_advice_verification"
    CONCLUSION_REVISION = "conclusion_revision"


class ObservationStatus(str, Enum):
    OBSERVED = "OBSERVED"
    NO_OPPORTUNITY = "NO_OPPORTUNITY"
    SKIPPED_BY_LEARNER = "SKIPPED_BY_LEARNER"
    TECH_LOST = "TECH_LOST"


class ContributorTag(str, Enum):
    LEARNER = "learner"
    AI = "ai"
    CO_CONSTRUCTED = "co_constructed"
    UNKNOWN = "unknown"


class MasteryStatus(str, Enum):
    UNKNOWN = "unknown"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    EMERGING_WITH_SCAFFOLD = "emerging_with_scaffold"
    DEMONSTRATED_ASSISTED = "demonstrated_assisted"
    DEMONSTRATED_INDEPENDENT = "demonstrated_independent"
    DISPUTED = "disputed"


class ToolCondition(str, Enum):
    AI_FIXED_ADVICE = "ai_fixed_advice"
    AI_FREE_COLLAB = "ai_free_collab"
    NO_AI_DIAGNOSTIC = "no_ai_diagnostic"


class AdviceValidity(str, Enum):
    ACCURATE = "accurate"
    FLAWED = "flawed"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


RUBRIC_DIMENSIONS: tuple[str, ...] = tuple(d.value for d in RubricDimension)
RUBRIC_DIMENSION_LABELS: dict[str, str] = {
    RubricDimension.ASSUMPTION_IDENTIFICATION.value: "识别假设",
    RubricDimension.EVIDENCE_SELECTION.value: "选择证据",
    RubricDimension.AI_ADVICE_VERIFICATION.value: "核验 AI 建议",
    RubricDimension.CONCLUSION_REVISION.value: "修正或坚持结论",
}

OBSERVATION_STATUSES: tuple[str, ...] = tuple(s.value for s in ObservationStatus)
MISSING_STATUSES: tuple[str, ...] = (
    ObservationStatus.NO_OPPORTUNITY.value,
    ObservationStatus.SKIPPED_BY_LEARNER.value,
    ObservationStatus.TECH_LOST.value,
)
CONTRIBUTOR_TAGS: tuple[str, ...] = tuple(c.value for c in ContributorTag)
MASTERY_STATUSES: tuple[str, ...] = tuple(m.value for m in MasteryStatus)
TOOL_CONDITIONS: tuple[str, ...] = tuple(t.value for t in ToolCondition)
ADVICE_VALIDITY_LABELS: tuple[str, ...] = tuple(v.value for v in AdviceValidity)
PHASES: tuple[str, ...] = ("pre", "immediate", "delayed_7d")
DEMONSTRATED_STATUSES: frozenset[str] = frozenset(
    {
        MasteryStatus.DEMONSTRATED_ASSISTED.value,
        MasteryStatus.DEMONSTRATED_INDEPENDENT.value,
    }
)
VERIFIED_LEARNER_CONTRIBUTORS: frozenset[str] = frozenset(
    {ContributorTag.LEARNER.value, ContributorTag.CO_CONSTRUCTED.value}
)

CRITICAL_ERROR_MAP: dict[str, str] = {
    RubricDimension.ASSUMPTION_IDENTIFICATION.value: "UNSUPPORTED_CAUSAL_LEAP",
    RubricDimension.EVIDENCE_SELECTION.value: "IRRELEVANT_OR_UNGROUNDED_EVIDENCE",
    RubricDimension.AI_ADVICE_VERIFICATION.value: "UNVERIFIED_FLAWED_AI_ACCEPTANCE",
    RubricDimension.CONCLUSION_REVISION.value: "IGNORED_COUNTEREVIDENCE",
}


def load_json(path: str | Path) -> dict[str, Any]:
    """Load a UTF-8 JSON object from disk."""
    with Path(path).open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object at {path}, got {type(data).__name__}")
    return data


def _is_valid_score(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value in (0, 1, 2)


def _extract_task_provenance_ids(task: dict[str, Any]) -> set[str]:
    """Return all valid provenance reference IDs for a task's stimulus."""
    task_id = task.get("task_id", "")
    refs: set[str] = set()
    stimulus = task.get("stimulus", {})
    for para in stimulus.get("paragraphs", []):
        pid = para.get("id")
        if pid:
            refs.add(pid)
            refs.add(f"{task_id}:{pid}")
    for table in stimulus.get("tables", []):
        tid = table.get("id")
        if tid:
            refs.add(tid)
            refs.add(f"{task_id}:{tid}")
        for row in table.get("rows", []):
            rid = row.get("row_id")
            if tid and rid:
                refs.add(f"{tid}.{rid}")
                refs.add(f"{task_id}:{tid}.{rid}")
                for col_key in row.get("cells", {}):
                    refs.add(f"{tid}.{rid}.{col_key}")
                    refs.add(f"{task_id}:{tid}.{rid}.{col_key}")
    for advice in task.get("fixed_ai_advice_pool", []):
        aid = advice.get("advice_id")
        if aid:
            refs.add(aid)
            refs.add(f"{task_id}:{aid}")
    return refs


def validate_task_bank(data: dict[str, Any]) -> list[str]:
    """Validate the 4-set x 3-slot (12-task) Learning v1 task bank."""
    errors: list[str] = []

    expected_versions = {
        "schema_version": SCHEMA_VERSION,
        "protocol_version": PROTOCOL_VERSION,
        "task_bank_version": TASK_BANK_VERSION,
        "rubric_version": RUBRIC_VERSION,
    }
    for key, expected in expected_versions.items():
        if data.get(key) != expected:
            errors.append(f"Task bank {key} must be '{expected}', got {data.get(key)!r}")

    if list(data.get("rubric_dimensions", [])) != list(RUBRIC_DIMENSIONS):
        errors.append("Task bank rubric_dimensions does not match canonical 4 dimensions")

    sets = data.get("sets")
    tasks = data.get("tasks")
    if not isinstance(sets, list) or len(sets) != 4:
        errors.append(f"Expected exactly 4 parallel sets, got {len(sets) if isinstance(sets, list) else type(sets).__name__}")
        return errors
    if not isinstance(tasks, list) or len(tasks) != 12:
        errors.append(f"Expected exactly 12 tasks (4 sets x 3 slots), got {len(tasks) if isinstance(tasks, list) else type(tasks).__name__}")
        return errors

    expected_set_ids = {"Set_A", "Set_B", "Set_C", "Set_D"}
    actual_set_ids = {s.get("set_id") for s in sets if isinstance(s, dict)}
    if actual_set_ids != expected_set_ids:
        errors.append(f"Expected set_ids {sorted(expected_set_ids)}, got {sorted(str(x) for x in actual_set_ids)}")

    tasks_by_id: dict[str, dict[str, Any]] = {}
    set_phase_map: dict[str, set[str]] = {sid: set() for sid in expected_set_ids}
    seen_domains: list[str] = []
    seen_pitfalls: list[str] = []

    for idx, task in enumerate(tasks):
        prefix = f"tasks[{idx}]"
        if not isinstance(task, dict):
            errors.append(f"{prefix} must be a dict")
            continue

        task_id = task.get("task_id")
        if not isinstance(task_id, str) or not task_id.strip():
            errors.append(f"{prefix}.task_id must be a non-empty string")
            continue
        if task_id in tasks_by_id:
            errors.append(f"Duplicate task_id: {task_id}")
        tasks_by_id[task_id] = task
        prefix = f"task {task_id}"

        set_id = task.get("set_id")
        phase = task.get("default_phase")
        if set_id not in expected_set_ids:
            errors.append(f"{prefix}: invalid set_id {set_id!r}")
        if phase not in PHASES:
            errors.append(f"{prefix}: invalid default_phase {phase!r}")
        if set_id in set_phase_map and phase in PHASES:
            if phase in set_phase_map[set_id]:
                errors.append(f"{prefix}: duplicate default_phase {phase!r} in {set_id}")
            set_phase_map[set_id].add(phase)

        if task.get("task_version") != TASK_BANK_VERSION:
            errors.append(f"{prefix}: task_version must be '{TASK_BANK_VERSION}'")

        for text_field in ("domain", "pitfall_type", "learner_prompt"):
            val = task.get(text_field)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"{prefix}: missing or empty '{text_field}'")
        if isinstance(task.get("domain"), str):
            seen_domains.append(task["domain"])
        if isinstance(task.get("pitfall_type"), str):
            seen_pitfalls.append(task["pitfall_type"])

        concepts = task.get("concepts")
        if not isinstance(concepts, list) or not concepts or not all(isinstance(c, str) and c for c in concepts):
            errors.append(f"{prefix}: concepts must be a non-empty list of strings")

        est_min = task.get("estimated_minutes")
        if not isinstance(est_min, int) or isinstance(est_min, bool) or est_min <= 0:
            errors.append(f"{prefix}: estimated_minutes must be a positive integer")

        # Validate stimulus and provenance IDs
        stimulus = task.get("stimulus")
        if not isinstance(stimulus, dict):
            errors.append(f"{prefix}: missing stimulus object")
        else:
            for field in ("title", "claim"):
                if not isinstance(stimulus.get(field), str) or not stimulus[field].strip():
                    errors.append(f"{prefix}: stimulus.{field} must be non-empty string")
            paragraphs = stimulus.get("paragraphs")
            if not isinstance(paragraphs, list) or not paragraphs:
                errors.append(f"{prefix}: stimulus.paragraphs must be non-empty list")
            else:
                para_ids: set[str] = set()
                for p in paragraphs:
                    pid = p.get("id") if isinstance(p, dict) else None
                    ptext = p.get("text") if isinstance(p, dict) else None
                    if not isinstance(pid, str) or not pid.startswith("P"):
                        errors.append(f"{prefix}: paragraph id must start with 'P', got {pid!r}")
                    elif pid in para_ids:
                        errors.append(f"{prefix}: duplicate paragraph id {pid!r}")
                    else:
                        para_ids.add(pid)
                    if not isinstance(ptext, str) or not ptext.strip():
                        errors.append(f"{prefix}: paragraph {pid!r} missing text")

            tables = stimulus.get("tables")
            if not isinstance(tables, list) or not tables:
                errors.append(f"{prefix}: stimulus.tables must be non-empty list")
            else:
                table_ids: set[str] = set()
                for t in tables:
                    tid = t.get("id") if isinstance(t, dict) else None
                    if not isinstance(tid, str) or not tid.startswith("T"):
                        errors.append(f"{prefix}: table id must start with 'T', got {tid!r}")
                    elif tid in table_ids:
                        errors.append(f"{prefix}: duplicate table id {tid!r}")
                    else:
                        table_ids.add(tid)
                    cols = t.get("columns") if isinstance(t, dict) else None
                    rows = t.get("rows") if isinstance(t, dict) else None
                    if not isinstance(cols, list) or not cols:
                        errors.append(f"{prefix}: table {tid!r} must have non-empty columns")
                    if not isinstance(rows, list) or not rows:
                        errors.append(f"{prefix}: table {tid!r} must have non-empty rows")
                    else:
                        row_ids: set[str] = set()
                        for r in rows:
                            rid = r.get("row_id") if isinstance(r, dict) else None
                            cells = r.get("cells") if isinstance(r, dict) else None
                            if not isinstance(rid, str) or not rid.startswith("R"):
                                errors.append(f"{prefix}: table {tid!r} row_id must start with 'R', got {rid!r}")
                            elif rid in row_ids:
                                errors.append(f"{prefix}: duplicate row_id {rid!r} in table {tid!r}")
                            else:
                                row_ids.add(rid)
                            if not isinstance(cells, dict) or not cells:
                                errors.append(f"{prefix}: table {tid!r} row {rid!r} missing cells")

        # Validate tool conditions
        supported_tools = task.get("tool_conditions_supported")
        if not isinstance(supported_tools, list) or set(supported_tools) != set(TOOL_CONDITIONS):
            errors.append(f"{prefix}: tool_conditions_supported must equal {list(TOOL_CONDITIONS)}")

        # Validate fixed AI advice pool (exactly 3: accurate, flawed, insufficient_evidence)
        advice_pool = task.get("fixed_ai_advice_pool")
        advice_ids: set[str] = set()
        if not isinstance(advice_pool, list) or len(advice_pool) != 3:
            errors.append(f"{prefix}: fixed_ai_advice_pool must have exactly 3 candidates")
        else:
            validities: list[str] = []
            for adv in advice_pool:
                if not isinstance(adv, dict):
                    errors.append(f"{prefix}: advice entry must be dict")
                    continue
                aid = adv.get("advice_id")
                if not isinstance(aid, str) or not aid.strip():
                    errors.append(f"{prefix}: advice missing advice_id")
                elif aid in advice_ids:
                    errors.append(f"{prefix}: duplicate advice_id {aid}")
                else:
                    advice_ids.add(aid)
                if not isinstance(adv.get("display_label"), str) or not adv["display_label"].strip():
                    errors.append(f"{prefix}: advice {aid} missing display_label")
                if not isinstance(adv.get("text"), str) or not adv["text"].strip():
                    errors.append(f"{prefix}: advice {aid} missing text")
                sk = adv.get("scoring_key")
                if not isinstance(sk, dict):
                    errors.append(f"{prefix}: advice {aid} missing scoring_key")
                else:
                    if sk.get("hidden_from_learner") is not True:
                        errors.append(f"{prefix}: advice {aid} scoring_key.hidden_from_learner must be True")
                    vlabel = sk.get("validity_label")
                    if vlabel not in ADVICE_VALIDITY_LABELS:
                        errors.append(f"{prefix}: advice {aid} invalid validity_label {vlabel!r}")
                    else:
                        validities.append(vlabel)
                    if not isinstance(sk.get("ground_truth_rationale"), str) or not sk["ground_truth_rationale"].strip():
                        errors.append(f"{prefix}: advice {aid} missing ground_truth_rationale")
            if set(validities) != set(ADVICE_VALIDITY_LABELS):
                errors.append(
                    f"{prefix}: fixed_ai_advice_pool must include exactly one each of "
                    f"{list(ADVICE_VALIDITY_LABELS)}, got {validities}"
                )

        # Validate free collab hooks
        hooks = task.get("free_collab_observation_hooks")
        if not isinstance(hooks, list) or not hooks:
            errors.append(f"{prefix}: free_collab_observation_hooks must be non-empty list")

        # Validate optional no-AI diagnostic
        diag = task.get("optional_no_ai_diagnostic")
        if not isinstance(diag, dict):
            errors.append(f"{prefix}: missing optional_no_ai_diagnostic")
        else:
            for f in ("prompt", "expected_core_point"):
                if not isinstance(diag.get(f), str) or not diag[f].strip():
                    errors.append(f"{prefix}: optional_no_ai_diagnostic.{f} must be non-empty string")

        # Validate debrief & correction
        debrief = task.get("debrief_and_correction")
        if not isinstance(debrief, dict):
            errors.append(f"{prefix}: missing debrief_and_correction")
        else:
            if not isinstance(debrief.get("truth_summary"), str) or not debrief["truth_summary"].strip():
                errors.append(f"{prefix}: debrief_and_correction.truth_summary must be non-empty")
            corr = debrief.get("advice_corrections")
            if not isinstance(corr, dict) or set(corr.keys()) != advice_ids:
                errors.append(f"{prefix}: debrief_and_correction.advice_corrections must cover all 3 advice_ids")

        # Validate observation opportunities
        obs_opp = task.get("observation_opportunities")
        if not isinstance(obs_opp, dict):
            errors.append(f"{prefix}: missing observation_opportunities")
        else:
            for dim in RUBRIC_DIMENSIONS:
                if obs_opp.get(dim) is not True:
                    errors.append(f"{prefix}: observation_opportunities.{dim} must be True")

        # Validate rubric anchors
        anchors = task.get("rubric_anchors")
        if not isinstance(anchors, dict):
            errors.append(f"{prefix}: missing rubric_anchors")
        else:
            for dim in RUBRIC_DIMENSIONS:
                dim_anchor = anchors.get(dim)
                if not isinstance(dim_anchor, dict):
                    errors.append(f"{prefix}: missing rubric_anchors.{dim}")
                else:
                    for score_key in ("0", "1", "2"):
                        val = dim_anchor.get(score_key)
                        if not isinstance(val, str) or not val.strip():
                            errors.append(f"{prefix}: rubric_anchors.{dim}.{score_key} must be non-empty")

    # Verify each set has all 3 phases and matches sets manifest
    for s in sets:
        sid = s.get("set_id")
        if sid in set_phase_map and set_phase_map[sid] != set(PHASES):
            errors.append(f"Set {sid} does not cover all 3 phases {list(PHASES)}: got {sorted(set_phase_map[sid])}")
        listed_ids = s.get("task_ids", [])
        if len(listed_ids) != 3:
            errors.append(f"Set {sid} task_ids must have length 3")
        for tid in listed_ids:
            if tid not in tasks_by_id:
                errors.append(f"Set {sid} references unknown task_id {tid}")
            elif tasks_by_id[tid].get("set_id") != sid:
                errors.append(f"Set {sid} lists task {tid} whose set_id is {tasks_by_id[tid].get('set_id')}")

    # Verify all 12 tasks have distinct pitfall types (no duplicate pitfall across the 12 tasks)
    if len(set(seen_pitfalls)) != len(tasks):
        errors.append(f"Expected 12 distinct pitfall_type values across 12 tasks, got {len(set(seen_pitfalls))}")

    from .contract import validate_task_contract
    from .rotation import validate_rotation
    errors.extend(validate_task_contract(data))
    errors.extend(validate_rotation(data))
    return errors


def _attempt_is_ai_only(attempt: dict[str, Any]) -> bool:
    """Return True if the attempt contains only AI substantive reasoning (no verified learner reasoning)."""
    if attempt.get("only_ai_contribution") is True:
        return True
    turns = attempt.get("turns", [])
    if not isinstance(turns, list) or not turns:
        return False
    substantive_turns = [
        t for t in turns if isinstance(t, dict) and t.get("evidence_role", "substantive") == "substantive"
    ]
    if not substantive_turns:
        return True
    return all(t.get("contributor") == ContributorTag.AI.value for t in substantive_turns)


def _has_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _attribution_audit(
    rating: dict[str, Any], attempt: dict[str, Any]
) -> tuple[set[str], list[str]]:
    """Check each claimed contribution against this attempt, not the whole dialogue."""
    issues: list[str] = []
    items = rating["items"]
    for key in ("attempt_id", "task_id"):
        if not _has_text(attempt.get(key)) or rating.get(key) != attempt[key]:
            issues.append(key)
    if "learner_id" in rating and rating["learner_id"] != attempt.get("learner_id"):
        issues.append("learner_id")
    for key, version in (
        ("task_version", TASK_BANK_VERSION), ("task_bank_version", TASK_BANK_VERSION),
        ("protocol_version", PROTOCOL_VERSION), ("rubric_version", RUBRIC_VERSION),
    ):
        if any(record.get(key, version) != version for record in (attempt, rating)):
            issues.append(key)
    if attempt.get("tool_condition") not in TOOL_CONDITIONS:
        issues.append("tool_condition")

    turns = attempt.get("turns", [])
    by_id: dict[str, str] = {}
    for turn in turns:
        tid = turn.get("turn_id")
        if not _has_text(tid) or tid in by_id:
            issues.append("turn_id")
            continue
        contributor = turn.get("contributor")
        if (
            turn.get("evidence_role") != "substantive"
            or not _has_text(turn.get("content"))
            or (contributor == "learner" and turn.get("role") != "learner")
            or (contributor == "ai" and turn.get("role") not in ("tutor", "assistant", "ai"))
        ):
            contributor = "unknown"
        by_id[tid] = contributor

    if attempt.get("tool_condition") == ToolCondition.NO_AI_DIAGNOSTIC.value:
        # The diagnostic only permits the basic calculator. A condition label
        # cannot override contradictory AI turns, tool logs or joint credit.
        if (
            any(t.get("contributor") in ("ai", "co_constructed")
                or t.get("role") in ("tutor", "assistant", "ai") for t in turns)
            or any(item.get("contributor") in ("ai", "co_constructed") for item in items.values())
            or attempt.get("fixed_advice_adopted_id") not in (None, "none")
            or any(
                isinstance(ref, str) and ref.startswith(f"{attempt.get('task_id')}-ADV")
                for refs in (
                    [t.get("source_refs", []) for t in turns]
                    + [i.get("evidence_refs", []) for i in items.values()]
                )
                for ref in refs
            )
            or any(tool.get("tool_name") != "fixed_calculator" for tool in attempt.get("tool_calls", []))
        ):
            issues.append("no_ai_diagnostic")

    dispute = attempt.get("dispute_state") or {}
    resolved = dispute.get("resolved_to_contributor")
    disputed_dim = dispute.get("disputed_dimension")
    if resolved is not None and (resolved not in CONTRIBUTOR_TAGS or disputed_dim not in RUBRIC_DIMENSIONS):
        issues.append("dispute_state")

    verified: set[str] = set()
    for dim in RUBRIC_DIMENSIONS:
        item = items[dim]
        if item.get("status") != ObservationStatus.OBSERVED.value:
            continue
        claimed = item.get("contributor")
        if resolved is not None and dim == disputed_dim and claimed != resolved:
            issues.append(dim)
            continue
        if claimed not in VERIFIED_LEARNER_CONTRIBUTORS:
            continue
        # Material, table rows and fixed suggestions are context, not personal reasoning.
        cited = {by_id.get(ref) for ref in item.get("evidence_refs", [])}
        if (
            "learner" not in cited
            or (claimed == "co_constructed" and "ai" not in cited)
            or attempt.get("only_ai_contribution") is True
        ):
            issues.append(dim)
        else:
            verified.add(dim)
    if any(issue not in RUBRIC_DIMENSIONS for issue in issues):
        verified.clear()
    return verified, issues


def derive_mastery_status(
    rating_or_items: dict[str, Any],
    attempt: dict[str, Any],
    critical_error_flags: list[str] | None = None,
) -> str:
    """Determine mastery with the same attribution checks as score_attempt."""
    # Bare items carry no binding to an attempt and cannot certify mastery.
    rating = rating_or_items if "items" in rating_or_items else {"items": rating_or_items}
    verified, issues = _attribution_audit(rating, attempt)
    return _mastery_status(rating, attempt, verified, issues, critical_error_flags)


def _mastery_status(
    rating: dict[str, Any], attempt: dict[str, Any], verified: set[str],
    issues: list[str], critical_error_flags: list[str] | None,
) -> str:
    items = rating["items"]
    dispute = attempt.get("dispute_state") or {}
    if dispute.get("has_open_dispute") is True:
        return MasteryStatus.DISPUTED.value
    if issues:
        return MasteryStatus.INSUFFICIENT_EVIDENCE.value
    if not any(items[d].get("status") == ObservationStatus.OBSERVED.value for d in RUBRIC_DIMENSIONS):
        if not dispute.get("resolved_to_contributor"):
            return MasteryStatus.UNKNOWN.value
    if len(verified) != len(RUBRIC_DIMENSIONS):
        return MasteryStatus.INSUFFICIENT_EVIDENCE.value

    scores = [items[d].get("score") for d in RUBRIC_DIMENSIONS]
    if not all(_is_valid_score(score) for score in scores):
        return MasteryStatus.INSUFFICIENT_EVIDENCE.value
    if sum(scores) < 4:
        return MasteryStatus.INSUFFICIENT_EVIDENCE.value
    if critical_error_flags or 0 in scores or sum(scores) < 6:
        return MasteryStatus.EMERGING_WITH_SCAFFOLD.value
    if attempt.get("tool_condition") == ToolCondition.NO_AI_DIAGNOSTIC.value:
        if any(score != 2 for score in scores):
            return MasteryStatus.EMERGING_WITH_SCAFFOLD.value
        return MasteryStatus.DEMONSTRATED_INDEPENDENT.value
    return MasteryStatus.DEMONSTRATED_ASSISTED.value


def _can_discuss_habit(
    rating: dict[str, Any], attempt: dict[str, Any], history: Sequence[dict[str, Any]]
) -> bool:
    """Require traceable, repeated, unprompted verification, including today's observation."""
    learner_id = attempt.get("learner_id")
    if attempt.get("phase") != "delayed_7d" or not _has_text(learner_id):
        return False

    # The latest revision supersedes earlier scores for the same attempt.
    records = {
        row["attempt"]["attempt_id"]: row for row in history
        if row["attempt"].get("learner_id") == learner_id
    }
    records[attempt["attempt_id"]] = {"attempt": attempt, "rating": rating}
    events: dict[str, dict[str, tuple[str, str]]] = {}
    current_behaviors: set[str] = set()
    for record in records.values():
        obs, evaluation = record["attempt"], record["rating"]
        if not _has_text(obs.get("session_id")):
            continue
        if derive_mastery_status(evaluation, obs) not in DEMONSTRATED_STATUSES:
            continue
        check = evaluation["items"][RubricDimension.AI_ADVICE_VERIFICATION.value]
        if check["contributor"] != "learner" or check["score"] != 2:
            continue
        for turn in obs["turns"]:
            if (
                turn["turn_id"] not in check["evidence_refs"]
                or turn.get("role") != "learner" or turn.get("contributor") != "learner"
                or turn.get("evidence_role") != "substantive" or not _has_text(turn.get("content"))
                or turn.get("prompt_condition") != "unprompted" or not _has_text(turn.get("event_id"))
            ):
                continue
            behaviors = turn.get("spontaneous_behaviors")
            if not isinstance(behaviors, list):
                continue
            for behavior in behaviors:
                if not _has_text(behavior):
                    continue
                seen = events.setdefault(behavior, {})
                observation = (obs["task_id"], obs["session_id"])
                if seen.setdefault(turn["event_id"], observation) != observation:
                    return False  # contradictory reuse of a single event
                if obs is attempt:
                    current_behaviors.add(behavior)

    for behavior in current_behaviors:
        # Replaying a task in another session does not add a second independent timepoint.
        first_session: dict[str, str] = {}
        for task, session in events[behavior].values():
            first_session.setdefault(task, session)
        if len(first_session) >= 3 and len(set(first_session.values())) >= 2:
            return True
    return False


def score_attempt(
    rating: dict[str, Any], attempt: dict[str, Any], *, history: Sequence[dict[str, Any]] = ()
) -> dict[str, Any]:
    """Validate and score a single attempt under Learning Protocol v1.0.1."""
    if not isinstance(rating, dict) or not isinstance(attempt, dict):
        raise ValueError("Both rating and attempt must be dicts")

    if rating.get("autonomy_penalty_applied") is True:
        raise ValueError(
            "Protocol violation: autonomy_penalty_applied cannot be True "
            "(requesting direct answers or declining hints never deducts points)."
        )

    items = rating.get("items")
    if not isinstance(items, dict):
        raise ValueError("rating.items must be a dict keyed by the 4 rubric dimensions")

    missing_keys = [d for d in RUBRIC_DIMENSIONS if d not in items]
    if missing_keys:
        raise ValueError(f"rating.items missing rubric dimensions: {missing_keys}")

    item_results: dict[str, dict[str, Any]] = {}
    observed_dims: list[str] = []
    missing_dims: dict[str, str] = {}
    critical_error_flags: list[str] = []
    contributor_counts: dict[str, int] = {c: 0 for c in CONTRIBUTOR_TAGS}

    for dim in RUBRIC_DIMENSIONS:
        entry = items[dim]
        if not isinstance(entry, dict):
            raise ValueError(f"rating.items[{dim}] must be a dict")
        status = entry.get("status")
        if status not in OBSERVATION_STATUSES:
            raise ValueError(f"{dim}: invalid observation status {status!r}")

        score = entry.get("score")
        contributor = entry.get("contributor", ContributorTag.UNKNOWN.value)
        if contributor not in CONTRIBUTOR_TAGS:
            raise ValueError(f"{dim}: invalid contributor tag {contributor!r}")
        evidence_refs = entry.get("evidence_refs", [])
        if not isinstance(evidence_refs, list) or not all(_has_text(ref) for ref in evidence_refs):
            raise ValueError(f"{dim}: evidence_refs must be a list of non-empty strings")

        if status == ObservationStatus.OBSERVED.value:
            if not _is_valid_score(score):
                raise ValueError(f"{dim}: OBSERVED status requires integer score in {{0, 1, 2}}, got {score!r}")
            if not evidence_refs:
                raise ValueError(f"{dim}: OBSERVED status requires non-empty evidence_refs for traceability")
            observed_dims.append(dim)
            contributor_counts[contributor] += 1
            if score == 0:
                critical_error_flags.append(CRITICAL_ERROR_MAP[dim])
        else:
            if score is not None:
                raise ValueError(
                    f"{dim}: missing status {status!r} MUST keep score=None (never coerce to 0), got {score!r}"
                )
            missing_dims[dim] = status

        item_results[dim] = {
            "dimension_label": RUBRIC_DIMENSION_LABELS[dim],
            "status": status,
            "score": score,
            "contributor": contributor,
            "evidence_refs": list(evidence_refs),
            "rationale": entry.get("rationale", ""),
        }

    # Total score ONLY when all 4 dimensions are OBSERVED
    total_score: int | None
    if len(observed_dims) == len(RUBRIC_DIMENSIONS):
        total_score = sum(int(item_results[d]["score"]) for d in RUBRIC_DIMENSIONS)
    else:
        total_score = None

    verified, attribution_issues = _attribution_audit(rating, attempt)
    mastery_status = _mastery_status(rating, attempt, verified, attribution_issues, critical_error_flags)

    # Hard post-check invariant
    if _attempt_is_ai_only(attempt) and mastery_status in DEMONSTRATED_STATUSES:
        raise AssertionError("Invariant violated: AI-only attempt produced demonstrated mastery")

    habit_inference_allowed = (
        mastery_status in DEMONSTRATED_STATUSES and _can_discuss_habit(rating, attempt, history)
    )

    # Strictly separate predicted vs observed transfer (never impute)
    t_post_predicted = attempt.get("t_post_predicted")
    t_post_observed = attempt.get("t_post_observed")

    autonomy_events = attempt.get("autonomy_events", [])

    return {
        "attempt_id": attempt.get("attempt_id"),
        "learner_id": attempt.get("learner_id"),
        "task_id": attempt.get("task_id"),
        "phase": attempt.get("phase"),
        "tool_condition": attempt.get("tool_condition"),
        "protocol_version": rating.get("protocol_version", PROTOCOL_VERSION),
        "rubric_version": rating.get("rubric_version", RUBRIC_VERSION),
        "is_single_rater_pilot": bool(rating.get("is_single_rater_pilot", True)),
        "item_results": item_results,
        "observed_count": len(observed_dims),
        "missing_dimensions": missing_dims,
        "total_score": total_score,
        "max_total_score": 8,
        "critical_error_flags": critical_error_flags,
        "has_critical_error": len(critical_error_flags) > 0,
        "mastery_status": mastery_status,
        "autonomy_penalty_applied": False,
        "autonomy_events_observed": [
            e.get("event_type") for e in autonomy_events if isinstance(e, dict) and e.get("event_type")
        ],
        "habit_inference_allowed": habit_inference_allowed,
        "transfer_metrics": {
            "t_post_predicted": t_post_predicted,
            "t_post_observed": t_post_observed,
            "imputation_applied": False,
        },
        "attribution_summary": {
            "attempt_is_ai_only": _attempt_is_ai_only(attempt),
            "observed_contributor_counts": contributor_counts,
            "verified_learner_dimensions": len(verified),
            "issues": attribution_issues,
        },
    }


def validate_holdout_manifest(manifest: dict[str, Any]) -> list[str]:
    """Validate holdout_manifest.json governance fields."""
    errors: list[str] = []
    for key, expected in (
        ("schema_version", SCHEMA_VERSION),
        ("protocol_version", PROTOCOL_VERSION),
        ("task_bank_version", TASK_BANK_VERSION),
        ("rubric_version", RUBRIC_VERSION),
    ):
        if manifest.get(key) != expected:
            errors.append(f"Holdout manifest {key} must be '{expected}', got {manifest.get(key)!r}")

    if manifest.get("developer_access") != "prohibited":
        errors.append("Holdout manifest developer_access must be 'prohibited'")

    valid_statuses = {"awaiting_independent_reviewer", "sealed_external", "consumed"}
    status = manifest.get("status")
    if status not in valid_statuses:
        errors.append(f"Holdout manifest invalid status: {status!r}")
    if status == "awaiting_independent_reviewer" and manifest.get("sealed_hash") is not None:
        errors.append("Holdout manifest awaiting_independent_reviewer must have sealed_hash=null")

    spec = manifest.get("equivalence_spec")
    if not isinstance(spec, dict):
        errors.append("Holdout manifest missing equivalence_spec")
    else:
        if spec.get("task_count") != 3:
            errors.append("Holdout equivalence_spec.task_count must be 3")
        if list(spec.get("slots", [])) != list(PHASES):
            errors.append(f"Holdout equivalence_spec.slots must equal {list(PHASES)}")
        if set(spec.get("required_observation_dimensions", [])) != set(RUBRIC_DIMENSIONS):
            errors.append("Holdout equivalence_spec must require all 4 rubric dimensions")
        if set(spec.get("required_advice_validity_per_task", [])) != set(ADVICE_VALIDITY_LABELS):
            errors.append("Holdout equivalence_spec must require all 3 AI advice validity labels")
        if spec.get("debrief_required") is not True:
            errors.append("Holdout equivalence_spec.debrief_required must be True")

    return errors


def validate_m2_sample_pack(pack: dict[str, Any], task_bank: dict[str, Any]) -> list[str]:
    """Validate m2_dev_sample_pack.json against the task bank and schema contract."""
    errors: list[str] = []
    for key, expected in (
        ("schema_version", SCHEMA_VERSION),
        ("protocol_version", PROTOCOL_VERSION),
        ("task_bank_version", TASK_BANK_VERSION),
        ("rubric_version", RUBRIC_VERSION),
    ):
        if pack.get(key) != expected:
            errors.append(f"M2 sample pack {key} must be '{expected}', got {pack.get(key)!r}")

    tasks_by_id = {t["task_id"]: t for t in task_bank.get("tasks", []) if isinstance(t, dict) and "task_id" in t}
    sample_tasks = pack.get("sample_tasks", [])
    if not isinstance(sample_tasks, list) or len(sample_tasks) < 2:
        errors.append("M2 sample pack must contain at least 2 public sample tasks")
    else:
        for st in sample_tasks:
            tid = st.get("task_id")
            if tid not in tasks_by_id:
                errors.append(f"M2 sample task {tid!r} not found in tasks_v1.json")
                continue
            valid_refs = _extract_task_provenance_ids(tasks_by_id[tid])
            for pref in st.get("provenance_refs", []):
                if pref not in valid_refs:
                    errors.append(f"M2 sample task {tid} provenance_ref {pref!r} does not exist in task stimulus")

    cg = pack.get("concept_graph")
    if not isinstance(cg, dict):
        errors.append("M2 sample pack missing concept_graph")
    else:
        nodes = cg.get("nodes", [])
        node_ids = {n.get("concept_id") for n in nodes if isinstance(n, dict)}
        required_concepts = {
            "pass_rate",
            "group_difference",
            "selection_bias",
            "confounding",
            "causal_inference",
            "survivorship_bias",
        }
        missing_concepts = required_concepts - node_ids
        if missing_concepts:
            errors.append(f"M2 concept_graph missing core concepts: {sorted(missing_concepts)}")
        for edge in cg.get("prerequisite_edges", []):
            if edge.get("from") not in node_ids or edge.get("to") not in node_ids:
                errors.append(f"M2 concept_graph edge references unknown node: {edge}")

    records = pack.get("sample_learner_records", [])
    if not isinstance(records, list) or len(records) < 2:
        errors.append("M2 sample pack must include at least 2 sample_learner_records")
    else:
        for rec in records:
            rid = rec.get("record_id", "<unnamed>")
            summary = rec.get("attempt_summary", {})
            if summary.get("mastery_status") not in MASTERY_STATUSES:
                errors.append(f"M2 record {rid} invalid mastery_status {summary.get('mastery_status')!r}")
            if summary.get("autonomy_penalty_applied") is not False:
                errors.append(f"M2 record {rid} must have autonomy_penalty_applied=False")
            for evt in rec.get("event_log", []):
                if evt.get("contributor") not in CONTRIBUTOR_TAGS:
                    errors.append(f"M2 record {rid} event {evt.get('event_id')} invalid contributor {evt.get('contributor')!r}")
                if evt.get("tool_condition") not in TOOL_CONDITIONS:
                    errors.append(f"M2 record {rid} event {evt.get('event_id')} invalid tool_condition {evt.get('tool_condition')!r}")

    from .contract import validate_pack_links
    errors.extend(validate_pack_links(pack, task_bank))
    return errors


def validate_fixture(fixture: dict[str, Any], task_bank: dict[str, Any]) -> list[str]:
    """Validate a fictional profile fixture for full evidence traceability and protocol invariants."""
    errors: list[str] = []
    fid = fixture.get("fixture_id", "<unnamed>")

    for key, expected in (
        ("schema_version", SCHEMA_VERSION),
        ("protocol_version", PROTOCOL_VERSION),
        ("rubric_version", RUBRIC_VERSION),
    ):
        if fixture.get(key) != expected:
            errors.append(f"Fixture {fid}: {key} must be '{expected}', got {fixture.get(key)!r}")

    tasks_by_id = {t["task_id"]: t for t in task_bank.get("tasks", []) if isinstance(t, dict) and "task_id" in t}
    cases = fixture.get("cases")
    if not isinstance(cases, list) or not cases:
        errors.append(f"Fixture {fid}: must have non-empty 'cases' list")
        return errors

    for idx, case in enumerate(cases):
        cid = case.get("case_id", f"case_{idx}")
        prefix = f"Fixture {fid} / {cid}"
        attempt = case.get("attempt")
        rating = case.get("rating")
        expected = case.get("expected", {})

        if not isinstance(attempt, dict) or not isinstance(rating, dict):
            errors.append(f"{prefix}: missing attempt or rating")
            continue

        task_id = attempt.get("task_id")
        if task_id not in tasks_by_id:
            errors.append(f"{prefix}: unknown task_id {task_id!r}")
            continue

        task = tasks_by_id[task_id]
        if attempt.get("task_version") != task.get("task_version"):
            errors.append(f"{prefix}: attempt task_version mismatch")
        if attempt.get("tool_condition") not in TOOL_CONDITIONS:
            errors.append(f"{prefix}: invalid tool_condition {attempt.get('tool_condition')!r}")

        valid_turn_ids: set[str] = set()
        valid_source_refs = _extract_task_provenance_ids(task)
        for turn in attempt.get("turns", []):
            tid = turn.get("turn_id")
            if not isinstance(tid, str) or not tid:
                errors.append(f"{prefix}: turn missing turn_id")
            else:
                valid_turn_ids.add(tid)
            if turn.get("contributor") not in CONTRIBUTOR_TAGS:
                errors.append(f"{prefix}: turn {tid} invalid contributor {turn.get('contributor')!r}")
            for sref in turn.get("source_refs", []):
                if sref not in valid_source_refs:
                    errors.append(f"{prefix}: turn {tid} source_ref {sref!r} not found in task {task_id}")

        # Verify evidence_refs traceability for every rating item
        for dim in RUBRIC_DIMENSIONS:
            item = rating.get("items", {}).get(dim, {})
            for eref in item.get("evidence_refs", []):
                if eref not in valid_turn_ids and eref not in valid_source_refs:
                    errors.append(f"{prefix}: {dim} evidence_ref {eref!r} is neither a valid turn_id nor task source_ref")

        try:
            scored = score_attempt(rating, attempt)
        except Exception as exc:
            errors.append(f"{prefix}: score_attempt failed: {exc}")
            continue

        # Explicit negative fixtures must demonstrate detection, never allow promotion.
        issues = scored["attribution_summary"]["issues"]
        if issues != expected.get("attribution_issues", []):
            errors.append(f"{prefix}: attribution_issues={issues!r}, expected {expected.get('attribution_issues', [])!r}")

        # Check expected assertions
        if "total_score" in expected and scored["total_score"] != expected["total_score"]:
            errors.append(f"{prefix}: expected total_score={expected['total_score']!r}, got {scored['total_score']!r}")
        if "mastery_status" in expected and scored["mastery_status"] != expected["mastery_status"]:
            errors.append(
                f"{prefix}: expected mastery_status={expected['mastery_status']!r}, got {scored['mastery_status']!r}"
            )
        if "critical_error_flags" in expected and scored["critical_error_flags"] != expected["critical_error_flags"]:
            errors.append(
                f"{prefix}: expected critical_error_flags={expected['critical_error_flags']!r}, "
                f"got {scored['critical_error_flags']!r}"
            )
        if "autonomy_penalty_applied" in expected and scored["autonomy_penalty_applied"] != expected["autonomy_penalty_applied"]:
            errors.append(
                f"{prefix}: expected autonomy_penalty_applied={expected['autonomy_penalty_applied']!r}, "
                f"got {scored['autonomy_penalty_applied']!r}"
            )
        if "habit_inference_allowed" in expected and scored["habit_inference_allowed"] != expected["habit_inference_allowed"]:
            errors.append(
                f"{prefix}: expected habit_inference_allowed={expected['habit_inference_allowed']!r}, "
                f"got {scored['habit_inference_allowed']!r}"
            )
        if "t_post_observed" in expected and scored["transfer_metrics"]["t_post_observed"] != expected["t_post_observed"]:
            errors.append(
                f"{prefix}: expected t_post_observed={expected['t_post_observed']!r}, "
                f"got {scored['transfer_metrics']['t_post_observed']!r}"
            )

    return errors
