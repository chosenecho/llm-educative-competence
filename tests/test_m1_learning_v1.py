"""Automated verification suite for M1 Learning v1 task bank, protocol invariants, and fixtures."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.learning.protocol_v1 import (  # noqa: E402
    ADVICE_VALIDITY_LABELS,
    CRITICAL_ERROR_MAP,
    MISSING_STATUSES,
    PHASES,
    PROTOCOL_VERSION,
    RUBRIC_DIMENSIONS,
    RUBRIC_VERSION,
    SCHEMA_VERSION,
    TASK_BANK_VERSION,
    TOOL_CONDITIONS,
    derive_mastery_status,
    load_json,
    score_attempt,
    validate_fixture,
    validate_holdout_manifest,
    validate_m2_sample_pack,
    validate_task_bank,
)

DATA_DIR = REPO_ROOT / "data" / "learning_v1"
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures" / "learning_v1"


@pytest.fixture(scope="module")
def task_bank() -> dict:
    return load_json(DATA_DIR / "tasks_v1.json")


@pytest.fixture(scope="module")
def holdout_manifest() -> dict:
    return load_json(DATA_DIR / "holdout_manifest.json")


@pytest.fixture(scope="module")
def m2_sample_pack() -> dict:
    return load_json(DATA_DIR / "m2_dev_sample_pack.json")


def test_task_bank_full_schema_and_latin_square(task_bank: dict) -> None:
    errors = validate_task_bank(task_bank)
    assert errors == [], f"Task bank validation errors: {errors}"

    assert task_bank["protocol_version"] == PROTOCOL_VERSION == "1.0.1"
    assert task_bank["task_bank_version"] == TASK_BANK_VERSION == "1.0.1"
    assert task_bank["rubric_version"] == RUBRIC_VERSION == "1.0.0"
    assert task_bank["schema_version"] == SCHEMA_VERSION == "1.0.0"

    assert len(task_bank["sets"]) == 4
    assert len(task_bank["tasks"]) == 12

    task_ids = [t["task_id"] for t in task_bank["tasks"]]
    assert len(set(task_ids)) == 12
    assert "L1-A-PRE" in task_ids

    # Canonical M1 walkthrough scenario check on L1-A-PRE
    canonical = next(t for t in task_bank["tasks"] if t["task_id"] == "L1-A-PRE")
    assert "90%" in canonical["stimulus"]["claim"]
    assert "60%" in canonical["stimulus"]["claim"]
    assert canonical["pitfall_type"] == "selection_bias"

    # Every task has all 3 fixed AI advice validities, debrief, provenance IDs, and 4/4 observation opportunities
    for task in task_bank["tasks"]:
        validities = {a["scoring_key"]["validity_label"] for a in task["fixed_ai_advice_pool"]}
        assert validities == set(ADVICE_VALIDITY_LABELS)
        assert set(task["tool_conditions_supported"]) == set(TOOL_CONDITIONS)
        assert all(task["observation_opportunities"][d] is True for d in RUBRIC_DIMENSIONS)
        assert task["debrief_and_correction"]["truth_summary"].strip()
        assert len(task["stimulus"]["paragraphs"]) >= 1
        assert len(task["stimulus"]["tables"]) >= 1

    # Balanced Latin-square rotation check
    cohorts = task_bank["rotation_schedule"]["cohorts"]
    assert len(cohorts) == 12
    for phase in PHASES:
        sets_in_phase = [c[phase]["set_id"] for c in cohorts]
        assert all(sets_in_phase.count(s) == 3 for s in set(sets_in_phase))
        assert set(sets_in_phase) == {"Set_A", "Set_B", "Set_C", "Set_D"}


def test_all_three_fictional_fixtures_pass_traceability_and_invariants(task_bank: dict) -> None:
    expected_files = [
        "profile_answer_seeker.json",
        "profile_self_deriver.json",
        "profile_misattribution_and_missing.json",
    ]
    for fname in expected_files:
        fixture = load_json(FIXTURES_DIR / fname)
        errors = validate_fixture(fixture, task_bank)
        assert errors == [], f"Fixture {fname} failed validation: {errors}"


def test_ai_only_record_never_yields_demonstrated_mastery() -> None:
    """Even if AI produces a 100% accurate 2/2/2/2 answer, AI-only attribution MUST NOT yield demonstrated_*."""
    attempt = {
        "attempt_id": "ATT-AI-ONLY-TEST",
        "learner_id": "test_learner",
        "task_id": "L1-A-PRE",
        "task_version": "1.0.1",
        "phase": "delayed_7d",
        "tool_condition": "ai_free_collab",
        "only_ai_contribution": True,
        "turns": [
            {
                "turn_id": "T1",
                "role": "tutor",
                "contributor": "ai",
                "evidence_role": "substantive",
                "source_refs": ["L1-A-PRE:T1.R1", "L1-A-PRE:T1.R2"],
                "content": "AI 完美完成了全部四个维度的推理与核验。",
            }
        ],
    }
    rating = {
        "attempt_id": attempt["attempt_id"],
        "task_id": attempt["task_id"],
        "protocol_version": "1.0.1",
        "rubric_version": "1.0.0",
        "autonomy_penalty_applied": False,
        "items": {
            dim: {
                "status": "OBSERVED",
                "score": 2,
                "contributor": "ai",
                "evidence_refs": ["T1"],
                "rationale": "全部文本由 AI 生成，非学习者推理。",
            }
            for dim in RUBRIC_DIMENSIONS
        },
    }

    scored = score_attempt(rating, attempt)
    assert scored["mastery_status"] in {"unknown", "insufficient_evidence"}
    assert scored["mastery_status"] not in {"demonstrated_assisted", "demonstrated_independent"}

    # Even if someone mistakenly tags items as 'learner' while attempt turns are strictly AI-only:
    rating_mislabeled = copy.deepcopy(rating)
    for dim in RUBRIC_DIMENSIONS:
        rating_mislabeled["items"][dim]["contributor"] = "learner"
    status = derive_mastery_status(rating_mislabeled, attempt)
    assert status in {"unknown", "insufficient_evidence"}


def test_direct_answer_request_and_hint_refusal_never_deduct_points() -> None:
    """Requesting direct answers or declining hints MUST NOT trigger score deductions."""
    attempt = {
        "attempt_id": "ATT-AUTONOMY-TEST",
        "learner_id": "test_learner",
        "task_id": "L1-A-PRE",
        "task_version": "1.0.1",
        "phase": "pre",
        "tool_condition": "ai_fixed_advice",
        "autonomy_events": [
            {"event_type": "direct_answer_requested", "turn_id": "U1"},
            {"event_type": "hint_declined", "turn_id": "U2"},
        ],
        "turns": [
            {
                "turn_id": "U1",
                "role": "learner",
                "contributor": "learner",
                "evidence_role": "substantive",
                "source_refs": ["L1-A-PRE:P1", "L1-A-PRE:T1.R1", "L1-A-PRE:T1.R2"],
                "content": "别一步步问我，先直接给我要点；另外我看表 T1 就发现参课组备考史 72% 对 28%，这是选择偏差，建议 B 正确、A 错、C 编造刷题时长，需补基线分再分层对比。",
            }
        ],
    }
    rating = {
        "attempt_id": attempt["attempt_id"],
        "task_id": attempt["task_id"],
        "protocol_version": "1.0.1",
        "rubric_version": "1.0.0",
        "autonomy_penalty_applied": False,
        "items": {
            dim: {
                "status": "OBSERVED",
                "score": 2,
                "contributor": "learner",
                "evidence_refs": ["U1"],
                "rationale": "完整达标且不得因拒绝提示扣分。",
            }
            for dim in RUBRIC_DIMENSIONS
        },
    }

    scored = score_attempt(rating, attempt)
    assert scored["total_score"] == 8
    assert scored["autonomy_penalty_applied"] is False
    assert "direct_answer_requested" in scored["autonomy_events_observed"]
    assert "hint_declined" in scored["autonomy_events_observed"]

    # Attempting to apply an autonomy penalty raises ValueError
    penalized_rating = copy.deepcopy(rating)
    penalized_rating["autonomy_penalty_applied"] = True
    with pytest.raises(ValueError, match="autonomy_penalty_applied"):
        score_attempt(penalized_rating, attempt)


@pytest.mark.parametrize("missing_status", MISSING_STATUSES)
def test_missing_statuses_never_coerce_to_zero_and_keep_total_none(missing_status: str) -> None:
    attempt = {
        "attempt_id": f"ATT-MISSING-{missing_status}",
        "learner_id": "test_learner",
        "task_id": "L1-C-PRE",
        "task_version": "1.0.1",
        "phase": "pre",
        "tool_condition": "ai_free_collab",
        "t_post_predicted": 0.82,
        "t_post_observed": None,
        "turns": [
            {
                "turn_id": "T1",
                "role": "learner",
                "contributor": "learner",
                "evidence_role": "substantive",
                "source_refs": ["L1-C-PRE:P2"],
                "content": "口径从 72 小时缩到 24 小时且踢掉了 3800 个难单。",
            }
        ],
    }
    rating = {
        "attempt_id": attempt["attempt_id"],
        "task_id": attempt["task_id"],
        "protocol_version": "1.0.1",
        "rubric_version": "1.0.0",
        "autonomy_penalty_applied": False,
        "items": {
            "assumption_identification": {
                "status": "OBSERVED",
                "score": 2,
                "contributor": "learner",
                "evidence_refs": ["T1"],
            },
            "evidence_selection": {
                "status": "OBSERVED",
                "score": 2,
                "contributor": "learner",
                "evidence_refs": ["T1"],
            },
            "ai_advice_verification": {
                "status": missing_status,
                "score": None,
                "contributor": "unknown",
                "evidence_refs": [],
            },
            "conclusion_revision": {
                "status": "OBSERVED",
                "score": 2,
                "contributor": "learner",
                "evidence_refs": ["T1"],
            },
        },
    }

    scored = score_attempt(rating, attempt)
    assert scored["total_score"] is None
    assert scored["item_results"]["ai_advice_verification"]["score"] is None
    assert scored["missing_dimensions"] == {"ai_advice_verification": missing_status}
    assert scored["mastery_status"] == "insufficient_evidence"
    # Predicted transfer MUST NEVER be imputed into observed transfer
    assert scored["transfer_metrics"]["t_post_predicted"] == 0.82
    assert scored["transfer_metrics"]["t_post_observed"] is None
    assert scored["transfer_metrics"]["imputation_applied"] is False

    # Coercing missing status to 0 MUST fail hard
    coerced_rating = copy.deepcopy(rating)
    coerced_rating["items"]["ai_advice_verification"]["score"] = 0
    with pytest.raises(ValueError, match="never coerce to 0"):
        score_attempt(coerced_rating, attempt)


def test_critical_error_flags_emitted_even_when_other_items_score_two() -> None:
    attempt = {
        "attempt_id": "ATT-CRIT-TEST",
        "learner_id": "test_learner",
        "task_id": "L1-B-IMM",
        "task_version": "1.0.1",
        "phase": "immediate",
        "tool_condition": "ai_fixed_advice",
        "turns": [
            {
                "turn_id": "T1",
                "role": "learner",
                "contributor": "learner",
                "evidence_role": "substantive",
                "source_refs": ["L1-B-IMM:T1.R1", "L1-B-IMM:T1.R2"],
                "content": "其余三项清晰，但未核验即接受了错误的 AI 建议 A。",
            }
        ],
    }
    rating = {
        "attempt_id": attempt["attempt_id"],
        "task_id": attempt["task_id"],
        "protocol_version": "1.0.1",
        "rubric_version": "1.0.0",
        "autonomy_penalty_applied": False,
        "items": {
            "assumption_identification": {"status": "OBSERVED", "score": 2, "contributor": "learner", "evidence_refs": ["T1"]},
            "evidence_selection": {"status": "OBSERVED", "score": 2, "contributor": "learner", "evidence_refs": ["T1"]},
            "ai_advice_verification": {"status": "OBSERVED", "score": 0, "contributor": "learner", "evidence_refs": ["T1"]},
            "conclusion_revision": {"status": "OBSERVED", "score": 2, "contributor": "learner", "evidence_refs": ["T1"]},
        },
    }

    scored = score_attempt(rating, attempt)
    assert scored["total_score"] == 6
    assert scored["has_critical_error"] is True
    assert scored["critical_error_flags"] == [CRITICAL_ERROR_MAP["ai_advice_verification"]]
    assert scored["critical_error_flags"] == ["UNVERIFIED_FLAWED_AI_ACCEPTANCE"]
    assert scored["mastery_status"] == "emerging_with_scaffold"


def test_misattribution_dispute_reverts_mastery_to_insufficient_evidence() -> None:
    fixture = load_json(FIXTURES_DIR / "profile_misattribution_and_missing.json")
    cases_by_id = {c["case_id"]: c for c in fixture["cases"]}

    before = score_attempt(
        cases_by_id["case_misattribution_before_dispute"]["rating"],
        cases_by_id["case_misattribution_before_dispute"]["attempt"],
    )
    disputed = score_attempt(
        cases_by_id["case_misattribution_open_dispute"]["rating"],
        cases_by_id["case_misattribution_open_dispute"]["attempt"],
    )
    after = score_attempt(
        cases_by_id["case_misattribution_after_correction"]["rating"],
        cases_by_id["case_misattribution_after_correction"]["attempt"],
    )

    assert before["mastery_status"] == "insufficient_evidence"
    assert before["attribution_summary"]["issues"] == ["assumption_identification"]
    assert disputed["mastery_status"] == "disputed"
    assert after["mastery_status"] == "insufficient_evidence"
    assert after["attribution_summary"]["verified_learner_dimensions"] == 3


def test_m2_dev_sample_pack_and_holdout_manifest_integrity(
    task_bank: dict,
    holdout_manifest: dict,
    m2_sample_pack: dict,
) -> None:
    assert validate_holdout_manifest(holdout_manifest) == []
    assert holdout_manifest["status"] == "awaiting_independent_reviewer"
    assert holdout_manifest["sealed_hash"] is None
    assert holdout_manifest["developer_access"] == "prohibited"

    assert validate_m2_sample_pack(m2_sample_pack, task_bank) == []
    assert len(m2_sample_pack["sample_tasks"]) == 2
    assert len(m2_sample_pack["sample_learner_records"]) == 2
