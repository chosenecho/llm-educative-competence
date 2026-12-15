"""Exercise M2 practice without a model, chat history, or external data."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from src.learning import assessment as api
from src.learning import load_json, prepare_fixed_advice, resolve_advice


BANK = load_json(Path(__file__).resolve().parents[1] / "data/learning_v1/tasks_v1.json")
START = "2026-12-14T01:23:00Z"
END = "2026-12-14T01:25:20+00:00"


@pytest.fixture
def opened():
    return api.start("L1-C-PRE", "attempt-1", START)


def test_all_practice_views_and_debriefs_follow_the_actual_m1_mapping():
    tasks = {t["task_id"]: t for t in BANK["tasks"]}
    catalog = api.catalog()
    assert catalog[0]["id"] != "L1-A-PRE"
    assert len(catalog) == 12 and {t["id"] for t in catalog} == tasks.keys()
    for entry in catalog:
        assert set(entry) == {"id", "title", "minutes"}
        task = tasks[entry["id"]]
        attempt = api.start(entry["id"], "practice-1", START)
        audit = attempt["audit"]
        view, expected = prepare_fixed_advice(BANK, audit["cohort_id"], audit["phase"])
        sent = api.public(attempt)
        assert sent["view"] == view and audit == expected
        assert sent["session_purpose"] == "assessment" and sent["phase"] == "practice"
        assert sent["status"] == "open" and "feedback" not in sent
        packet = json.dumps(sent, ensure_ascii=False)
        assert task["debrief_and_correction"]["truth_summary"] not in packet
        for hidden in ("scoring_key", "advice_id", "ADV1", "ADV2", "ADV3", "pitfall_type",
                       "audit", "rubric_anchors", "debrief_and_correction", "expected_core_point"):
            assert hidden not in packet
        for label in audit["display_to_advice_id"]:
            chosen = resolve_advice(BANK, audit, label)
            record = api.finish(attempt, label, "我只做了选择，没有独立核验。", END)
            assert record["fixed_advice_adopted_id"] == chosen["advice_id"]
            assert record["total_score"] is None and record["contributor"] == "unknown"
            assert record["t_post_observed"] is None and "mastery_status" not in record
            out = api.public(record)
            assert out["elapsed_seconds"] == 140 and out["status"] == "submitted"
            corrections = task["debrief_and_correction"]
            assert corrections["truth_summary"] in out["feedback"]
            assert label + " · " + corrections["advice_corrections"][chosen["advice_id"]] in out["feedback"]
            assert "audit" not in out and chosen["advice_id"] not in json.dumps(out)
            assert api.validate(json.loads(json.dumps(record))) is None


def test_repetition_varies_advice_but_same_delivery_is_stable(opened):
    assert opened == api.start("L1-C-PRE", "attempt-1", START)
    orders = {
        tuple(api.start("L1-C-PRE", f"id-{i}", START)["audit"]["display_to_advice_id"].values())
        for i in range(24)
    }
    assert len(orders) == 3
    payload = api.public(opened)
    payload["view"]["stimulus"]["paragraphs"][0]["text"] = "poison"
    assert "poison" not in json.dumps(api.public(opened))


def test_explicit_material_references_only_and_no_claim_of_mastery(opened):
    answer = "看P2和 T1.R2，新口径排除了争议工单。重复 P2、L1-C-PRE:P1。不引用 P30、T1.R999、L1-B-IMM:T1.R1。"
    submitted = api.finish(opened, "", answer, END)
    assert submitted["refs"] == ["L1-C-PRE:P2", "L1-C-PRE:T1.R2", "L1-C-PRE:P1"]
    assert submitted["fixed_advice_adopted_id"] == "none"
    assert submitted["answer"] == answer
    assert api.finish(submitted, "", answer, "2026-12-15T00:00:00Z") == submitted
    assert opened["status"] == "open"
    with pytest.raises(ValueError):
        api.finish(submitted, "建议 A", answer, END)
    with pytest.raises(ValueError):
        api.finish(submitted, "", "", END, skip=True)


def test_skipping_discards_draft_preserves_null_and_still_debriefs(opened):
    skipped = api.finish(opened, "建议 A", "private draft", END, skip=True)
    assert api.finish(skipped, "", "", END, skip=True) == skipped
    assert "private draft" not in json.dumps(skipped)
    assert skipped["status"] == "skipped" and skipped["observation_status"] == "SKIPPED_BY_LEARNER"
    for key in ("choice", "answer", "fixed_advice_adopted_id", "total_score", "t_post_observed"):
        assert skipped[key] is None
    assert api.public(skipped)["feedback"]
    with pytest.raises(ValueError):
        api.finish(skipped, "建议 B", "重新答题", END)


def test_false_alarm_debrief_compares_correct_denominators():
    record = api.finish(api.start("L1-B-IMM", "base-rate", START), "", "", END, skip=True)
    feedback = api.public(record)["feedback"]
    assert "534" in feedback and "93.3%" in feedback and "498/9960" in feedback and "5%" in feedback
    assert "误封超过 93% 的正常用户" not in feedback


def test_seasonal_change_is_not_a_causal_upper_bound():
    record = api.finish(api.start("L1-B-DEL", "seasonal", START), "", "缺少对照", END)
    feedback = api.public(record)["feedback"]
    assert "相差 2 个百分点" in feedback and "无法确定补贴的净效果及其上限" in feedback
    assert "最多约 2 个百分点" not in feedback


@pytest.mark.parametrize("key,value", [
    ("answer", "patched"), ("id", "new-id"), ("task_id", "L1-H-PRE"), ("elapsed_seconds", -1),
    ("refs", ["L1-B-IMM:P1"]), ("protocol_version", "1.0.0"), ("audit", {}),
    ("extra_teacher_history", "leak"), ("total_score", 8), ("status", "open"),
    ("context_isolated", False), ("context_isolated", 1), ("checksum", None),
])
def test_invalid_import_cannot_resume_or_leak(opened, key, value):
    record = deepcopy(api.finish(opened, "建议 B", "T1.R1", END))
    record[key] = value
    for action in (api.validate, api.public):
        with pytest.raises(ValueError):
            action(record)


@pytest.mark.parametrize("choice,answer,when", [
    ("L1-C-PRE-ADV2", "reason", END), ("建议 D", "reason", END), ("建议 A", "", END),
    ("建议 A", "   ", END), ("", "a" * 8001, END), ("", "reason", "2026-12-13T00:00:00Z"),
])
def test_invalid_submission_is_not_a_skip(opened, choice, answer, when):
    with pytest.raises(ValueError):
        api.finish(opened, choice, answer, when)
    assert api.public(opened)["status"] == "open"


def test_no_private_holdout_or_invalid_utc():
    for args in [("L1-H-PRE", "id", START), ("L1-C-PRE", "", START),
                 ("L1-C-PRE", "id", "2026-12-14T01:23:00")]:
        with pytest.raises(ValueError):
            api.start(*args)
