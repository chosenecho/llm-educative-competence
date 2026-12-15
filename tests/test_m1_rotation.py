"""Regression checks for task difficulty, position effects and replayable grading."""

import json
from collections import Counter, defaultdict
from pathlib import Path

import pytest

from src.learning.protocol_v1 import PHASES, load_json, validate_task_bank
from src.learning.rotation import DISPLAY_LABELS, prepare_fixed_advice, resolve_advice


@pytest.fixture
def bank():
    return load_json(Path(__file__).resolve().parents[1] / "data/learning_v1/tasks_v1.json")


def test_each_task_occurs_at_all_timepoints_and_never_twice_for_one_person(bank):
    times = defaultdict(list)
    for row in bank["rotation_schedule"]["cohorts"]:
        sets = {row[p]["set_id"] for p in PHASES}
        assert len(sets) == 3 and row["reserve_set_id"] not in sets
        for p in PHASES:
            times[row[p]["task_id"]].append(p)
    assert set(times) == {t["task_id"] for t in bank["tasks"]}
    assert all(Counter(assigned) == Counter(PHASES) for assigned in times.values())


def test_advice_position_is_balanced_and_grading_survives_every_permutation(bank):
    slots = defaultdict(Counter)
    labels_seen = defaultdict(list)
    origin = {a["advice_id"]: a for t in bank["tasks"] for a in t["fixed_ai_advice_pool"]}
    for a in origin.values():
        slots["static", a["scoring_key"]["validity_label"]][a["display_label"]] += 1
    for row in bank["rotation_schedule"]["cohorts"]:
        for phase in PHASES:
            view, audit = prepare_fixed_advice(bank, row["cohort_id"], phase)
            assert (view, audit) == prepare_fixed_advice(bank, row["cohort_id"], phase)
            assert audit["rotation_revision"] == "m1-r2"
            assert audit["task_id"] == row[phase]["task_id"]
            assert [a["display_label"] for a in view["fixed_ai_advice_pool"]] == list(DISPLAY_LABELS)
            for displayed in view["fixed_ai_advice_pool"]:
                label = displayed["display_label"]
                aid = audit["display_to_advice_id"][label]
                result = resolve_advice(bank, json.loads(json.dumps(audit)), label)
                assert result["display_label"] == label
                assert result["advice_id"] == aid
                assert displayed["text"] == origin[aid]["text"] == result["text"]
                assert result["scoring_key"] == origin[aid]["scoring_key"]
                labels_seen[aid].append(label)
                slots[phase, result["scoring_key"]["validity_label"]][label] += 1
    assert len(labels_seen) == 36
    assert all(Counter(v) == Counter(DISPLAY_LABELS) for v in labels_seen.values())
    assert len(slots) == 12
    assert all(c == dict.fromkeys(DISPLAY_LABELS, 4) for c in slots.values())


def test_learner_view_omits_keys_hidden_metadata_and_undeclared_columns(bank):
    task = bank["tasks"][0]
    stimulus = task["stimulus"]
    stimulus["scoring_key"] = "private"
    stimulus["paragraphs"][0]["pitfall_type"] = "private"
    stimulus["tables"][0]["rows"][0]["cells"]["teacher_note"] = "private"
    view, _ = prepare_fixed_advice(bank, "Cohort_1", "pre")
    assert set(view) == {"stimulus", "learner_prompt", "fixed_ai_advice_pool"}
    assert all(set(a) == {"display_label", "text"} for a in view["fixed_ai_advice_pool"])
    serialized = json.dumps(view)
    assert "private" not in serialized
    assert task["task_id"] not in serialized


@pytest.mark.parametrize("field", ["rotation_revision", "task_id", "task_bank_version", "display_to_advice_id"])
def test_cannot_silently_grade_a_stale_or_altered_order(bank, field):
    _, audit = prepare_fixed_advice(bank, "Cohort_1", "pre")
    if field == "display_to_advice_id":
        mapping = audit[field]
        a, b, _ = DISPLAY_LABELS
        mapping[a], mapping[b] = mapping[b], mapping[a]
    else:
        audit[field] = "old"
    with pytest.raises(ValueError):
        resolve_advice(bank, audit, DISPLAY_LABELS[0])


@pytest.mark.parametrize("defect", ["four_rows", "same_set_wrong_task", "repeated_set", "duplicate_id",
                                     "bad_order", "fixed_positions", "static_positions"])
def test_validator_rejects_unbalanced_or_invalid_assignments(bank, defect):
    rows = bank["rotation_schedule"]["cohorts"]
    if defect == "four_rows":
        del rows[4:]
    elif defect == "same_set_wrong_task":
        rows[0]["pre"] = rows[4]["pre"]
    elif defect == "repeated_set":
        rows[0]["reserve_set_id"] = rows[0]["pre"]["set_id"]
    elif defect == "duplicate_id":
        rows[0]["cohort_id"] = rows[1]["cohort_id"]
    elif defect == "bad_order":
        order = rows[0]["pre"]["advice_order"]
        order[0] = order[1]
    elif defect == "fixed_positions":
        for row in rows:
            for p in PHASES:
                row[p]["advice_order"].sort()
    else:
        for task in bank["tasks"]:
            pool = task["fixed_ai_advice_pool"]
            pool.sort(key=lambda a: a["advice_id"])
            for label, candidate in zip(DISPLAY_LABELS, pool):
                candidate["display_label"] = label
    assert validate_task_bank(bank)
    with pytest.raises(ValueError):
        prepare_fixed_advice(bank, "Cohort_1", "pre")
