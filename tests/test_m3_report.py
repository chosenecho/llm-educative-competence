"""Synthetic W7 evidence chain and frozen reporting rules."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from src.learning.pilot_report import ARMS, BLIND, analyze, contrast, rehearse, render

ROOT = Path(__file__).resolve().parents[1]


def test_rehearsal_flow_with_switches_and_different_missing_reasons():
    events = rehearse()
    report = analyze(events)
    control, active = (report["groups"][arm] for arm in ARMS)
    assert control["flow"] == dict(submitted=4, absent=1, withdraw=1)
    assert active["flow"] == dict(submitted=4, lost=1, skip=1)
    assert (control["offered"], active["offered"], active["accepted"]) == (0, 6, 5)
    assert (control["cents"], active["cents"]) == (47, 43)
    assert control["switches"] == active["switches"] == 1
    assert control["errors"][BLIND] == 1
    assert control["errors"]["UNVERIFIED_FLAWED_AI_ACCEPTANCE"] == 2
    assert report["difference"] == 0.75
    assert report["interval"] == [-2.25, 4.0]
    index = {e["event_id"]: e for e in events}
    assert len(index) == sum(len(ids) for p in report["people"] for ids in p["refs"].values())
    for p in report["people"]:
        for action, ids in p["refs"].items():
            for ref in ids:
                assert (index[ref]["pid"], index[ref]["action"]) == (p["pid"], action)
        assert p["pid"] in report["groups"][p["arm"]]["pids"]
        if p["switches"]:
            assert p["arm"] != p["switches"][-1]
        if p["status"] != "submitted":
            assert p["change"] is None and p["totals"]["delayed_7d"] is None


def test_missing_item_does_not_drop_submission_or_impute_predicted_transfer():
    events = rehearse()
    rating = next(e for e in events if e["action"] == "rating" and e["at"] > 1000)
    rating["rubric_scores"]["evidence_selection"] = None
    rating["t_post_predicted"] = 1
    result = analyze(events)
    assert result["people"][0]["change"] is None
    group = result["groups"]["on_request"]
    assert (group["complete"], group["submitted"], group["flow"]["submitted"]) == (15, 16, 4)
    assert len(group["changes"]) == 3


@pytest.mark.parametrize("action,field,value", [
    ("enroll", "synthetic", False),
    ("rating", "source", "orphan"),
    ("rating", "tool_condition", "no_ai_diagnostic"),
    ("open", "context_isolated", False),
    ("submit", "validity", "forged"),
    ("submit", "score", 0),
])
def test_replay_rejects_broken_links(action, field, value):
    events = rehearse()
    next(e for e in events if e["action"] == action)[field] = value
    with pytest.raises(ValueError):
        analyze(events)


def test_duplicate_or_late_submission_fails_closed():
    events = rehearse()
    with pytest.raises(ValueError):
        analyze(events + [events[-1]])
    next(e for e in events if e["action"] == "submit" and e["phase"] == "delayed_7d")["at"] += 86400
    with pytest.raises(ValueError):
        analyze(events)


def test_interval_requires_two_pairs_per_arm():
    assert contrast([], [1, 2]) == (None, None)
    assert contrast([0], [1, 2]) == (1.5, None)
    assert contrast([0, 0], [1, 1]) == (1, [1, 1])


def test_cli_round_trip_matches_checked_in_report(tmp_path):
    def cli(*args):
        return subprocess.check_output([sys.executable, ROOT / "scripts/m3_rehearse.py", *args],
                                       cwd=tmp_path, encoding="utf-8")

    path = tmp_path / "replay.json"
    path.write_text(cli("--events"), encoding="utf-8")
    replay = cli("--replay", path)
    assert replay == cli() == (ROOT / "docs/m3/report.md").read_text(encoding="utf-8")
    metrics = json.loads(cli("--replay", path, "--json"))
    assert metrics == analyze(json.loads(path.read_text(encoding="utf-8")))
    assert replay == render(metrics) + "\n"
