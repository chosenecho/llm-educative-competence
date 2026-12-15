"""M3 synthetic workflow checks, without live learners, providers or ratings."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.learning.pilot import ARMS, DAY, LESSON, Pilot
from src.learning.rotation import resolve_advice

PII = "private@example.invalid"


def pre(p, key="new", score=4):
    pid = p.enroll(key, consent=True)
    p.act(pid, "pre", "open", 1, phase="pre", ack=True)
    p.act(pid, "end", "submit", 2, score=score, choice="建议 A", answer=PII)
    return pid


def test_consent_and_disclosure():
    p = Pilot()
    for invalid in (False, 1, "yes"):
        with pytest.raises(ValueError):
            p.enroll("a", consent=invalid)
    assert not p.events
    pid = p.enroll("a", consent=True)
    assert pid == p.enroll("a", consent=True)
    for kwargs in (dict(phase="pre", ack=1), dict(phase="immediate", ack=True),
                   dict(phase="pre", ack=True, name=PII)):
        with pytest.raises(ValueError):
            p.act(pid, "first", "open", 1, **kwargs)
    assert len(p.events) == 1


def test_balanced_rotation_and_independent_stratification():
    p = Pilot()
    assert p.schedule == Pilot().schedule != Pilot(43).schedule
    assert len(set(p.schedule[:12])) == len(set(p.schedule[12:])) == 12
    assignments = {"low": [], "high": []}
    for i in range(24):
        pre(p, str(i), 4 + i % 2)
        event = p.events[-1]
        assert event["stratum"] == ("high" if i % 2 else "low")
        assignments[event["stratum"]].append(event["arm"])
        audit = p.events[-2]["audit"]
        assert audit["cohort_id"] == p.schedule[i]
        candidate = resolve_advice(p._bank, audit, event["choice"])
        assert event["validity"] == candidate["scoring_key"]["validity_label"]
    for arms in assignments.values():
        for i in range(0, 12, 2):
            assert set(arms[i:i + 2]) == set(ARMS)
    with pytest.raises(ValueError):
        p.enroll("too many", consent=True)


def test_choice_switch_and_isolation():
    p = Pilot()
    for key in ("a", "b"):
        pid = pre(p, key)
        original = p.events[-1]["arm"]
        initial = p.act(pid, "first", "initial", 3)
        assert initial["offered"] == (original == "proactive") == ("prompt" in initial)
        if initial["offered"]:
            p.act(pid, "refuse", "decide", 4, accept=False)
        with pytest.raises(ValueError):
            p.act(pid, "again", "decide", 5, accept=True)
        new = next(a for a in ARMS if a != original)
        p.act(pid, "switch", "switch", 6, arm=new)
        p.act(pid, "back", "switch", 7, arm=original)
        assert "prompt" not in p.act(pid, "first", "initial", 8)
        with pytest.raises(ValueError):
            p.act(pid, "repeat", "initial", 8)
        reply = p.act(pid, "help", "help", 9, mode="guided_hints", message=PII)
        assert reply["source"] == "replay"
        result = p.act(pid, "imm", "open", 10, phase="immediate", ack=True)
        assert set(result) == {"session_id", "view"}
        assert set(result["view"]) == {"stimulus", "learner_prompt", "fixed_ai_advice_pool"}
        content = json.dumps(result, ensure_ascii=False)
        for forbidden in (LESSON["title"], PII, "scoring_key", "advice_id", "prompt_condition"):
            assert forbidden not in content
        assert p.act(pid, "help", "help", 10, mode="guided_hints", message=PII) == {"replayed": True}
        with pytest.raises(ValueError):
            p.act(pid, "leak", "help", 11, mode="direct_analysis", message="test")
        p.act(pid, "change", "switch", 11, arm=new)
        assert "feedback" in p.act(pid, "skip", "skip", 12)
        events = [e for e in p.events if e["pid"] == pid]
        assert events[2]["arm"] == original and events[-1]["score"] is None
        assert len({e["session_id"] for e in events if e["action"] == "open"}) == 2
        assert PII not in json.dumps(p.events)


@pytest.mark.parametrize("action", ["withdraw", "delete", "lost", "skip", "submit"])
def test_endings_and_privacy(action):
    p = Pilot()
    pid = p.enroll(PII, consent=True)
    p.act(pid, "pre", "open", 0, phase="pre", ack=True)
    data = {"choice": "", "answer": PII, "score": 0} if action == "submit" else {}
    result = p.act(pid, "end", action, 1, **data)
    assert all(f"建议 {label} ·" in result["feedback"] for label in "ABC")
    assert PII not in json.dumps(p.events)
    if action != "delete":
        assert p.events[-1]["debrief_delivered"]
        assert p.act(pid, "end", action, 2, **data) == result
        assert len(p.events) == 3
        if action != "submit":
            assert p.events[-1]["score"] is None
            with pytest.raises(ValueError):
                p.act(pid, "initial", "initial", 3)
        p.act(pid, "erase", "delete", 4)
    assert not p.events and pid not in p._people
    assert p.act(pid, "erase", "delete", 5)["deleted"]
    with pytest.raises(ValueError):
        p.enroll(PII, consent=True)
    with pytest.raises(ValueError):
        p.act(pid, "pre", "open", 0, phase="pre", ack=True)


def test_budget_and_retry():
    p = Pilot(per_person_cents=3, total_cents=5)
    a, b = pre(p), pre(p, "other")
    for n in (False, -1, 0.1, 4):
        with pytest.raises(ValueError):
            p.act(a, "bill", "charge", 3, cents=n)
    assert p.act(a, "bill", "charge", 3, cents=3) == p.act(a, "bill", "charge", 4, cents=3)
    with pytest.raises(ValueError):
        p.act(a, "bill", "charge", 5, cents=1)
    with pytest.raises(ValueError):
        p.act(a, "extra", "charge", 5, cents=1)
    assert sum(e.get("cents", 0) for e in p.events) == 3
    p.act(a, "erase", "delete", 5)
    with pytest.raises(ValueError):
        p.act(b, "bill", "charge", 6, cents=3)
    assert p.act(b, "bill", "charge", 6, cents=2)["spent"] == 2


@pytest.mark.parametrize("delay", [6 * DAY - 1, 6 * DAY, 8 * DAY, 8 * DAY + 1])
def test_followup_window(delay):
    p = Pilot()
    pid = pre(p)
    result = p.act(pid, "first", "initial", 3)
    if result["offered"]:
        p.act(pid, "accept", "decide", 4, accept=True)
    p.act(pid, "imm", "open", 5, phase="immediate", ack=True)
    p.act(pid, "i", "submit", 10, score=5, choice="", answer="test")
    at = 10 + delay
    if delay not in (6 * DAY, 8 * DAY):
        with pytest.raises(ValueError):
            p.act(pid, "d", "open", at, phase="delayed_7d", ack=True)
        return
    p.act(pid, "d", "open", at, phase="delayed_7d", ack=True)
    with pytest.raises(ValueError):
        p.act(pid, "late", "submit", 11 + 8 * DAY, score=5, choice="", answer="test")
    p.act(pid, "ok", "submit", at, score=5, choice="", answer="test")
    assert len({e["task_id"] for e in p.events if e["action"] == "open"}) == 3
