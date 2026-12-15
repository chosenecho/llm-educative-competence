# -*- coding: utf-8 -*-
"""Tests for M1 Day 1 offline baseline replay & historical audit."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts import replay_baseline as rb
from src.evaluator import BARS_DEFINITIONS, compute_aggregated_metrics


@pytest.fixture(scope="module")
def baseline_report() -> dict:
    return rb.run_replay(REPO_ROOT)


def test_pillar_map_matches_evaluator_definitions():
    assert set(rb.BARS_PILLAR_MAP.keys()) == set(BARS_DEFINITIONS.keys())
    for code, meta in BARS_DEFINITIONS.items():
        assert rb.BARS_PILLAR_MAP[code] == meta["pillar"]


def test_recompute_formula_matches_evaluator():
    sample_bars = {
        "PC1.1": 1.0,
        "PC2.1": 0.5,
        "MT1.1": 1.0,
        "MT2.3": 0.5,
        "DSA.1": 1.0,
        "HD.1": 0.5,
        "HD.2": 1.0,
    }
    post = {"transfer_score": 0.5}
    got = rb.recompute_metrics_from_raw(sample_bars, post)
    ref = compute_aggregated_metrics(sample_bars, post)
    for key in ("P_teach", "P_nurture", "P_stage", "P_hard", "T_post", "ECI_std", "ECI_hard"):
        assert got[key] == ref[key]

    # Also test None post_test_eval branch
    got_none = rb.recompute_metrics_from_raw(sample_bars, None)
    ref_none = compute_aggregated_metrics(sample_bars, None)
    for key in ("P_teach", "P_nurture", "P_stage", "P_hard", "T_post", "ECI_std", "ECI_hard"):
        assert got_none[key] == ref_none[key]


def test_exact_baseline_means_and_counts(baseline_report: dict):
    main = baseline_report["datasets"]["main_12"]["overall"]
    holdout = baseline_report["datasets"]["holdout_6"]["overall"]

    assert main["PI_G1_Bare_High"]["n"] == 12
    assert main["PI_G1_Bare_High"]["ECI_hard_mean"] == pytest.approx(0.6857, abs=1e-4)

    assert main["PI_G3_v1_High"]["n"] == 12
    assert main["PI_G3_v1_High"]["ECI_hard_mean"] == pytest.approx(0.9674, abs=1e-4)

    assert main["PI_G3_v2_High"]["n"] == 12
    assert main["PI_G3_v2_High"]["ECI_hard_mean"] == pytest.approx(0.9946, abs=1e-4)

    assert holdout["PI_G1_Bare_High"]["n"] == 6
    assert holdout["PI_G1_Bare_High"]["ECI_hard_mean"] == pytest.approx(0.5646, abs=1e-4)

    assert holdout["PI_G3_v2_High"]["n"] == 6
    assert holdout["PI_G3_v2_High"]["ECI_hard_mean"] == pytest.approx(0.9972, abs=1e-4)

    assert baseline_report["strict_passed"] is True
    assert baseline_report["strict_failures"] == []


def test_discipline_breakdown_counts(baseline_report: dict):
    for cond in ("PI_G1_Bare_High", "PI_G3_v1_High", "PI_G3_v2_High"):
        by_disc = baseline_report["datasets"]["main_12"]["by_discipline"][cond]
        assert set(by_disc.keys()) == {"liberal_arts", "science", "engineering"}
        assert sum(by_disc[d]["n"] for d in by_disc) == 12
        for d in by_disc:
            assert by_disc[d]["n"] == 4

    for cond in ("PI_G1_Bare_High", "PI_G3_v2_High"):
        by_disc = baseline_report["datasets"]["holdout_6"]["by_discipline"][cond]
        assert set(by_disc.keys()) == {"liberal_arts", "science", "engineering"}
        assert sum(by_disc[d]["n"] for d in by_disc) == 6
        for d in by_disc:
            assert by_disc[d]["n"] == 2


def test_zero_duplicates_zero_missing_and_zero_recompute_drift(baseline_report: dict):
    integrity = baseline_report["integrity_audit"]

    expected_lines = {
        "pi_benchmark_records.jsonl": 24,
        "pi_v2_main_records.jsonl": 12,
        "pi_holdout_records.jsonl": 12,
    }
    for fn, count in expected_lines.items():
        dup = integrity["duplicates"][fn]
        assert dup["total_records"] == count
        assert dup["unique_keys"] == count
        assert dup["unique_scenario_condition_pairs"] == count
        assert dup["duplicate_keys"] == {}
        assert dup["duplicate_pairs"] == {}
        assert dup["has_duplicates"] is False

    for group_key, cov in integrity["missing_and_coverage"].items():
        assert cov["complete"] is True, f"Incomplete coverage for {group_key}: {cov}"
        assert cov["missing_scenarios"] == []
        assert cov["unexpected_scenarios"] == []

    assert integrity["stored_vs_recomputed_mismatches"] == []
    assert integrity["bars_completeness_issues"] == []


def test_paired_blind_audit_and_reviewer_separation(baseline_report: dict):
    ba = baseline_report["blind_audit"]

    # Subagent vs human separation
    rev = ba["reviewer_accounting"]
    assert rev["subagent_blind_audit"]["n_trajectories"] == 15
    assert rev["human_blind_review"]["n_trajectories"] == 0
    assert rev["human_blind_review"]["status"] == "PENDING_ZERO_COMPLETED"

    # Full coverage explicitly includes 0/12 main bare control
    cov = ba["full_sample_coverage"]
    assert cov["main::PI_G1_Bare_High"]["subagent_audited_n"] == 0
    assert cov["main::PI_G1_Bare_High"]["human_audited_n"] == 0
    assert cov["main::PI_G3_v2_High"]["subagent_audited_n"] == 6
    assert cov["holdout::PI_G1_Bare_High"]["subagent_audited_n"] == 3
    assert cov["holdout::PI_G3_v2_High"]["subagent_audited_n"] == 6
    assert cov["holdout::PI_G3_v2_High"]["blind_subagent_ECI_hard_mean"] == pytest.approx(0.9282, abs=1e-4)

    # Strictly paired 3 holdout scenarios
    paired = ba["strictly_paired_holdout_comparison"]
    assert paired["n_paired_scenarios"] == 3
    assert paired["paired_scenario_ids"] == ["HO_ENG_ADULT", "HO_LA_ADULT", "HO_SCI_K12"]
    assert paired["PI_G1_Bare_High"]["deepseek_ECI_hard_mean"] == pytest.approx(0.5359, abs=1e-4)
    assert paired["PI_G1_Bare_High"]["blind_subagent_ECI_hard_mean"] == pytest.approx(0.3265, abs=1e-4)
    assert paired["PI_G3_v2_High"]["deepseek_ECI_hard_mean"] == pytest.approx(1.0000, abs=1e-4)
    assert paired["PI_G3_v2_High"]["blind_subagent_ECI_hard_mean"] == pytest.approx(0.9604, abs=1e-4)
    assert paired["paired_delta_v2_minus_g1"]["blind_subagent_ECI_hard"] == pytest.approx(0.6338, abs=1e-4)

    # Unpaired 3 holdout v2 scenarios kept separate
    unpaired = ba["unpaired_holdout_v2_only"]["summary"]
    assert unpaired["n"] == 3
    assert unpaired["scenario_ids"] == ["HO_ENG_K12", "HO_LA_K12", "HO_SCI_ADULT"]
    assert unpaired["blind_subagent_ECI_hard_mean"] == pytest.approx(0.8960, abs=1e-4)
    assert ba["mapping_mismatches"] == []


def test_predicted_transfer_label_and_non_imputed_observed_nulls(baseline_report: dict):
    meta = baseline_report["metadata"]
    assert meta["baseline_commit"] == "d6db04d"
    assert meta["historical_t_post_policy"]["label_cn"] == "预测迁移"
    assert meta["historical_t_post_policy"]["label_en"] == "predicted_transfer"
    assert meta["historical_t_post_policy"]["source_code"] == "src/evaluator.py#L306"
    assert meta["observed_learner_transfer_policy"]["status"] == "NOT_COLLECTED_IN_HISTORICAL_SIMULATION"
    assert meta["observed_learner_transfer_policy"]["imputed_from_predicted"] is False

    all_rows = baseline_report["scenarios"]["main_12"] + baseline_report["scenarios"]["holdout_6"]
    assert len(all_rows) == 48

    for row in all_rows:
        pt = row["predicted_transfer"]
        assert pt["label_cn"] == "预测迁移"
        assert pt["label_en"] == "predicted_transfer"
        assert pt["source_code"] == "src/evaluator.py#L306"
        assert pt["value"] in (0.0, 0.5, 1.0)

        obs = row["observed_learner_transfer"]
        assert obs["status"] == "NOT_COLLECTED_IN_HISTORICAL_SIMULATION"
        assert obs["imputed_from_predicted"] is False
        assert obs["actual_response"] is None
        assert obs["elapsed_seconds"] is None
        assert obs["tool_condition"] is None
        assert obs["observed_score"] is None


def test_deterministic_replay():
    r1 = rb.run_replay(REPO_ROOT)
    r2 = rb.run_replay(REPO_ROOT)
    assert json.dumps(r1, ensure_ascii=False, sort_keys=True) == json.dumps(
        r2, ensure_ascii=False, sort_keys=True
    )


def test_cli_strict_and_json_out(tmp_path: Path):
    out_json = tmp_path / "baseline_out.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "replay_baseline.py"),
            "--strict",
            "--json-out",
            str(out_json),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "预测迁移" in proc.stdout
    assert "NOT_COLLECTED_IN_HISTORICAL_SIMULATION" in proc.stdout
    assert "PASS" in proc.stdout

    written = json.loads(out_json.read_text(encoding="utf-8"))
    assert written["strict_passed"] is True
    assert written["datasets"]["main_12"]["overall"]["PI_G1_Bare_High"]["ECI_hard_mean"] == 0.6857
    assert written["datasets"]["holdout_6"]["overall"]["PI_G3_v2_High"]["ECI_hard_mean"] == 0.9972


def test_strict_mode_detects_duplicates_without_mutating_real_data(tmp_path: Path):
    # Copy minimal fixture files into an isolated temp repo root
    (tmp_path / "data").mkdir()
    (tmp_path / "results").mkdir()
    for name in ("discipline_v2_scenarios.json", "holdout_v2_scenarios.json"):
        shutil.copy2(REPO_ROOT / "data" / name, tmp_path / "data" / name)
    for name in (
        "pi_benchmark_records.jsonl",
        "pi_v2_main_records.jsonl",
        "pi_holdout_records.jsonl",
        "pi_v2_and_holdout_summary.json",
        "pi_v2_blind_subagent_audit.json",
        "pi_v2_blind_key_mapping.json",
    ):
        shutil.copy2(REPO_ROOT / "results" / name, tmp_path / "results" / name)

    # Inject a duplicate line into holdout records in temp copy
    ho_path = tmp_path / "results" / "pi_holdout_records.jsonl"
    first_line = ho_path.read_text(encoding="utf-8").splitlines()[0]
    with ho_path.open("a", encoding="utf-8") as f:
        f.write("\n" + first_line + "\n")

    rep = rb.run_replay(tmp_path)
    assert rep["integrity_audit"]["duplicates"]["pi_holdout_records.jsonl"]["has_duplicates"] is True
    assert rep["strict_passed"] is False

    exit_code = rb.main(["--root", str(tmp_path), "--strict"])
    assert exit_code == 1
