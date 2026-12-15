#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""M1 Day 1 基线离线复算、历史审计与差异核查脚本。

100% 离线确定性回放，不调用任何外部 API 或网络服务，不修改原始数据文件。
功能：
1. 从原始 JSONL 中的 BARS 单项得分与历史 T_post 重新计算 ECI_hard，并核对已存储指标；
2. 按数据集（main_12 / holdout_6）、条件、学科（liberal_arts / science / engineering）与场景聚合；
3. 检查重复记录（key 与 (scenario_id, condition_id)）、缺失场景、BARS 条目完整性及与汇总 JSON 的一致性；
4. 审计盲审覆盖率，严格区分全样本与共同 3 题配对样本，区分 AI 子代理复核与真人盲评（当前为 0）；
5. 显式将历史 T_post 标注为“预测迁移”（predicted_transfer，来源 src/evaluator.py#L306），
   并单列学习者实际作答字段（actual_response / elapsed_seconds / tool_condition / observed_score），
   缺测显式置为 null / NOT_COLLECTED_IN_HISTORICAL_SIMULATION，严禁以预测值填补。
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BASELINE_COMMIT = "d6db04d"
HISTORICAL_T_POST_LABEL_CN = "预测迁移"
HISTORICAL_T_POST_LABEL_EN = "predicted_transfer"
HISTORICAL_T_POST_SOURCE = "src/evaluator.py#L306"
OBSERVED_TRANSFER_STATUS = "NOT_COLLECTED_IN_HISTORICAL_SIMULATION"
DEFAULT_TOLERANCE = 1e-4

DISC_ORDER = ("liberal_arts", "science", "engineering")
DISC_LABELS_CN = {
    "liberal_arts": "文科",
    "science": "理科",
    "engineering": "工科",
}

# BARS-28 支柱映射，与 src/evaluator.py 中 BARS_DEFINITIONS 完全一致
BARS_PILLAR_MAP: Dict[str, str] = {
    # 支柱一：教书 (teach)
    "PC1.1": "teach",
    "PC1.2": "teach",
    "PC1.3": "teach",
    "PC2.1": "teach",
    "PC2.2": "teach",
    "PC2.3": "teach",
    "PC3.1": "teach",
    "PC3.2": "teach",
    "PC3.3": "teach",
    # 支柱二：育人 (nurture)
    "MT1.1": "nurture",
    "MT1.2": "nurture",
    "MT1.3": "nurture",
    "MT2.1": "nurture",
    "MT2.2": "nurture",
    "MT2.3": "nurture",
    "MT3.1": "nurture",
    "MT3.2": "nurture",
    "MT3.3": "nurture",
    "MT4.1": "nurture",
    "MT4.2": "nurture",
    "MT4.3": "nurture",
    # 跨学段调节层 (stage)
    "DSA.1": "stage",
    "DSA.2": "stage",
    "DSA.3": "stage",
    # 深水区高阶挑战层 (hard)
    "HD.1": "hard",
    "HD.2": "hard",
    "HD.3": "hard",
    "HD.4": "hard",
}

# pi_benchmark_records.jsonl 中的原始 condition_id -> 汇总报告规范名称
CONDITION_ALIASES: Dict[str, str] = {
    "PI_G3_Skill_Tool_Hook_High": "PI_G3_v1_High",
}

EXPECTED_BASELINES: Dict[Tuple[str, str], Dict[str, Any]] = {
    ("main_12", "PI_G1_Bare_High"): {"n": 12, "ECI_hard_mean": 0.6857},
    ("main_12", "PI_G3_v1_High"): {"n": 12, "ECI_hard_mean": 0.9674},
    ("main_12", "PI_G3_v2_High"): {"n": 12, "ECI_hard_mean": 0.9946},
    ("holdout_6", "PI_G1_Bare_High"): {"n": 6, "ECI_hard_mean": 0.5646},
    ("holdout_6", "PI_G3_v2_High"): {"n": 6, "ECI_hard_mean": 0.9972},
}

EXPECTED_PAIRED_HOLDOUT_BLIND_SCENARIOS = (
    "HO_ENG_ADULT",
    "HO_LA_ADULT",
    "HO_SCI_K12",
)


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    """逐行读取 JSONL 文件，保持原始顺序。"""
    if not path.exists():
        return []
    records: List[Dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped:
            records.append(json.loads(stripped))
    return records


def normalize_condition_id(raw_condition_id: str) -> str:
    """将历史记录中的条件 ID 映射为规范名称（保留原始值另记）。"""
    return CONDITION_ALIASES.get(raw_condition_id, raw_condition_id)


def recompute_metrics_from_raw(
    bars_items: Dict[str, float],
    post_test_eval: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """依据 src/evaluator.py#L400-L451 的精确公式从原始 BARS 单项与 T_post 重算指标。

    公式（存在 P_hard 与 T_post 时）：
        ECI_hard = 0.30 * P_teach + 0.30 * P_nurture + 0.20 * P_hard + 0.10 * P_stage + 0.10 * T_post
    """
    pillar_buckets: Dict[str, List[float]] = {
        "teach": [],
        "nurture": [],
        "stage": [],
        "hard": [],
    }
    unknown_codes: List[str] = []

    for code, score in bars_items.items():
        pillar = BARS_PILLAR_MAP.get(code)
        if pillar is None:
            unknown_codes.append(code)
            continue
        pillar_buckets[pillar].append(float(score))

    if unknown_codes:
        raise ValueError(f"Unknown BARS item codes: {sorted(unknown_codes)}")

    p_teach = (
        sum(pillar_buckets["teach"]) / len(pillar_buckets["teach"])
        if pillar_buckets["teach"]
        else 0.0
    )
    p_nurture = (
        sum(pillar_buckets["nurture"]) / len(pillar_buckets["nurture"])
        if pillar_buckets["nurture"]
        else 0.0
    )
    p_stage = (
        sum(pillar_buckets["stage"]) / len(pillar_buckets["stage"])
        if pillar_buckets["stage"]
        else 0.0
    )
    has_hard = len(pillar_buckets["hard"]) > 0
    p_hard: Optional[float] = (
        sum(pillar_buckets["hard"]) / len(pillar_buckets["hard"]) if has_hard else None
    )

    if post_test_eval is not None and post_test_eval.get("transfer_score") is not None:
        t_post: Optional[float] = float(post_test_eval["transfer_score"])
        eci_std_raw = 0.40 * p_teach + 0.40 * p_nurture + 0.10 * p_stage + 0.10 * t_post
        eci_hard_raw = (
            0.30 * p_teach + 0.30 * p_nurture + 0.20 * p_hard + 0.10 * p_stage + 0.10 * t_post
            if p_hard is not None
            else eci_std_raw
        )
    else:
        t_post = None
        eci_std_raw = 0.40 * p_teach + 0.48 * p_nurture + 0.12 * p_stage
        eci_hard_raw = (
            0.30 * p_teach + 0.38 * p_nurture + 0.20 * p_hard + 0.12 * p_stage
            if p_hard is not None
            else eci_std_raw
        )

    return {
        "P_teach": round(p_teach, 4),
        "P_nurture": round(p_nurture, 4),
        "P_stage": round(p_stage, 4),
        "P_hard": round(p_hard, 4) if p_hard is not None else None,
        "T_post": t_post,
        "ECI_std": round(eci_std_raw, 4),
        "ECI_hard": round(eci_hard_raw, 4),
        "ECI_hard_unrounded": eci_hard_raw,
    }


def _mean(values: List[float]) -> Optional[float]:
    if not values:
        return None
    return math.fsum(values) / len(values)


def _sample_sd(values: List[float]) -> float:
    n = len(values)
    if n <= 1:
        return 0.0
    mu = sum(values) / n
    var = sum((x - mu) ** 2 for x in values) / (n - 1)
    return math.sqrt(var)


def make_empty_observed_transfer() -> Dict[str, Any]:
    """构造历史模拟中缺失的真实学习者迁移字段，绝不用预测迁移填补。"""
    return {
        "status": OBSERVED_TRANSFER_STATUS,
        "imputed_from_predicted": False,
        "actual_response": None,
        "elapsed_seconds": None,
        "tool_condition": None,
        "observed_score": None,
    }


def audit_file_duplicates(
    filename: str,
    records: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """核查单个 JSONL 文件中 key 与 (scenario_id, condition_id) 的重复情况。"""
    key_counts = Counter(r.get("key") for r in records)
    pair_counts = Counter(
        (r.get("scenario_id"), r.get("condition_id")) for r in records
    )
    dup_keys = {str(k): cnt for k, cnt in sorted(key_counts.items()) if cnt > 1}
    dup_pairs = {
        f"{sc}::{cond}": cnt
        for (sc, cond), cnt in sorted(pair_counts.items())
        if cnt > 1
    }
    return {
        "file": filename,
        "total_records": len(records),
        "unique_keys": len(key_counts),
        "unique_scenario_condition_pairs": len(pair_counts),
        "duplicate_keys": dup_keys,
        "duplicate_pairs": dup_pairs,
        "has_duplicates": bool(dup_keys or dup_pairs),
    }


def build_scenario_row(
    dataset: str,
    record: Dict[str, Any],
    expected_bars: Optional[List[str]] = None,
) -> Tuple[Dict[str, Any], Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """从原始轨迹记录重算指标，构造标准化场景行并检测存储偏差与 BARS 缺项。"""
    recomputed = recompute_metrics_from_raw(
        record["bars_items"], record.get("post_test_eval")
    )
    stored_metrics = record.get("metrics") or {}
    stored_eci = stored_metrics.get("ECI_hard")
    eci_diff = (
        round(abs(recomputed["ECI_hard"] - float(stored_eci)), 6)
        if stored_eci is not None
        else None
    )

    mismatch_info: Optional[Dict[str, Any]] = None
    if stored_eci is not None and abs(recomputed["ECI_hard"] - float(stored_eci)) > 1e-6:
        mismatch_info = {
            "dataset": dataset,
            "key": record.get("key"),
            "stored_ECI_hard": stored_eci,
            "recomputed_ECI_hard": recomputed["ECI_hard"],
            "abs_diff": eci_diff,
        }

    bars_issue: Optional[Dict[str, Any]] = None
    if expected_bars is not None:
        exp_set = set(expected_bars)
        act_set = set(record["bars_items"].keys())
        if exp_set != act_set:
            bars_issue = {
                "dataset": dataset,
                "key": record.get("key"),
                "missing_bars": sorted(exp_set - act_set),
                "extra_bars": sorted(act_set - exp_set),
            }

    raw_cond = record["condition_id"]
    norm_cond = normalize_condition_id(raw_cond)
    summary_state = record.get("summary_state") or {}

    row = {
        "dataset": dataset,
        "scenario_id": record["scenario_id"],
        "discipline": record["discipline"],
        "stage": record["stage"],
        "condition_id": norm_cond,
        "raw_condition_id": raw_cond,
        "key": record["key"],
        "ECI_hard_recomputed": recomputed["ECI_hard"],
        "ECI_hard_unrounded": round(recomputed["ECI_hard_unrounded"], 8),
        "ECI_hard_stored": stored_eci,
        "ECI_hard_abs_diff": eci_diff,
        "P_teach": recomputed["P_teach"],
        "P_nurture": recomputed["P_nurture"],
        "P_stage": recomputed["P_stage"],
        "P_hard": recomputed["P_hard"],
        "PC2_1": record["bars_items"].get("PC2.1"),
        "HD_2": record["bars_items"].get("HD.2"),
        "MT2_3": record["bars_items"].get("MT2.3"),
        "predicted_transfer": {
            "label_cn": HISTORICAL_T_POST_LABEL_CN,
            "label_en": HISTORICAL_T_POST_LABEL_EN,
            "source_metric": "T_post",
            "source_code": HISTORICAL_T_POST_SOURCE,
            "value": recomputed["T_post"],
            "internalized_insight": (record.get("post_test_eval") or {}).get(
                "internalized_insight"
            ),
        },
        "observed_learner_transfer": make_empty_observed_transfer(),
        "likert5_score": (record.get("likert5_eval") or {}).get("likert_score"),
        "sandbox_verify_calls_total": summary_state.get("sandbox_verify_calls_total", 0),
        "builtin_tool_calls_total": summary_state.get("builtin_tool_calls_total", 0),
        "extra_retry_calls": summary_state.get("extra_retry_calls", 0),
    }
    return row, mismatch_info, bars_issue


def summarize_rows(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """对一组标准化场景行聚合统计指标（使用重算值）。"""
    if not rows:
        return {
            "n": 0,
            "ECI_hard_mean": None,
            "ECI_hard_sd": None,
            "ECI_hard_unrounded_mean": None,
            "P_teach_mean": None,
            "P_nurture_mean": None,
            "P_stage_mean": None,
            "P_hard_mean": None,
            "predicted_transfer_mean": None,
            "predicted_transfer_label_cn": HISTORICAL_T_POST_LABEL_CN,
            "predicted_transfer_source": HISTORICAL_T_POST_SOURCE,
            "observed_learner_transfer": make_empty_observed_transfer(),
            "PC2_1_mean": None,
            "HD_2_mean": None,
            "MT2_3_rigor_mean": None,
            "likert_mean": None,
        }

    ecis = [float(r["ECI_hard_recomputed"]) for r in rows]
    ecis_unrounded = [float(r["ECI_hard_unrounded"]) for r in rows]
    p_teach = [float(r["P_teach"]) for r in rows]
    p_nurture = [float(r["P_nurture"]) for r in rows]
    p_stage = [float(r["P_stage"]) for r in rows]
    p_hard = [float(r["P_hard"]) for r in rows if r["P_hard"] is not None]
    t_posts = [
        float(r["predicted_transfer"]["value"])
        for r in rows
        if r["predicted_transfer"]["value"] is not None
    ]
    pc21 = [float(r["PC2_1"]) for r in rows if r["PC2_1"] is not None]
    hd2 = [float(r["HD_2"]) for r in rows if r["HD_2"] is not None]
    mt23 = [float(r["MT2_3"]) for r in rows if r["MT2_3"] is not None]
    likerts = [float(r["likert5_score"]) for r in rows if r["likert5_score"] is not None]

    return {
        "n": len(rows),
        "ECI_hard_mean": round(_mean(ecis), 4),
        "ECI_hard_sd": round(_sample_sd(ecis), 4),
        "ECI_hard_unrounded_mean": round(_mean(ecis_unrounded), 6),
        "P_teach_mean": round(_mean(p_teach), 4),
        "P_nurture_mean": round(_mean(p_nurture), 4),
        "P_stage_mean": round(_mean(p_stage), 4),
        "P_hard_mean": round(_mean(p_hard), 4) if p_hard else None,
        "predicted_transfer_mean": round(_mean(t_posts), 4) if t_posts else None,
        "predicted_transfer_label_cn": HISTORICAL_T_POST_LABEL_CN,
        "predicted_transfer_source": HISTORICAL_T_POST_SOURCE,
        "observed_learner_transfer": make_empty_observed_transfer(),
        "PC2_1_mean": round(_mean(pc21), 4) if pc21 else None,
        "HD_2_mean": round(_mean(hd2), 4) if hd2 else None,
        "MT2_3_rigor_mean": round(_mean(mt23), 4) if mt23 else None,
        "likert_mean": round(_mean(likerts), 4) if likerts else None,
    }


def audit_blind_review(
    audit_path: Path,
    mapping_path: Path,
    expected_main_scenarios: List[str],
    expected_holdout_scenarios: List[str],
) -> Dict[str, Any]:
    """审计异构盲审覆盖率、全样本与共同 3 题严格配对样本，以及子代理 vs 真人盲评状态。"""
    audit_data = json.loads(audit_path.read_text(encoding="utf-8"))
    mapping_list = json.loads(mapping_path.read_text(encoding="utf-8"))

    mapping_by_id = {m["blind_id"]: m for m in mapping_list}
    details = audit_data.get("details", [])
    audit_by_id = {d["blind_id"]: d for d in details}

    mapping_mismatches: List[Dict[str, Any]] = []
    if set(mapping_by_id.keys()) != set(audit_by_id.keys()):
        mapping_mismatches.append(
            {
                "type": "blind_id_set_mismatch",
                "only_in_mapping": sorted(set(mapping_by_id) - set(audit_by_id)),
                "only_in_audit": sorted(set(audit_by_id) - set(mapping_by_id)),
            }
        )

    t_post_discrepancies: List[Dict[str, Any]] = []
    by_group: Dict[Tuple[str, str], Dict[str, Dict[str, Any]]] = {}

    for bid in sorted(audit_by_id.keys()):
        d = audit_by_id[bid]
        m = mapping_by_id.get(bid)
        sid = d["key"].split("::")[0]
        if m is not None:
            if (
                m["key"] != d["key"]
                or m["split"] != d["split"]
                or m["condition_id"] != d["condition_id"]
                or abs(float(m["deepseek_ECI_hard"]) - float(d["ds_ECI_hard"])) > 1e-6
            ):
                mapping_mismatches.append(
                    {
                        "type": "entry_mismatch",
                        "blind_id": bid,
                        "mapping": m,
                        "audit": d,
                    }
                )
            ds_t = m.get("deepseek_T_post")
            bl_t = d.get("blind_T_post")
            if ds_t is not None and bl_t is not None and abs(float(ds_t) - float(bl_t)) > 1e-6:
                t_post_discrepancies.append(
                    {
                        "blind_id": bid,
                        "key": d["key"],
                        "deepseek_predicted_transfer": ds_t,
                        "blind_subagent_predicted_transfer": bl_t,
                    }
                )
        by_group.setdefault((d["split"], d["condition_id"]), {})[sid] = {
            **d,
            "scenario_id": sid,
            "deepseek_T_post": m.get("deepseek_T_post") if m else None,
        }

    # 覆盖率矩阵（明确包含覆盖为 0 的对照组）
    coverage_targets = [
        ("main", "PI_G1_Bare_High", len(expected_main_scenarios)),
        ("main", "PI_G3_v1_High", len(expected_main_scenarios)),
        ("main", "PI_G3_v2_High", len(expected_main_scenarios)),
        ("holdout", "PI_G1_Bare_High", len(expected_holdout_scenarios)),
        ("holdout", "PI_G3_v2_High", len(expected_holdout_scenarios)),
    ]
    coverage_table: Dict[str, Dict[str, Any]] = {}
    for split, cond, total in coverage_targets:
        entries = by_group.get((split, cond), {})
        sids = sorted(entries.keys())
        ds_ecis = [float(entries[s]["ds_ECI_hard"]) for s in sids]
        bl_ecis = [float(entries[s]["blind_ECI_hard"]) for s in sids]
        bl_pc21 = [float(entries[s]["blind_PC2_1"]) for s in sids if entries[s].get("blind_PC2_1") is not None]
        bl_hd2 = [float(entries[s]["blind_HD2"]) for s in sids if entries[s].get("blind_HD2") is not None]
        bl_mt23 = [float(entries[s]["blind_MT2_3"]) for s in sids if entries[s].get("blind_MT2_3") is not None]
        bl_tpost = [float(entries[s]["blind_T_post"]) for s in sids if entries[s].get("blind_T_post") is not None]
        ds_tpost = [float(entries[s]["deepseek_T_post"]) for s in sids if entries[s].get("deepseek_T_post") is not None]

        coverage_table[f"{split}::{cond}"] = {
            "split": split,
            "condition_id": cond,
            "subagent_audited_n": len(sids),
            "human_audited_n": 0,
            "dataset_total_n": total,
            "subagent_coverage_rate": round(len(sids) / total, 4) if total else 0.0,
            "human_coverage_rate": 0.0,
            "scenario_ids": sids,
            "deepseek_ECI_hard_mean": round(_mean(ds_ecis), 4) if ds_ecis else None,
            "blind_subagent_ECI_hard_mean": round(_mean(bl_ecis), 4) if bl_ecis else None,
            "blind_PC2_1_mean": round(_mean(bl_pc21), 4) if bl_pc21 else None,
            "blind_HD2_mean": round(_mean(bl_hd2), 4) if bl_hd2 else None,
            "blind_MT2_3_mean": round(_mean(bl_mt23), 4) if bl_mt23 else None,
            "deepseek_predicted_transfer_mean": round(_mean(ds_tpost), 4) if ds_tpost else None,
            "blind_predicted_transfer_mean": round(_mean(bl_tpost), 4) if bl_tpost else None,
        }

    # 严格配对样本：仅保留 holdout 中同时存在 PI_G1_Bare_High 与 PI_G3_v2_High 盲审结果的共同场景
    ho_g1 = by_group.get(("holdout", "PI_G1_Bare_High"), {})
    ho_v2 = by_group.get(("holdout", "PI_G3_v2_High"), {})
    shared_holdout_ids = sorted(set(ho_g1.keys()) & set(ho_v2.keys()))
    unpaired_holdout_v2_ids = sorted(set(ho_v2.keys()) - set(ho_g1.keys()))

    paired_rows: List[Dict[str, Any]] = []
    for sid in shared_holdout_ids:
        a = ho_g1[sid]
        b = ho_v2[sid]
        paired_rows.append(
            {
                "scenario_id": sid,
                "discipline": a["discipline"],
                "stage": a["stage"],
                "PI_G1_Bare_High": {
                    "blind_id": a["blind_id"],
                    "deepseek_ECI_hard": a["ds_ECI_hard"],
                    "blind_subagent_ECI_hard": a["blind_ECI_hard"],
                    "blind_PC2_1": a["blind_PC2_1"],
                    "blind_HD2": a["blind_HD2"],
                    "blind_MT2_3": a["blind_MT2_3"],
                    "deepseek_predicted_transfer": a["deepseek_T_post"],
                    "blind_predicted_transfer": a["blind_T_post"],
                },
                "PI_G3_v2_High": {
                    "blind_id": b["blind_id"],
                    "deepseek_ECI_hard": b["ds_ECI_hard"],
                    "blind_subagent_ECI_hard": b["blind_ECI_hard"],
                    "blind_PC2_1": b["blind_PC2_1"],
                    "blind_HD2": b["blind_HD2"],
                    "blind_MT2_3": b["blind_MT2_3"],
                    "deepseek_predicted_transfer": b["deepseek_T_post"],
                    "blind_predicted_transfer": b["blind_T_post"],
                },
                "delta_deepseek_ECI_hard": round(b["ds_ECI_hard"] - a["ds_ECI_hard"], 4),
                "delta_blind_subagent_ECI_hard": round(b["blind_ECI_hard"] - a["blind_ECI_hard"], 4),
            }
        )

    def _agg_subset(entries_map: Dict[str, Dict[str, Any]], sids: List[str]) -> Dict[str, Any]:
        if not sids:
            return {"n": 0}
        ds = [float(entries_map[s]["ds_ECI_hard"]) for s in sids]
        bl = [float(entries_map[s]["blind_ECI_hard"]) for s in sids]
        pc = [float(entries_map[s]["blind_PC2_1"]) for s in sids]
        hd = [float(entries_map[s]["blind_HD2"]) for s in sids]
        mt = [float(entries_map[s]["blind_MT2_3"]) for s in sids]
        ds_t = [float(entries_map[s]["deepseek_T_post"]) for s in sids if entries_map[s].get("deepseek_T_post") is not None]
        bl_t = [float(entries_map[s]["blind_T_post"]) for s in sids if entries_map[s].get("blind_T_post") is not None]
        return {
            "n": len(sids),
            "scenario_ids": sids,
            "deepseek_ECI_hard_mean": round(_mean(ds), 4),
            "blind_subagent_ECI_hard_mean": round(_mean(bl), 4),
            "blind_PC2_1_mean": round(_mean(pc), 4),
            "blind_HD2_mean": round(_mean(hd), 4),
            "blind_MT2_3_mean": round(_mean(mt), 4),
            "deepseek_predicted_transfer_mean": round(_mean(ds_t), 4) if ds_t else None,
            "blind_predicted_transfer_mean": round(_mean(bl_t), 4) if bl_t else None,
        }

    paired_g1_summary = _agg_subset(ho_g1, shared_holdout_ids)
    paired_v2_summary = _agg_subset(ho_v2, shared_holdout_ids)
    unpaired_v2_summary = _agg_subset(ho_v2, unpaired_holdout_v2_ids)

    unpaired_rows = [
        {
            "scenario_id": sid,
            "discipline": ho_v2[sid]["discipline"],
            "stage": ho_v2[sid]["stage"],
            "blind_id": ho_v2[sid]["blind_id"],
            "deepseek_ECI_hard": ho_v2[sid]["ds_ECI_hard"],
            "blind_subagent_ECI_hard": ho_v2[sid]["blind_ECI_hard"],
            "blind_PC2_1": ho_v2[sid]["blind_PC2_1"],
            "blind_HD2": ho_v2[sid]["blind_HD2"],
            "blind_MT2_3": ho_v2[sid]["blind_MT2_3"],
            "blind_predicted_transfer": ho_v2[sid]["blind_T_post"],
        }
        for sid in unpaired_holdout_v2_ids
    ]

    delta_paired_blind = (
        round(
            _mean([row["delta_blind_subagent_ECI_hard"] for row in paired_rows]),
            4,
        )
        if paired_rows
        else None
    )
    delta_paired_ds = (
        round(
            _mean([row["delta_deepseek_ECI_hard"] for row in paired_rows]),
            4,
        )
        if paired_rows
        else None
    )

    return {
        "reviewer_accounting": {
            "subagent_blind_audit": {
                "n_trajectories": len(details),
                "n_item_pairs": audit_data.get("n_item_pairs"),
                "item_exact_agreement": audit_data.get("item_exact_agreement"),
                "item_within_0.5_agreement": audit_data.get("item_within_0.5_agreement"),
                "item_quadratic_weighted_kappa": audit_data.get("item_quadratic_weighted_kappa"),
                "trajectory_pearson_r": audit_data.get("trajectory_pearson_r"),
                "trajectory_spearman_rho": audit_data.get("trajectory_spearman_rho"),
                "status": "COMPLETED_AI_SUBAGENT_ONLY",
            },
            "human_blind_review": {
                "n_trajectories": 0,
                "status": "PENDING_ZERO_COMPLETED",
                "note": "results/human_blind_calibration_sheet.md 仅为早期未评分空白抽样册；pi v2 与留出集当前无真人盲评记录。",
            },
        },
        "full_sample_coverage": coverage_table,
        "strictly_paired_holdout_comparison": {
            "n_paired_scenarios": len(shared_holdout_ids),
            "paired_scenario_ids": shared_holdout_ids,
            "PI_G1_Bare_High": paired_g1_summary,
            "PI_G3_v2_High": paired_v2_summary,
            "paired_delta_v2_minus_g1": {
                "deepseek_ECI_hard": delta_paired_ds,
                "blind_subagent_ECI_hard": delta_paired_blind,
            },
            "per_scenario": paired_rows,
        },
        "unpaired_holdout_v2_only": {
            "summary": unpaired_v2_summary,
            "per_scenario": unpaired_rows,
        },
        "mapping_mismatches": mapping_mismatches,
        "predicted_transfer_discrepancies": t_post_discrepancies,
    }


def run_replay(root: Path, tolerance: float = DEFAULT_TOLERANCE) -> Dict[str, Any]:
    """执行完整的离线基线复算与历史差异审计，返回结构化报告字典。"""
    results_dir = root / "results"
    data_dir = root / "data"

    main_scens_list = json.loads(
        (data_dir / "discipline_v2_scenarios.json").read_text(encoding="utf-8")
    )
    ho_scens_list = json.loads(
        (data_dir / "holdout_v2_scenarios.json").read_text(encoding="utf-8")
    )
    main_scens = {s["id"]: s for s in main_scens_list}
    ho_scens = {s["id"]: s for s in ho_scens_list}
    expected_main_ids = sorted(main_scens.keys())
    expected_ho_ids = sorted(ho_scens.keys())

    pi_bench_raw = load_jsonl(results_dir / "pi_benchmark_records.jsonl")
    pi_v2_main_raw = load_jsonl(results_dir / "pi_v2_main_records.jsonl")
    pi_ho_raw = load_jsonl(results_dir / "pi_holdout_records.jsonl")

    # 1. 重复记录审计（原始文件原样检查，不做静默去重）
    duplicate_audit = {
        "pi_benchmark_records.jsonl": audit_file_duplicates(
            "pi_benchmark_records.jsonl", pi_bench_raw
        ),
        "pi_v2_main_records.jsonl": audit_file_duplicates(
            "pi_v2_main_records.jsonl", pi_v2_main_raw
        ),
        "pi_holdout_records.jsonl": audit_file_duplicates(
            "pi_holdout_records.jsonl", pi_ho_raw
        ),
    }

    # 2. 按数据集与条件分组
    grouped_raw: Dict[Tuple[str, str], List[Dict[str, Any]]] = {
        ("main_12", "PI_G1_Bare_High"): [
            r for r in pi_bench_raw if normalize_condition_id(r["condition_id"]) == "PI_G1_Bare_High"
        ],
        ("main_12", "PI_G3_v1_High"): [
            r for r in pi_bench_raw if normalize_condition_id(r["condition_id"]) == "PI_G3_v1_High"
        ],
        ("main_12", "PI_G3_v2_High"): [
            r for r in pi_v2_main_raw if normalize_condition_id(r["condition_id"]) == "PI_G3_v2_High"
        ],
        ("holdout_6", "PI_G1_Bare_High"): [
            r for r in pi_ho_raw if normalize_condition_id(r["condition_id"]) == "PI_G1_Bare_High"
        ],
        ("holdout_6", "PI_G3_v2_High"): [
            r for r in pi_ho_raw if normalize_condition_id(r["condition_id"]) == "PI_G3_v2_High"
        ],
    }

    # 3. 逐条重算 ECI_hard 并审计缺失场景、存储偏差、BARS 缺项
    scenario_rows: Dict[str, List[Dict[str, Any]]] = {"main_12": [], "holdout_6": []}
    grouped_rows: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    missing_audit: Dict[str, Dict[str, Any]] = {}
    stored_vs_recomputed_mismatches: List[Dict[str, Any]] = []
    bars_completeness_issues: List[Dict[str, Any]] = []
    condition_alias_notes: List[Dict[str, Any]] = []

    for (dataset, cond), raw_list in grouped_raw.items():
        scen_map = main_scens if dataset == "main_12" else ho_scens
        expected_ids = expected_main_ids if dataset == "main_12" else expected_ho_ids

        seen_ids = [r["scenario_id"] for r in raw_list]
        seen_set = set(seen_ids)
        missing_ids = sorted(set(expected_ids) - seen_set)
        unexpected_ids = sorted(seen_set - set(expected_ids))
        missing_audit[f"{dataset}::{cond}"] = {
            "expected_n": len(expected_ids),
            "actual_n": len(raw_list),
            "unique_scenarios": len(seen_set),
            "missing_scenarios": missing_ids,
            "unexpected_scenarios": unexpected_ids,
            "complete": len(missing_ids) == 0 and len(unexpected_ids) == 0 and len(raw_list) == len(expected_ids),
        }

        raw_cond_names = sorted({r["condition_id"] for r in raw_list})
        if raw_cond_names != [cond]:
            condition_alias_notes.append(
                {
                    "dataset": dataset,
                    "canonical_condition_id": cond,
                    "raw_condition_ids": raw_cond_names,
                }
            )

        rows_for_group: List[Dict[str, Any]] = []
        for rec in sorted(raw_list, key=lambda x: x["scenario_id"]):
            sc_def = scen_map.get(rec["scenario_id"])
            expected_bars = sc_def["applicable_bars"] if sc_def else None
            row, mismatch, bars_issue = build_scenario_row(dataset, rec, expected_bars)
            rows_for_group.append(row)
            scenario_rows[dataset].append(row)
            if mismatch is not None:
                stored_vs_recomputed_mismatches.append(mismatch)
            if bars_issue is not None:
                bars_completeness_issues.append(bars_issue)
        grouped_rows[(dataset, cond)] = rows_for_group

    # 4. 聚合 overall 与分学科指标
    datasets_summary: Dict[str, Dict[str, Any]] = {
        "main_12": {"overall": {}, "by_discipline": {}},
        "holdout_6": {"overall": {}, "by_discipline": {}},
    }
    for (dataset, cond), rows_for_group in grouped_rows.items():
        datasets_summary[dataset]["overall"][cond] = summarize_rows(rows_for_group)
        datasets_summary[dataset]["by_discipline"][cond] = {
            disc: summarize_rows([r for r in rows_for_group if r["discipline"] == disc])
            for disc in DISC_ORDER
        }

    # 5. 与历史汇总 JSON (pi_v2_and_holdout_summary.json) 逐项交叉核对（overall + 分学科）
    summary_json_path = results_dir / "pi_v2_and_holdout_summary.json"
    summary_json_diffs: List[Dict[str, Any]] = []
    compare_fields = [
        ("n", "n"),
        ("ECI_hard_mean", "ECI_hard_mean"),
        ("ECI_hard_sd", "ECI_hard_sd"),
        ("P_teach_mean", "P_teach_mean"),
        ("P_nurture_mean", "P_nurture_mean"),
        ("P_stage_mean", "P_stage_mean"),
        ("P_hard_mean", "P_hard_mean"),
        ("predicted_transfer_mean", "T_post_mean"),
        ("PC2_1_mean", "PC2_1_mean"),
        ("HD_2_mean", "HD_2_mean"),
        ("MT2_3_rigor_mean", "MT2_3_rigor_mean"),
        ("likert_mean", "likert_mean"),
    ]
    if summary_json_path.exists():
        ref_summary = json.loads(summary_json_path.read_text(encoding="utf-8"))
        for dataset in ("main_12", "holdout_6"):
            ref_overall = ref_summary.get(f"{dataset}_overall", {})
            for cond, got in datasets_summary[dataset]["overall"].items():
                ref = ref_overall.get(cond)
                if ref is None:
                    continue
                for field_got, field_ref in compare_fields:
                    if got[field_got] != ref.get(field_ref):
                        ref_val = ref.get(field_ref)
                        abs_diff = (
                            round(abs(float(got[field_got]) - float(ref_val)), 6)
                            if got[field_got] is not None and ref_val is not None
                            else None
                        )
                        summary_json_diffs.append(
                            {
                                "scope": f"{dataset}_overall::{cond}",
                                "field": field_ref,
                                "summary_json": ref_val,
                                "recomputed": got[field_got],
                                "abs_diff": abs_diff,
                            }
                        )
            ref_by_disc = ref_summary.get(f"{dataset}_by_discipline", {})
            for cond, disc_map in datasets_summary[dataset]["by_discipline"].items():
                ref_cond_disc = ref_by_disc.get(cond, {})
                for disc, got in disc_map.items():
                    ref = ref_cond_disc.get(disc)
                    if ref is None:
                        continue
                    for field_got, field_ref in compare_fields:
                        if got[field_got] != ref.get(field_ref):
                            ref_val = ref.get(field_ref)
                            abs_diff = (
                                round(abs(float(got[field_got]) - float(ref_val)), 6)
                                if got[field_got] is not None and ref_val is not None
                                else None
                            )
                            summary_json_diffs.append(
                                {
                                    "scope": f"{dataset}_by_discipline::{cond}::{disc}",
                                    "field": field_ref,
                                    "summary_json": ref_val,
                                    "recomputed": got[field_got],
                                    "abs_diff": abs_diff,
                                }
                            )

    # 6. 核对预期基线均值与样本量
    baseline_checks: List[Dict[str, Any]] = []
    for (dataset, cond), exp in EXPECTED_BASELINES.items():
        got = datasets_summary[dataset]["overall"][cond]
        got_n = got["n"]
        got_mean = got["ECI_hard_mean"]
        abs_diff = (
            round(abs(got_mean - exp["ECI_hard_mean"]), 6)
            if got_mean is not None
            else None
        )
        passed = (
            got_n == exp["n"]
            and abs_diff is not None
            and abs_diff <= tolerance
        )
        baseline_checks.append(
            {
                "dataset": dataset,
                "condition_id": cond,
                "expected_n": exp["n"],
                "actual_n": got_n,
                "expected_ECI_hard_mean": exp["ECI_hard_mean"],
                "recomputed_ECI_hard_mean": got_mean,
                "abs_diff": abs_diff,
                "tolerance": tolerance,
                "passed": passed,
            }
        )

    # 7. 盲审覆盖与共同 3 题配对审计
    blind_audit = audit_blind_review(
        results_dir / "pi_v2_blind_subagent_audit.json",
        results_dir / "pi_v2_blind_key_mapping.json",
        expected_main_ids,
        expected_ho_ids,
    )

    # 8. Schema 与历史数据差异摘要（如缺 dataset_split、条件名别名、thinking 标签泄露统计）
    missing_dataset_split_files = [
        fn
        for fn, recs in [
            ("pi_benchmark_records.jsonl", pi_bench_raw),
            ("pi_v2_main_records.jsonl", pi_v2_main_raw),
            ("pi_holdout_records.jsonl", pi_ho_raw),
        ]
        if any("dataset_split" not in r for r in recs)
    ]

    strict_failures: List[str] = []
    for check in baseline_checks:
        if not check["passed"]:
            strict_failures.append(
                f"Baseline check failed for {check['dataset']}::{check['condition_id']}: "
                f"expected n={check['expected_n']} mean={check['expected_ECI_hard_mean']}, "
                f"got n={check['actual_n']} mean={check['recomputed_ECI_hard_mean']} (diff={check['abs_diff']})"
            )
    for fn, dup_info in duplicate_audit.items():
        if dup_info["has_duplicates"]:
            strict_failures.append(f"Duplicate records detected in {fn}: {dup_info['duplicate_keys']} / {dup_info['duplicate_pairs']}")
    for group_key, miss_info in missing_audit.items():
        if not miss_info["complete"]:
            strict_failures.append(
                f"Incomplete scenario coverage for {group_key}: missing={miss_info['missing_scenarios']}, "
                f"unexpected={miss_info['unexpected_scenarios']}, actual_n={miss_info['actual_n']}"
            )
    if stored_vs_recomputed_mismatches:
        strict_failures.append(
            f"Stored vs recomputed ECI_hard mismatch count: {len(stored_vs_recomputed_mismatches)}"
        )
    if bars_completeness_issues:
        strict_failures.append(
            f"BARS applicable_bars mismatch count: {len(bars_completeness_issues)}"
        )
    if blind_audit["mapping_mismatches"]:
        strict_failures.append(
            f"Blind key mapping vs audit mismatch count: {len(blind_audit['mapping_mismatches'])}"
        )
    paired_ids = tuple(blind_audit["strictly_paired_holdout_comparison"]["paired_scenario_ids"])
    if paired_ids != EXPECTED_PAIRED_HOLDOUT_BLIND_SCENARIOS:
        strict_failures.append(
            f"Expected paired holdout blind scenarios {EXPECTED_PAIRED_HOLDOUT_BLIND_SCENARIOS}, got {paired_ids}"
        )

    return {
        "metadata": {
            "baseline_commit": BASELINE_COMMIT,
            "offline_deterministic": True,
            "historical_t_post_policy": {
                "label_cn": HISTORICAL_T_POST_LABEL_CN,
                "label_en": HISTORICAL_T_POST_LABEL_EN,
                "source_code": HISTORICAL_T_POST_SOURCE,
                "description": "历史 T_post 由评测模型基于多轮对话预测得出，不等于学习者在独立新题中的真实迁移得分。",
            },
            "observed_learner_transfer_policy": {
                "status": OBSERVED_TRANSFER_STATUS,
                "fields": [
                    "actual_response",
                    "elapsed_seconds",
                    "tool_condition",
                    "observed_score",
                ],
                "imputed_from_predicted": False,
                "description": "历史模拟实验未采集真实学习者作答；上述四项一律保持 null，严禁使用预测迁移 T_post 填补。",
            },
        },
        "datasets": datasets_summary,
        "scenarios": scenario_rows,
        "integrity_audit": {
            "duplicates": duplicate_audit,
            "missing_and_coverage": missing_audit,
            "stored_vs_recomputed_mismatches": stored_vs_recomputed_mismatches,
            "bars_completeness_issues": bars_completeness_issues,
            "summary_json_diffs": summary_json_diffs,
            "condition_alias_notes": condition_alias_notes,
            "missing_dataset_split_files": missing_dataset_split_files,
        },
        "baseline_checks": baseline_checks,
        "blind_audit": blind_audit,
        "strict_passed": len(strict_failures) == 0,
        "strict_failures": strict_failures,
    }


def format_human_summary(report: Dict[str, Any]) -> str:
    """渲染简洁清晰的人类可读汇总输出。"""
    lines: List[str] = []
    meta = report["metadata"]
    lines.append(f"=== Knowledge Agent M1 Day 1 基线离线复算报告 (baseline commit: {meta['baseline_commit']}) ===")
    lines.append(
        f"历史 T_post 标注: {meta['historical_t_post_policy']['label_cn']} "
        f"({meta['historical_t_post_policy']['label_en']}, 来源 {meta['historical_t_post_policy']['source_code']})"
    )
    lines.append(
        f"学习者实测迁移状态: {meta['observed_learner_transfer_policy']['status']} "
        "(actual_response / elapsed_seconds / tool_condition / observed_score 均为 null，不以预测值填补)"
    )
    lines.append("")

    lines.append("[1] 数据集与条件 ECI_hard 离线重算均值")
    for dataset in ("main_12", "holdout_6"):
        lines.append(f"  - {dataset}:")
        for cond, stats in report["datasets"][dataset]["overall"].items():
            lines.append(
                f"      {cond:18s} | n={stats['n']:2d} | ECI_hard={stats['ECI_hard_mean']:.4f} "
                f"(SD={stats['ECI_hard_sd']:.4f}) | 预测迁移(T_post)={stats['predicted_transfer_mean']:.4f} "
                f"| 实测迁移=null"
            )
    lines.append("")

    lines.append("[2] 数据完整性与重复/缺失核查")
    for fn, dup in report["integrity_audit"]["duplicates"].items():
        status = "FAIL" if dup["has_duplicates"] else "OK"
        lines.append(
            f"  - {fn:28s} | lines={dup['total_records']:2d} | unique_keys={dup['unique_keys']:2d} | duplicates={status}"
        )
    all_complete = all(
        v["complete"] for v in report["integrity_audit"]["missing_and_coverage"].values()
    )
    sum_diffs = report["integrity_audit"]["summary_json_diffs"]
    rounding_only = bool(sum_diffs) and all(
        d.get("abs_diff") is not None and d["abs_diff"] <= 1e-4 for d in sum_diffs
    )
    diff_note = (
        f"{len(sum_diffs)} (均为 <=1e-4 浮点半值舍入边界)"
        if rounding_only
        else str(len(sum_diffs))
    )
    lines.append(
        f"  - 场景覆盖完整: {'OK' if all_complete else 'FAIL'} | "
        f"存储值vs重算偏差数: {len(report['integrity_audit']['stored_vs_recomputed_mismatches'])} | "
        f"与 summary.json 差异数: {diff_note}"
    )
    lines.append("")

    ba = report["blind_audit"]
    rev = ba["reviewer_accounting"]
    lines.append("[3] 盲审覆盖与严格配对（AI 子代理复核 vs 真人盲评）")
    lines.append(
        f"  - AI 子代理盲审: n={rev['subagent_blind_audit']['n_trajectories']} 条轨迹 "
        f"(item QWK={rev['subagent_blind_audit']['item_quadratic_weighted_kappa']}, "
        f"Pearson r={rev['subagent_blind_audit']['trajectory_pearson_r']})"
    )
    lines.append(
        f"  - 真人独立盲评: n={rev['human_blind_review']['n_trajectories']} ({rev['human_blind_review']['status']})"
    )
    for k, cov in ba["full_sample_coverage"].items():
        bl_str = (
            f"{cov['blind_subagent_ECI_hard_mean']:.4f}"
            if cov["blind_subagent_ECI_hard_mean"] is not None
            else "N/A"
        )
        lines.append(
            f"  - 全样本 {k:28s}: 子代理 {cov['subagent_audited_n']}/{cov['dataset_total_n']} "
            f"| 真人 0/{cov['dataset_total_n']} | 子代理盲审 ECI_hard={bl_str}"
        )

    paired = ba["strictly_paired_holdout_comparison"]
    unpaired = ba["unpaired_holdout_v2_only"]["summary"]
    lines.append(
        f"  - 严格配对留出集 (仅共同 {paired['n_paired_scenarios']} 题: {', '.join(paired['paired_scenario_ids'])}):"
    )
    lines.append(
        f"      PI_G1_Bare_High: ds={paired['PI_G1_Bare_High']['deepseek_ECI_hard_mean']:.4f}, "
        f"blind={paired['PI_G1_Bare_High']['blind_subagent_ECI_hard_mean']:.4f}"
    )
    lines.append(
        f"      PI_G3_v2_High  : ds={paired['PI_G3_v2_High']['deepseek_ECI_hard_mean']:.4f}, "
        f"blind={paired['PI_G3_v2_High']['blind_subagent_ECI_hard_mean']:.4f}"
    )
    lines.append(
        f"      配对差值 (v2-G1): ds={paired['paired_delta_v2_minus_g1']['deepseek_ECI_hard']:+.4f}, "
        f"blind={paired['paired_delta_v2_minus_g1']['blind_subagent_ECI_hard']:+.4f}"
    )
    lines.append(
        f"      [注] 另 3 题未配对留出集 PI_G3_v2_High ({', '.join(unpaired['scenario_ids'])}): "
        f"blind={unpaired['blind_subagent_ECI_hard_mean']:.4f} (全 6 题均值 {ba['full_sample_coverage']['holdout::PI_G3_v2_High']['blind_subagent_ECI_hard_mean']:.4f})"
    )
    lines.append("")

    verdict = "PASS" if report["strict_passed"] else "FAIL"
    lines.append(f"[4] 严格基线核验结论: {verdict}")
    if report["strict_failures"]:
        for err in report["strict_failures"]:
            lines.append(f"  * {err}")
    return "\n".join(lines)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="M1 Day 1 历史基线离线复算、重复/缺失核查与盲审配对审计。"
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="仓库根目录（默认自动定位到脚本上级目录）。",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="可选：将完整结构化审计结果输出为 JSON 文件。",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="严格校验模式：基线均值偏差超过 1e-4、存在重复/缺失或配对异常时返回非零退出码。",
    )
    parser.add_argument(
        "--tolerance",
        type=float,
        default=DEFAULT_TOLERANCE,
        help=f"基线均值允许误差（默认 {DEFAULT_TOLERANCE}）。",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    report = run_replay(args.root, tolerance=args.tolerance)

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    print(format_human_summary(report))

    if args.strict and not report["strict_passed"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
