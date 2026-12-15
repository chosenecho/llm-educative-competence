"""Constructed W5 cases and anonymized form round trips. No human ratings."""

import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.learning.calibration import DIMS, ROLES, calibrate, export_packets, kappa


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_offline_cli():
    raw = subprocess.check_output([sys.executable, str(ROOT / "scripts/m3_calibrate.py")])
    report = json.loads(raw)
    assert report["mode"] == "SIMULATED_ONLY" and not report["human_independence_verified"]
    assert report["constructed_n"] == len(report["records"]) == 20
    assert len(report["disagreements"]) == 6
    assert any(d["flags"] for d in report["disagreements"])
    assert len(report["critical_errors"]) == 5
    for d, exact, n in zip(DIMS, (19, 19, 17, 18), (19, 18, 16, 16)):
        metrics = report["dimensions"][d]
        assert metrics["exact"] == exact / 20
        assert sum(map(sum, metrics["confusion"])) == metrics["observed_n"] == n
        assert metrics["ci95"][0] <= metrics["qwk"] <= metrics["ci95"][1]
        for distribution in metrics["distribution"].values():
            assert sum(c["n"] for c in distribution.values()) == 20
    assert report["dimensions"][DIMS[2]]["status_agreement"] == .95
    assert report["records"][0]["R1"]["total_score"] == 8
    assert report["records"][1]["R1"]["total_score"] == 0
    for row in report["records"]:
        for rating in row.values():
            assert rating["rater_type"] == "ai_precalibration"
            missing = any(d["status"] != "OBSERVED" for d in rating["dimensions"].values())
            assert (rating["total_score"] is None) == missing


def test_kappa():
    assert kappa([]) is None and kappa([(1, 1)] * 8) is None
    assert kappa([(0, 2), (2, 0)]) == -1
    assert kappa([(0, 0), (0, 1), (1, 0), (1, 1)]) == 0
    # observed squared loss = 1, expected squared loss = (8 + 3 + 4)/3
    assert kappa([(0, 0), (1, 2), (2, 2)]) == pytest.approx(0.8)


def test_blind_packet(tmp_path):
    root = tmp_path / "w5"
    export_packets(root)
    with pytest.raises(FileExistsError):
        export_packets(root)
    ids = set()
    for role in ROLES:
        folder = root / role
        assert {p.name for p in folder.iterdir()} == {"packets.json", "ratings.json"}
        packets = read(folder / "packets.json")
        assert len(packets) == 20
        for p in packets:
            assert p.keys() == {"blind_packet_id", "claim", "sources", "turns"}
            assert p["blind_packet_id"] not in ids
            ids.add(p["blind_packet_id"])
            assert {"P1", "P2", "T1.R1", "T1.R2"} <= p["sources"].keys()
            for token in ("L1-", "scoring_key", "validity", "teacher", "arm", "timepoint",
                          "justification", "reference", "participant", "rater", "score", "@"):
                assert token not in json.dumps(p, ensure_ascii=False)
        assert all(f["dimensions"][DIMS[0]]["score"] is None for f in read(folder / "ratings.json"))
    with pytest.raises(ValueError):
        calibrate(root)


@pytest.fixture
def filled(tmp_path):
    root = tmp_path / "w5"
    export_packets(root)
    simulated = calibrate()["records"]
    for role, mapping in read(root / "private.json").items():
        path = root / role / "ratings.json"
        forms = read(path)
        for f in forms:
            record = simulated[mapping[f["blind_packet_id"]]][role]
            for key in ("rated_at", "blinding_verified", "dimensions", "critical_error_flags"):
                f[key] = record[key]
        forms.sort(key=lambda f: mapping[f["blind_packet_id"]], reverse=role == "R2")
        path.write_text(json.dumps(forms), encoding="utf-8")
    return root


def test_import_leaks_and_flag_only_arbitration(filled):
    path = filled / "R1/ratings.json"
    forms = read(path)
    forms[0]["blinding_verified"].update(arm_blinded=False, leak_notes="疑似提及实验条件")
    forms[1]["critical_error_flags"].remove("IGNORED_COUNTEREVIDENCE")
    path.write_text(json.dumps(forms), encoding="utf-8")
    report = calibrate(filled)
    assert report["mode"] == "HUMAN_FORMS_UNVERIFIED"
    assert not report["human_independence_verified"]
    assert report["excluding_leaks"]["dimensions"][DIMS[0]]["n"] == 19
    assert len(report["leak_review"]) == 1
    assert len(report["disagreements"]) == 7
    assert report["disagreements"][0]["flags"] == ["IGNORED_COUNTEREVIDENCE"]
    assert report["disagreements"][0]["dimensions"] == []
    assert read(path) == forms


def test_reject_bad_inputs(filled):
    path = filled / "R1/ratings.json"
    original = read(path)
    for change in (
        lambda a: a.pop(),
        lambda a: a[0].update(blind_packet_id=a[1]["blind_packet_id"]),
        lambda a: a[0].update(rater_type="ai_precalibration"),
        lambda a: a[0]["dimensions"].pop(DIMS[0]),
        lambda a: a[0]["dimensions"][DIMS[0]].update(score=True),
        lambda a: a[0]["dimensions"][DIMS[0]].update(source_refs=["ghost"]),
        lambda a: a[0]["dimensions"][DIMS[0]].update(turn_refs=[]),
        lambda a: a[0]["dimensions"][DIMS[0]].update(justification=" "),
        lambda a: a[0]["blinding_verified"].update(timepoint_blinded=False),
        lambda a: a[4]["dimensions"][DIMS[0]].update(score=0),
        lambda a: a[0].update(critical_error_flags=["UNSUPPORTED_CAUSAL_LEAP"]),
    ):
        forms = deepcopy(original)
        change(forms)
        path.write_text(json.dumps(forms), encoding="utf-8")
        with pytest.raises(ValueError):
            calibrate(filled)
    path.write_text(json.dumps(original), encoding="utf-8")
    (filled / "R1/packets.json").write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="盲包"):
        calibrate(filled)

