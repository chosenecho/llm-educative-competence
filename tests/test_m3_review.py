from pathlib import Path
import json

import pytest

from scripts.m3_blind_review import review
from src.learning.calibration import calibrate, DIMS, ROLES
from src.learning.pilot_report import rehearse, analyze

ROOT = Path(__file__).resolve().parents[1]


def test_separate_ai_readings_are_not_the_rater_fixture_or_human_ratings():
    result = review()
    assert result["mode"] == "AI_BLIND_PRECALIBRATION"
    assert not result["human_independence_verified"]
    assert len(result["records"]) == 20
    assert not result["disagreements"]
    for d, count in zip(DIMS, (19, 18, 16, 16)):
        assert result["dimensions"][d]["observed_n"] == count
        assert result["dimensions"][d]["exact"] == 1
    for row in result["records"]:
        a, b = row.values()
        assert a["blind_packet_id"] != b["blind_packet_id"]
        assert a["dimensions"] != b["dimensions"]
        assert a["rater_type"] == b["rater_type"] == "ai_precalibration"
        assert a["rated_at"] is b["rated_at"] is None
    assert calibrate()["disagreements"]


@pytest.mark.parametrize("broken", ["duplicate", "empty", "source", "status"])
def test_malformed_agent_output_rejected(tmp_path, broken):
    paths = {r: ROOT / f"data/m3_calibration_{r}.json" for r in ROLES}
    ratings = json.loads(paths["R2"].read_text(encoding="utf8"))
    if broken == "duplicate":
        ratings[1] = ratings[0]
    elif broken == "empty":
        ratings[0]["items"].pop()
    elif broken == "source":
        ratings[1]["items"][0][2] = ["T100.R1"]
    else:
        ratings[0]["items"][0][0] = True
    paths["R2"] = tmp_path / "ratings.json"
    paths["R2"].write_text(json.dumps(ratings), encoding="utf8")
    with pytest.raises(ValueError):
        calibrate(ROOT / "docs/m3/evidence/review", ai_reviews=paths)


@pytest.mark.parametrize("action,field,bad", [
    ("enroll", "consent", False), ("switch", "from_arm", "forged"),
    ("skip", "debrief_delivered", False), ("lost", "score", 0),
    ("charge", "cents", -10), ("submit", "stratum", "incorrect"),
    ("help", "action", "unknown"), ("initial", "offered", True),
])
def test_bad_replay_cannot_pass_preflight(action, field, bad):
    events = rehearse()
    next(e for e in events if e["action"] == action)[field] = bad
    with pytest.raises(ValueError):
        analyze(events)
