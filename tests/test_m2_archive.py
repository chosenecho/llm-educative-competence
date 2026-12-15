"""Archive replay, correction and deletion using the actual M1 development material."""

import json
import sys
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.learning import archive, assessment  # noqa: E402
from src.learning.tutor import sample_material  # noqa: E402


def _cap(view, concept="selection_bias"):
    return next(c for c in view["capabilities"] if c["concept"] == concept)


def _event(session, text, contributor="learner", kind="message", refs=None, **extra):
    stamp = datetime.fromisoformat(session["created_at"]) + timedelta(seconds=len(session["events"]) + 1)
    row = {
        "id": uuid4().hex, "kind": kind, "mode": session["mode"], "time": stamp.isoformat(),
        "contributor": contributor, "text": text, "refs": refs or [], **extra,
    }
    session["events"].append(row)
    return row


def _lesson():
    return {
        "id": uuid4().hex, "goal": "判断通过率差异", "minutes": 15,
        "mode": "guided_hints", "created_at": datetime.now(timezone.utc).isoformat(),
        "material": sample_material(), "events": [], "assessments": [],
    }


def test_demo_correction_changes_basis_and_survives_second_session_and_round_trip():
    first = archive.demo("correction")
    before = archive.derive([first], {})
    assert first["material"] == sample_material()
    assert _cap(before)["status"] == "demonstrated_assisted"
    advanced = before["recommendation"]
    assert advanced["action"] == "assessment"
    eid = advanced["evidence_ids"][0]
    assert eid in _cap(before)["evidence_ids"]
    assert advanced["id"] in archive.decision_ids(first)
    changed = archive.correct(first, eid, "ai")
    assert first["events"][0]["contributor"] == "learner"
    assert archive.correct(changed, eid, "ai") == changed
    assert advanced["id"] not in archive.decision_ids(changed)
    after = archive.derive([changed, _lesson()], {advanced["id"]: "accepted"})
    assert _cap(after)["status"] == "insufficient_evidence"
    assert _cap(after)["evidence_ids"] == []
    assert _cap(after)["conflicting_evidence_ids"] == [eid]
    assert after["evidence"][0]["contributor"] == "ai"
    assert after["evidence"][0]["original_contributor"] == "learner"
    assert after["recommendation"]["action"] == "continue"
    assert after["recommendation"]["decision"] == "pending"
    assert after["recommendation"]["id"] != advanced["id"]
    restored = json.loads(json.dumps(changed))
    assert archive.derive([restored], {}) == after
    assert not archive.derive([], {})["recommendation"]
    for reverted in ("learner", "unknown", "co_constructed"):
        correction = archive.correct(restored, eid, reverted)
        assert _cap(archive.derive([correction], {}))["status"] == "insufficient_evidence"


def test_demo_is_never_applied_to_unrelated_personal_material_or_conversation():
    with pytest.raises(ValueError):
        archive.demo("not-a-demo")
    session = archive.demo("correction")
    session["events"][0]["text"] = "我找到了样本偏差，再加上备考史的差别。"
    assert _cap(archive.derive([session], {}))["status"] == "insufficient_evidence"
    altered = archive.demo("correction")
    altered["material"]["title"] = "我的分析"
    assert _cap(archive.derive([altered], {}))["status"] == "insufficient_evidence"


def test_answer_seeker_and_copied_ai_text_do_not_generate_personal_credit():
    session = archive.demo("answer")
    first = archive.derive([session], {})
    assert all(cap["status"] == "unknown" for cap in first["capabilities"])
    last = _event(session, first["evidence"][-1]["text"])
    after = archive.derive([session], {})
    assert after["evidence"][-1]["contributor"] == "unknown"
    assert after["recommendation"] == first["recommendation"]
    assert all(last["id"] not in cap["evidence_ids"] for cap in after["capabilities"])
    eid = session["events"][1]["id"]
    edited = archive.correct(session, eid, "learner")
    assert all(not c["evidence_ids"] for c in archive.derive([edited], {})["capabilities"])


@pytest.mark.parametrize("decision", ["declined", "skipped"])
def test_decline_survives_idle_chat_reopening_and_deletion_of_unrelated_lesson(decision):
    session = archive.demo("answer")
    rec = archive.derive([session], {})["recommendation"]
    choices = {rec["id"]: decision}
    unrelated = _lesson()
    _event(unrelated, "怎么检查通过率？")
    _event(unrelated, "看一下通过率的分母。", "ai")
    _event(unrelated, "继续", "learner", kind="decision")
    assert not archive.derive([session, unrelated], choices)["recommendation"]
    assert archive.decision_ids(session).isdisjoint(archive.decision_ids(unrelated))
    assert not archive.derive([session], choices)["recommendation"]
    _event(unrelated, "两组报名门槛不同，可能有样本偏差。", refs=["P1"])
    proposal = archive.derive([session, unrelated], choices)["recommendation"]
    assert proposal["id"] != rec["id"]
    assert proposal["id"] in archive.decision_ids(unrelated)
    choices[proposal["id"]] = "accepted"
    assert archive.derive([unrelated], choices)["recommendation"]["decision"] == "accepted"


def test_prompt_conditions_coexist_and_are_not_upgraded_to_verified_habits():
    session = _lesson()
    first = _event(session, "首先要检查样本偏差。", refs=["P1"])
    _event(session, "看看两组的报名门槛。", "ai")
    later = _event(session, "自愿报名会造成选择偏差。", refs=["T1.R1", "unknown"])
    original = deepcopy(session)
    view = archive.derive([session], {})
    assert session == original
    assert _cap(view)["counts"] == {"unprompted": 1, "scaffolded": 1}
    assert _cap(view)["evidence_ids"] == [first["id"], later["id"]]
    assert _cap(view)["prerequisites"] == ["group_difference"]
    assert _cap(view)["last_verified_at"] is None
    assert not _cap(view)["habit_claim_eligible"]
    assert view["evidence"][-1]["refs"] == ["T1.R1"]
    assert view["evidence"][-1]["task_version"] == session["material"]["version"]
    session["events"].append(deepcopy(later))
    assert archive.derive([session], {}) == view
    with pytest.raises(ValueError):
        archive.correct(session, later["id"], "ai")


def test_decisions_tools_and_anonymous_records_cannot_assign_personal_credit():
    session = _lesson()
    failed = _event(session, "2 / 0 计算失败", "unknown", "calculation", success=False)
    _event(session, "更改学习目标", kind="decision")
    _event(session, "存在样本偏差。", "unknown")
    view = archive.derive([session], {})
    assert all(cap["status"] == "unknown" for cap in view["capabilities"])
    assert not view["evidence"][0]["can_correct"]
    assert "失败" in view["evidence"][0]["condition_label"]
    assert not view["recommendation"]
    for eid, attribution in ((failed["id"], "learner"), ("missing", "ai"),
                             (session["events"][-1]["id"], "verified")):
        with pytest.raises(ValueError):
            archive.correct(session, eid, attribution)


def test_custom_material_gets_a_verification_invitation_without_an_invented_topic():
    lesson = _lesson()
    _event(lesson, "帮我分析游客数量。")
    _event(lesson, "本月新增游客 12 人。", "ai", task_id="other", task_version="foreign")
    result = archive.derive([lesson], {})
    assert result["recommendation"]["action"] == "continue"
    assert all(c["status"] == "unknown" for c in result["capabilities"])
    assert result["evidence"][-1]["task_id"] == lesson["id"]
    assert result["evidence"][-1]["task_version"] == lesson["material"]["version"]


def test_assessment_uses_only_public_observations_and_is_not_automatically_scored():
    session = _lesson()
    start = assessment.start("L1-B-IMM", uuid4().hex, "2026-12-14T10:00:00Z")
    session["assessments"] = [start]
    assert not archive.derive([session], {})["evidence"]
    end = "2026-12-14T10:02:00Z"
    session["assessments"] = [assessment.finish(start, "", "", end, skip=True)]
    assert not archive.derive([session], {})["recommendation"]
    submission = assessment.finish(start, "建议 B", "T1.R1 没有给出足够依据。", end)
    session["assessments"] = [submission]
    view = archive.derive([session], {})
    record, = view["evidence"]
    assert record["id"] == submission["id"]
    assert record["text"] == submission["answer"]
    assert record["contributor"] == "unknown"
    assert record["refs"] == ["L1-B-IMM:T1.R1"]
    assert record["tool_condition"] == "ai_fixed_advice"
    assert not record["can_correct"]
    assert view["recommendation"]["action"] == "continue"
    assert all(not cap["evidence_ids"] for cap in view["capabilities"])
    assert "display_to_advice_id" not in json.dumps(view)
    assert submission["fixed_advice_adopted_id"] not in json.dumps(view)
    with pytest.raises(ValueError):
        archive.correct(session, record["id"], "learner")
