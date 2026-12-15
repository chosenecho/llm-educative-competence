"""End-to-end, offline. Production data or a local gateway must not be required."""
import json
import subprocess
import sys
from zipfile import ZipFile

import pytest

from scripts.m3_preflight import ROOT, EVIDENCE, audit, live_evidence, prepare, read, verify_files


def test_offline_review_does_not_unlock_fieldwork_or_impute_any_person():
    summary = audit()
    assert summary["offline_checks"] == "PASS"
    assert summary["files"]["m2"] == 29
    assert summary["gateway_evidence"]["requests"] == 4
    assert summary["ai_blind"]["observed"] == 69
    assert summary["scripted_disagreements"] == 6
    assert summary["synthetic_only"] == dict(submitted_complete=[32, 32], followups=[8, 12],
                                            completeness_met=True, followup_met=False)
    assert summary["human_data"] == dict(raters_verified=0, walkthroughs=0, enrolled=0,
                                        agreement=None, followup_rate=None, effect=None)
    assert summary["human_launch"] == "HOLD"
    proc = subprocess.run([sys.executable, ROOT / "scripts/m3_preflight.py", "--require-human-ready"],
                          capture_output=True, encoding="utf-8")
    assert proc.returncode == 2 and json.loads(proc.stdout) == summary


@pytest.mark.parametrize("field,invalid", [
    ("refs", ["P1"]), ("status", "invalid_response"), ("estimated_cost", "0"),
    ("input_tokens", True), ("mode", "audit_ai"), ("reported_model", "unknown"), ("response_sha256", "bad")
])
def test_summary_must_match_real_acceptance_metadata(field, invalid):
    record = json.loads(read(EVIDENCE / "live.json"))
    record["rows"][0][field] = invalid
    with pytest.raises(ValueError):
        live_evidence(record)


def test_synthetic_endpoint_or_initial_failure_does_not_count_as_gateway_acceptance():
    for filename in ["live-initial-failure.json", "live.json"]:
        record = json.loads(read(EVIDENCE / filename))
        if filename == "live.json":
            record["kind"] = "stub"
        with pytest.raises(ValueError):
            live_evidence(record)


def test_frozen_missing_or_different_file_fails_closed(tmp_path):
    with pytest.raises(ValueError):
        verify_files({"missing": "test"}, tmp_path)
    (tmp_path / "missing").write_text("changed")
    with pytest.raises(ValueError):
        verify_files({"missing": "test"}, tmp_path)


def test_field_kit_separates_raters_and_keeps_mapping_private(tmp_path):
    folder = tmp_path / "kit"
    prepare(folder)
    with pytest.raises(FileExistsError):
        prepare(folder)
    with pytest.raises(ValueError):
        prepare(ROOT / "private-study")
    ids = set()
    for role in ("R1", "R2"):
        with ZipFile(folder / f"{role}.zip") as z:
            assert set(z.namelist()) == {"packets.json", "ratings.json", "instructions.md"}
            packets = json.loads(z.read("packets.json"))
            forms = json.loads(z.read("ratings.json"))
            assert len(packets) == len(forms) == 20
            for packet, form in zip(packets, forms):
                key = packet["blind_packet_id"]
                assert key not in ids and form["blind_packet_id"] == key
                ids.add(key)
                assert all(x["score"] is None and x["status"] is None for x in form["dimensions"].values())
                assert packet.keys() == {"blind_packet_id", "claim", "sources", "turns"}
                assert "scoring_key" not in str(packet)
            assert "TECH_LOST" in z.read("instructions.md").decode()
    assert len(read(folder / "walkthrough.csv").splitlines()) == 1
    assert len(read(folder / "adjudication.csv").splitlines()) == 1
