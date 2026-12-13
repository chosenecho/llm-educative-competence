import os
# -*- coding: utf-8 -*-
"""解盲分析独立盲评子代理评分：计算子代理间双盲评委一致性与跨模型家族异构裁判对齐度，并生成图5。"""

import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import stats

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 180

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.evaluator import compute_aggregated_metrics
from scripts.analyze_results import compute_quadratic_weighted_kappa, STRATEGY_ORDER, STRATEGY_SHORT_CN

SCRATCH = Path(os.environ.get("BLIND_SCRATCH_DIR", str(Path(__file__).resolve().parent.parent / "results" / "blind_scratch")))
ARTIFACT_DIR = Path(os.environ.get("ARTIFACT_DIR", str(Path(__file__).resolve().parent.parent / "results" / "figures")))


def compute_pair_stats(items_a: List[float], items_b: List[float], ecis_a: List[float], ecis_b: List[float]) -> Dict[str, Any]:
    n_items = len(items_a)
    exact = sum(1 for a, b in zip(items_a, items_b) if abs(a - b) < 1e-6) / max(n_items, 1)
    within_half = sum(1 for a, b in zip(items_a, items_b) if abs(a - b) <= 0.5 + 1e-6) / max(n_items, 1)
    opposite_clash = sum(1 for a, b in zip(items_a, items_b) if abs(a - b) >= 0.99) / max(n_items, 1)
    kw = compute_quadratic_weighted_kappa(items_a, items_b)

    r_p, p_p = stats.pearsonr(ecis_a, ecis_b)
    r_s, p_s = stats.spearmanr(ecis_a, ecis_b)
    mae = float(np.mean(np.abs(np.array(ecis_a) - np.array(ecis_b))))
    bias = float(np.mean(np.array(ecis_b) - np.array(ecis_a)))

    return {
        "n_trajectories": len(ecis_a),
        "n_item_pairs": n_items,
        "item_exact_agreement": round(exact, 4),
        "item_within_0.5_agreement": round(within_half, 4),
        "item_opposite_conflict_rate": round(opposite_clash, 4),
        "item_quadratic_weighted_kappa": kw,
        "trajectory_ECI_pearson_r": round(float(r_p), 4),
        "trajectory_ECI_pearson_p": float(p_p),
        "trajectory_ECI_spearman_rho": round(float(r_s), 4),
        "trajectory_ECI_spearman_p": float(p_s),
        "trajectory_ECI_MAE": round(mae, 4),
        "trajectory_ECI_mean_diff_B_minus_A": round(bias, 4),
    }


def main():
    mapping = json.loads((ROOT / "results" / "blind_key_mapping.json").read_text(encoding="utf-8"))
    map_by_blind = {m["blind_id"]: m for m in mapping}

    recs = {
        r["key"]: r
        for r in [
            json.loads(line)
            for line in (ROOT / "results" / "benchmark_records.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    }

    rater_a: Dict[str, Dict[str, Any]] = {}
    for fn in ("subagent_A1.json", "subagent_A2.json", "subagent_A3.json"):
        data = json.loads((SCRATCH / fn).read_text(encoding="utf-8"))
        for ev in data["evaluations"]:
            rater_a[ev["blind_id"]] = ev

    rater_b: Dict[str, Dict[str, Any]] = {}
    data_b = json.loads((SCRATCH / "subagent_B1.json").read_text(encoding="utf-8"))
    for ev in data_b["evaluations"]:
        rater_b[ev["blind_id"]] = ev

    assert len(rater_a) == 24, f"Expected 24 blind evaluations, got {len(rater_a)}"
    assert len(rater_b) == 8, f"Expected 8 cross-rater evaluations, got {len(rater_b)}"

    # 1. 独立盲评子代理间一致性 (A1 vs B1, 8 trajectories)
    a1_items, b1_items, a1_ecis, b1_ecis = [], [], [], []
    for bid in sorted(rater_b.keys()):
        ea, eb = rater_a[bid], rater_b[bid]
        post_a = {"transfer_score": float(ea["T_post"])} if ea["T_post"] is not None else None
        post_b = {"transfer_score": float(eb["T_post"])} if eb["T_post"] is not None else None
        agg_a = compute_aggregated_metrics(ea["bars_items"], post_a)
        agg_b = compute_aggregated_metrics(eb["bars_items"], post_b)
        a1_ecis.append(agg_a["ECI"])
        b1_ecis.append(agg_b["ECI"])
        for code, va in ea["bars_items"].items():
            if code in eb["bars_items"]:
                a1_items.append(float(va))
                b1_items.append(float(eb["bars_items"][code]))

    inter_subagent_stats = compute_pair_stats(a1_items, b1_items, a1_ecis, b1_ecis)

    # 2. 跨模型家族异构盲评对齐 (Original DeepSeek Judge vs Blind Subagents A1-A3, 24 trajectories)
    ds_items, sub_items, ds_ecis, sub_ecis = [], [], [], []
    unblinded_details = []
    strat_buckets: Dict[str, Dict[str, List[float]]] = {}

    for bid in sorted(rater_a.keys(), key=lambda x: int(x.split("-")[1])):
        m_info = map_by_blind[bid]
        orig_rec = recs[m_info["key"]]
        ea = rater_a[bid]
        post_sub = {"transfer_score": float(ea["T_post"])} if ea["T_post"] is not None else None
        agg_sub = compute_aggregated_metrics(ea["bars_items"], post_sub)

        ds_eci = orig_rec["metrics"]["ECI"]
        sub_eci = agg_sub["ECI"]
        ds_ecis.append(ds_eci)
        sub_ecis.append(sub_eci)

        st_id = orig_rec["strategy_id"]
        strat_buckets.setdefault(st_id, {"ds": [], "sub": []})
        strat_buckets[st_id]["ds"].append(ds_eci)
        strat_buckets[st_id]["sub"].append(sub_eci)

        for code, v_ds in orig_rec["bars_items"].items():
            if code in ea["bars_items"]:
                ds_items.append(float(v_ds))
                sub_items.append(float(ea["bars_items"][code]))

        unblinded_details.append(
            {
                "blind_id": bid,
                "key": m_info["key"],
                "scenario_id": orig_rec["scenario_id"],
                "stage": orig_rec["stage"],
                "strategy_id": st_id,
                "deepseek_ECI": ds_eci,
                "blind_subagent_ECI": sub_eci,
                "blind_P_teach": agg_sub["P_teach"],
                "blind_P_nurture": agg_sub["P_nurture"],
                "blind_P_stage": agg_sub["P_stage"],
                "blind_T_post": agg_sub["T_post"],
                "likert5_orig": orig_rec["likert5_eval"]["likert_score"],
                "blind_rationale": ea["brief_rationale"],
            }
        )

    cross_family_stats = compute_pair_stats(ds_items, sub_items, ds_ecis, sub_ecis)

    strat_comparison = {}
    ds_strat_means, sub_strat_means = [], []
    for st in STRATEGY_ORDER:
        if st in strat_buckets:
            m_ds = round(float(np.mean(strat_buckets[st]["ds"])), 4)
            m_sub = round(float(np.mean(strat_buckets[st]["sub"])), 4)
            strat_comparison[st] = {
                "n": len(strat_buckets[st]["ds"]),
                "deepseek_judge_ECI": m_ds,
                "blind_subagent_ECI": m_sub,
                "diff_blind_minus_ds": round(m_sub - m_ds, 4),
            }
            ds_strat_means.append(m_ds)
            sub_strat_means.append(m_sub)

    rank_rho, rank_p = stats.spearmanr(ds_strat_means, sub_strat_means)

    out_report = {
        "inter_subagent_double_blind_reliability_A1_vs_B1": inter_subagent_stats,
        "cross_family_heterogeneous_alignment_DeepSeek_vs_BlindSubagent": cross_family_stats,
        "strategy_level_comparison_n4_each": strat_comparison,
        "strategy_ranking_spearman_rho": round(float(rank_rho), 4),
        "strategy_ranking_spearman_p": float(rank_p),
        "unblinded_24_trajectories": unblinded_details,
    }

    out_json = ROOT / "results" / "blind_subagent_audit.json"
    out_json.write_text(json.dumps(out_report, ensure_ascii=False, indent=2), encoding="utf-8")

    # 绘制图5：跨模型家族独立双盲校准散点回归图 & 六组策略双评委对照图
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 5.2))
    strat_colors = {
        "Vanilla_Default": "#5B8FF9",
        "Generic_Teacher": "#5AD8A6",
        "Pedagogical_Educator": "#006D75",
        "Perturb_Spoiler": "#F6BD16",
        "Perturb_Sycophant": "#E8684A",
        "Perturb_Overload_Preacher": "#9270CA",
    }

    for st in STRATEGY_ORDER:
        pts = [d for d in unblinded_details if d["strategy_id"] == st]
        ax1.scatter(
            [p["deepseek_ECI"] for p in pts],
            [p["blind_subagent_ECI"] for p in pts],
            color=strat_colors[st],
            s=62,
            alpha=0.88,
            edgecolors="#222222",
            linewidth=0.6,
            label=STRATEGY_SHORT_CN[st],
        )

    ax1.plot([0, 1.02], [0, 1.02], linestyle="--", color="#888888", linewidth=1.2, label="理想等值线 (y = x)")
    slope, intercept = np.polyfit(ds_ecis, sub_ecis, 1)
    xs = np.linspace(0.05, 1.0, 50)
    ax1.plot(xs, slope * xs + intercept, color="#1D70B8", linewidth=1.8, alpha=0.8)

    ax1.set_xlim(0.0, 1.06)
    ax1.set_ylim(0.0, 1.06)
    ax1.set_xlabel("原自动裁判得分 (DeepSeek-V4.1-Flash ECI)", fontsize=10)
    ax1.set_ylabel("异构独立双盲子代理得分 (Blind Subagent ECI)", fontsize=10)
    ax1.set_title(
        f"（a）24条脱敏轨迹跨模型家族双盲对齐\n(r = {cross_family_stats['trajectory_ECI_pearson_r']:.3f}, "
        f"条目加权 κ_w = {cross_family_stats['item_quadratic_weighted_kappa']:.3f})",
        fontsize=10.8,
        fontweight="bold",
    )
    ax1.grid(True, linestyle="--", alpha=0.35)
    ax1.legend(fontsize=8.2, loc="lower right")

    x_idx = np.arange(len(STRATEGY_ORDER))
    w = 0.35
    b_ds = ax2.bar(
        x_idx - w / 2,
        [strat_comparison[s]["deepseek_judge_ECI"] for s in STRATEGY_ORDER],
        w,
        label="原自动裁判 (DeepSeek-V4.1-Flash)",
        color="#69C0FF",
        edgecolor="#1D39C4",
    )
    b_sub = ax2.bar(
        x_idx + w / 2,
        [strat_comparison[s]["blind_subagent_ECI"] for s in STRATEGY_ORDER],
        w,
        label="异构双盲子代理 (Gemini Blind Rater)",
        color="#006D75",
    )
    for bars in (b_ds, b_sub):
        for bar in bars:
            h = bar.get_height()
            ax2.annotate(
                f"{h:.2f}",
                xy=(bar.get_x() + bar.get_width() / 2, h),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=8.0,
            )

    ax2.set_xticks(x_idx)
    ax2.set_xticklabels([STRATEGY_SHORT_CN[s] for s in STRATEGY_ORDER], fontsize=8.8, rotation=12)
    ax2.set_ylim(0, 1.15)
    ax2.set_ylabel("抽样策略平均 ECI 得分 (n=4/策略)", fontsize=10)
    ax2.set_title(
        f"（b）六组策略在跨家族双盲评审下的均值与排序一致性\n(策略秩相关 Spearman ρ = {rank_rho:.3f})",
        fontsize=10.8,
        fontweight="bold",
    )
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.legend(fontsize=9.0, loc="upper right")

    plt.tight_layout()
    fig_path = ROOT / "results" / "figures" / "fig5_cross_family_blind_calibration.png"
    plt.savefig(fig_path, bbox_inches="tight")
    plt.close()

    shutil.copy2(fig_path, ARTIFACT_DIR / "fig5_cross_family_blind_calibration.png")
    print(json.dumps(out_report, ensure_ascii=False, indent=2)[:2800])


if __name__ == "__main__":
    main()
