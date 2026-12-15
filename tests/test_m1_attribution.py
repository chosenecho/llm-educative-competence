"""Counterexamples from docs/acceptance/m1-review.md and positive controls."""

import sys
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.learning.protocol_v1 import (  # noqa: E402
    RUBRIC_DIMENSIONS,
    derive_mastery_status,
    load_json,
    score_attempt,
    validate_fixture,
)

@pytest.fixture
def profile():
    p = load_json(ROOT / "tests/fixtures/learning_v1/profile_self_deriver.json")
    p["cases"] = p["cases"][:1]
    p["cases"][0].pop("expected")
    return p


@pytest.mark.parametrize("case", [
    "ai_refs", "source_only", "wrong_id", "wrong_task", "missing_id", "correction",
    "mixed", "meta_only", "empty_content", "joint_missing_ai", "duplicate_turn",
])
def test_inconsistent_evidence_cannot_certify_mastery(profile, case):
    attempt = profile["cases"][0]["attempt"]
    rating = profile["cases"][0]["rating"]
    first = rating["items"]["assumption_identification"]
    if case == "ai_refs":
        for item in rating["items"].values():
            item.update(evidence_refs=["Z2"], contributor="learner")
    elif case == "source_only":
        attempt["turns"] = []
        for item in rating["items"].values():
            item.update(evidence_refs=["L1-A-PRE:P1"], contributor="learner")
    elif case == "wrong_id":
        rating["attempt_id"] = "ATT-OTHER"
    elif case == "wrong_task":
        rating["task_id"] = "L1-D-PRE"
    elif case == "missing_id":
        del rating["attempt_id"]
    elif case == "correction":
        attempt["dispute_state"] = {
            "has_open_dispute": False, "disputed_dimension": "assumption_identification",
            "resolved_to_contributor": "ai",
        }
    elif case == "mixed":
        attempt["tool_condition"] = "no_ai_diagnostic"
    elif case == "meta_only":
        first["evidence_refs"] = ["Z1"]
        attempt["turns"][0]["evidence_role"] = "meta_preference"
    elif case == "empty_content":
        first["evidence_refs"] = ["Z1"]
        attempt["turns"][0]["content"] = " "
    elif case == "joint_missing_ai":
        rating["items"]["evidence_selection"]["evidence_refs"] = ["Z1", "Z3"]
    elif case == "duplicate_turn":
        attempt["turns"].append(deepcopy(attempt["turns"][0]))

    score = score_attempt(rating, attempt)
    assert score["mastery_status"] == derive_mastery_status(rating, attempt) == "insufficient_evidence"
    assert score["attribution_summary"]["verified_learner_dimensions"] < 4
    assert score["attribution_summary"]["issues"]
    assert not score["habit_inference_allowed"]
    errors = validate_fixture(profile, load_json(ROOT / "data/learning_v1/tasks_v1.json"))
    assert any("attribution_issues" in error for error in errors)


def test_delayed_ai_task_with_pure_learner_credit_still_assisted(profile):
    row = profile["cases"][0]
    attempt, rating = row["attempt"], row["rating"]
    attempt.update(phase="delayed_7d", repeated_observations_count=2, spontaneous_behaviors=[])
    for item in rating["items"].values():
        item["contributor"] = "learner"
    for condition in ("ai_fixed_advice", "ai_free_collab"):
        attempt["tool_condition"] = condition
        result = score_attempt(rating, attempt)
        assert result["mastery_status"] == "demonstrated_assisted"
        assert not result["habit_inference_allowed"]


def observation(i):
    """One unprompted, individually attributed verification in a new task."""
    task = ["L1-A-PRE", "L1-B-IMM", "L1-C-DEL"][i]
    identity = {"task_id": task, "attempt_id": f"att_{i}"}
    turn = {
        "turn_id": "U1", "event_id": f"evt_{i}", "contributor": "learner",
        "role": "learner", "evidence_role": "substantive", "prompt_condition": "unprompted",
        "spontaneous_behaviors": ["checked_baseline_unprompted"],
        "content": ["参课前两组备考史不同。", "必须核对正常订单基数。", "还需要退出者的基线。"][i],
    }
    attempt = {
        **identity, "learner_id": "same_learner", "session_id": f"ses_{i // 2}",
        "tool_condition": "no_ai_diagnostic", "turns": [turn],
        "phase": ["pre", "immediate", "delayed_7d"][i],
        "tool_calls": [{"tool_name": "fixed_calculator"}],
    }
    rating = {
        **identity,
        "items": {d: {"status": "OBSERVED", "score": 2, "contributor": "learner",
                      "evidence_refs": ["U1"]} for d in RUBRIC_DIMENSIONS},
    }
    return {"attempt": attempt, "rating": rating}


def test_verified_no_ai_with_calculator_requires_each_dimension():
    row = observation(0)
    assert score_attempt(**row)["mastery_status"] == "demonstrated_independent"
    for dim in RUBRIC_DIMENSIONS[:2]:
        row["rating"]["items"][dim]["score"] = 1
    assert score_attempt(**row)["mastery_status"] != "demonstrated_independent"


@pytest.mark.parametrize("conflict", ["ai_turn", "joint", "tool_call", "fixed_advice", "source", "rating"])
def test_no_ai_condition_conflicts_are_checked_independently(conflict):
    row = observation(0)
    if conflict == "ai_turn":
        row["attempt"]["turns"].append({
            "turn_id": "AI1", "role": "tutor", "contributor": "ai",
            "content": "Check baseline.", "evidence_role": "substantive",
        })
    elif conflict == "joint":
        row["rating"]["items"]["evidence_selection"]["contributor"] = "co_constructed"
    elif conflict == "fixed_advice":
        row["attempt"]["fixed_advice_adopted_id"] = "L1-A-PRE-ADV2"
    elif conflict == "source":
        row["attempt"]["turns"][0]["source_refs"] = ["L1-A-PRE-ADV1"]
    elif conflict == "rating":
        row["rating"]["items"]["ai_advice_verification"]["evidence_refs"].append("L1-A-PRE-ADV1")
    else:
        row["attempt"]["tool_calls"] = [{"tool_name": "llm"}]
    result = score_attempt(**row)
    assert "no_ai_diagnostic" in result["attribution_summary"]["issues"]
    assert result["mastery_status"] == "insufficient_evidence"


@pytest.mark.parametrize("record,key", [("rating", "protocol_version"), ("attempt", "task_version")])
def test_previous_protocol_records_cannot_silently_certify_current_mastery(record, key):
    row = observation(0)
    row[record][key] = "1.0.0"
    result = score_attempt(**row)
    assert result["mastery_status"] == "insufficient_evidence"
    assert key in result["attribution_summary"]["issues"]


def test_habit_requires_confirmed_history_and_revokes_stale_observations():
    history = [observation(0), observation(1)]
    current = observation(2)
    assert score_attempt(**current, history=history)["habit_inference_allowed"]
    current["attempt"]["repeated_observations_count"] = 999
    assert not score_attempt(**current)["habit_inference_allowed"]
    revised = deepcopy(history[0])
    revised["attempt"]["dispute_state"] = {"has_open_dispute": True}
    assert not score_attempt(**current, history=history + [revised])["habit_inference_allowed"]


def test_replaying_one_of_three_same_session_tasks_does_not_create_a_second_timepoint():
    history = [observation(i) for i in range(3)]
    history[-1]["attempt"]["session_id"] = "ses_0"
    current = observation(2)
    current["rating"]["attempt_id"] = current["attempt"]["attempt_id"] = "att_replay"
    current["attempt"]["turns"][0]["event_id"] = "evt_replay"
    assert not score_attempt(**current, history=history)["habit_inference_allowed"]


@pytest.mark.parametrize("reason", [
    "replay", "same_task", "same_session", "event_collision", "prompted", "unrelated",
    "wrong_learner", "counter_only", "different_behavior", "no_session", "not_delayed",
])
def test_unqualified_habit_history_is_not_counted(reason):
    history = [observation(0), observation(1)]
    current = observation(2)
    previous = history[0]["attempt"]
    turn = previous["turns"][0]
    if reason == "replay":
        history = [history[1]] * 3
    elif reason == "same_task":
        previous["task_id"] = history[0]["rating"]["task_id"] = history[1]["attempt"]["task_id"]
    elif reason == "same_session":
        current["attempt"]["session_id"] = previous["session_id"]
    elif reason == "event_collision":
        turn["event_id"] = "evt_2"
    elif reason == "prompted":
        turn["prompt_condition"] = "scaffolded"
    elif reason == "unrelated":
        previous["turns"].append(dict(turn, turn_id="U2", spontaneous_behaviors=[]))
        history[0]["rating"]["items"]["ai_advice_verification"]["evidence_refs"] = ["U2"]
    elif reason == "wrong_learner":
        previous["learner_id"] = "another_learner"
    elif reason == "counter_only":
        turn.pop("spontaneous_behaviors")
        previous.update(repeated_observations_count=999, spontaneous_behaviors=["checked_baseline_unprompted"])
    elif reason == "different_behavior":
        turn["spontaneous_behaviors"] = ["requested_counterexample"]
    elif reason == "no_session":
        previous.pop("session_id")
    elif reason == "not_delayed":
        current["attempt"]["phase"] = "immediate"
    assert not score_attempt(**current, history=history)["habit_inference_allowed"]
