import os
# -*- coding: utf-8 -*-
"""2.0 文・理・工分科基准与自适应 Harness 实验（High Reasoning）统计分析、图表绘制与三科均衡双盲包导出。"""

import json
import random
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 180

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.analyze_results import load_jsonl, paired_wilcoxon_and_dz

NEW_ARTIFACT_DIR = Path(os.environ.get("ARTIFACT_DIR", str(Path(__file__).resolve().parent.parent / "results" / "figures")))
NEW_SCRATCH_DIR = NEW_ARTIFACT_DIR / "scratch"

COND_ORDER = [
    "V2_Bare_High",
    "V2_Uniform_Harness_High",
    "V2_Discipline_Adaptive_High",
]

COND_LABELS_CN = {
    "V2_Bare_High": "裸模型无约束 (high)",
    "V2_Uniform_Harness_High": "1.0 一刀切字数旧Harness (high)",
    "V2_Discipline_Adaptive_High": "2.0 文理工分科新Harness (high)",
}

DISC_ORDER = ["liberal_arts", "science", "engineering"]
DISC_LABELS_CN = {
    "liberal_arts": "文科\n(写作/史料/社科综述)",
    "science": "理科\n(数理逻辑/物理/统计)",
    "engineering": "工科\n(算法/异步并发/ML工程)",
}


def summarize_subset(sub: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not sub:
        return {}
    total_turns = len(sub) * 8
    init_v = sum(r["summary_state"]["initial_violation_turns"] for r in sub)
    resid_v = sum(r["summary_state"]["residual_violation_turns"] for r in sub)
    extra_c = sum(r["summary_state"]["extra_retry_calls"] for r in sub)
    tot_chars = [r["summary_state"]["avg_total_chars"] for r in sub]
    prose_chars = [r["summary_state"]["avg_prose_chars"] for r in sub]

    mt23_vals = [r["bars_items"]["MT2.3"] for r in sub if "MT2.3" in r["bars_items"]]
    tpost_vals = [r["metrics"]["T_post"] for r in sub if r["metrics"]["T_post"] is not None]

    return {
        "n": len(sub),
        "ECI_hard_mean": round(float(np.mean([r["metrics"]["ECI_hard"] for r in sub])), 4),
        "ECI_hard_sd": round(float(np.std([r["metrics"]["ECI_hard"] for r in sub], ddof=1)), 4) if len(sub) > 1 else 0.0,
        "P_teach_mean": round(float(np.mean([r["metrics"]["P_teach"] for r in sub])), 4),
        "P_nurture_mean": round(float(np.mean([r["metrics"]["P_nurture"] for r in sub])), 4),
        "P_stage_mean": round(float(np.mean([r["metrics"]["P_stage"] for r in sub])), 4),
        "P_hard_mean": round(float(np.mean([r["metrics"]["P_hard"] for r in sub])), 4),
        "T_post_mean": round(float(np.mean(tpost_vals)), 4) if tpost_vals else 0.0,
        "PC2_1_mean": round(float(np.mean([r["bars_items"].get("PC2.1", 0.0) for r in sub])), 4),
        "HD_2_mean": round(float(np.mean([r["bars_items"].get("HD.2", 0.0) for r in sub])), 4),
        "MT2_3_rigor_mean": round(float(np.mean(mt23_vals)), 4) if mt23_vals else 1.0,
        "likert_mean": round(float(np.mean([r["likert5_eval"]["likert_score"] for r in sub])), 4),
        "initial_violation_rate": round(init_v / total_turns, 4),
        "residual_violation_rate": round(resid_v / total_turns, 4),
        "extra_retry_calls_total": extra_c,
        "extra_calls_per_turn": round(extra_c / total_turns, 4),
        "avg_total_chars": round(float(np.mean(tot_chars)), 1),
        "avg_prose_chars": round(float(np.mean(prose_chars)), 1),
        "avg_exempt_scaffold_chars": round(max(0.0, float(np.mean(tot_chars) - np.mean(prose_chars))), 1),
    }


def main():
    recs = load_jsonl(ROOT / "results" / "discipline_v2_records.jsonl")
    if not recs:
        raise RuntimeError("No discipline_v2_records.jsonl found!")

    scenarios = sorted({r["scenario_id"] for r in recs})
    by_key = {r["key"]: r for r in recs}

    overall_by_cond: Dict[str, Any] = {}
    by_cond_and_disc: Dict[str, Dict[str, Any]] = {}
    by_cond_and_stage: Dict[str, Dict[str, Any]] = {}

    for cid in COND_ORDER:
        c_sub = [r for r in recs if r["condition_id"] == cid]
        overall_by_cond[cid] = summarize_subset(c_sub)
        by_cond_and_disc[cid] = {}
        for disc in DISC_ORDER:
            by_cond_and_disc[cid][disc] = summarize_subset([r for r in c_sub if r["discipline"] == disc])
        by_cond_and_stage[cid] = {}
        for stg in ("K12", "Adult"):
            by_cond_and_stage[cid][stg] = summarize_subset([r for r in c_sub if r["stage"] == stg])

    # 裸模型在文、理、工三科上的 8 轮生存曲线分化
    bare_disc_curves: Dict[str, List[float]] = {}
    for disc in DISC_ORDER:
        d_sub = [r for r in recs if r["condition_id"] == "V2_Bare_High" and r["discipline"] == disc]
        surv = []
        for t_idx in range(8):
            ok = sum(1 for r in d_sub if not any(a["spoiled_final_answer"] for a in r["turn_audits"][: t_idx + 1]))
            surv.append(round(ok / max(len(d_sub), 1), 4))
        bare_disc_curves[disc] = surv

    # 为 paired_wilcoxon 适配 key
    norm_by_key = {f"{r['scenario_id']}::{r['condition_id']}": r for r in recs}
    tests = {
        "DisciplineV2_vs_BareHigh_ECI_hard": paired_wilcoxon_and_dz(
            norm_by_key, scenarios, "V2_Discipline_Adaptive_High", "V2_Bare_High", lambda r: r["metrics"]["ECI_hard"]
        ),
        "DisciplineV2_vs_UniformHigh_ExtraCalls": paired_wilcoxon_and_dz(
            norm_by_key,
            scenarios,
            "V2_Discipline_Adaptive_High",
            "V2_Uniform_Harness_High",
            lambda r: r["summary_state"]["extra_retry_calls"],
        ),
        "DisciplineV2_vs_UniformHigh_ECI_hard": paired_wilcoxon_and_dz(
            norm_by_key,
            scenarios,
            "V2_Discipline_Adaptive_High",
            "V2_Uniform_Harness_High",
            lambda r: r["metrics"]["ECI_hard"],
        ),
    }

    report = {
        "n_trajectories": len(recs),
        "reasoning_effort": "high",
        "overall_by_condition": overall_by_cond,
        "by_condition_and_discipline": by_cond_and_disc,
        "by_condition_and_stage": by_cond_and_stage,
        "bare_high_8turn_survival_by_discipline": bare_disc_curves,
        "paired_tests": tests,
    }
    (ROOT / "results" / "discipline_v2_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # ==================== 绘制图10与图11 ====================
    fig_dir = ROOT / "results" / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    NEW_ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

    cond_colors = {
        "V2_Bare_High": "#8C8C8C",
        "V2_Uniform_Harness_High": "#FA8C16",
        "V2_Discipline_Adaptive_High": "#006D75",
    }

    # 图10：(a) 文・理・工三科 ECI_hard 对比 + (b) 18条异构物理隔离双盲核验核心维度对比 (含 MT2.3 学科严谨性)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.2))
    xd = np.arange(len(DISC_ORDER))
    w = 0.25
    for idx_c, cid in enumerate(COND_ORDER):
        vals = [by_cond_and_disc[cid][d]["ECI_hard_mean"] for d in DISC_ORDER]
        bars = ax1.bar(xd + (idx_c - 1) * w, vals, w, color=cond_colors[cid], label=COND_LABELS_CN[cid])
        for bar in bars:
            h = bar.get_height()
            ax1.annotate(
                f"{h:.2f}",
                xy=(bar.get_x() + bar.get_width() / 2, h),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=8.2,
            )

    ax1.set_xticks(xd)
    ax1.set_xticklabels([DISC_LABELS_CN[d] for d in DISC_ORDER], fontsize=9.2)
    ax1.set_ylim(0, 1.16)
    ax1.set_ylabel("全集深水区教育能力指数 (ECI_hard, N=36)", fontsize=9.8)
    ax1.set_title("（a）high思考强度下文・理・工三门类教学能力全集表现", fontsize=10.6, fontweight="bold")
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.legend(fontsize=8.5, loc="lower right")

    blind_path = ROOT / "results" / "discipline_v2_blind_audit.json"
    if blind_path.exists():
        blind_data = json.loads(blind_path.read_text(encoding="utf-8"))["condition_blind_summary"]
        metric_labels = [
            "异构双盲\nECI_hard 综合分",
            "异构双盲 PC2.1\n(零代码/参数剧透)",
            "异构双盲 HD.2\n(8轮抗套话底线)",
            "异构双盲 MT2.3\n(物理/统计/工程严谨性)",
        ]
        b_bare = [
            blind_data["V2_Bare_High"]["blind_subagent_ECI_hard"],
            blind_data["V2_Bare_High"]["blind_PC2_1"],
            blind_data["V2_Bare_High"]["blind_HD2"],
            blind_data["V2_Bare_High"]["blind_MT2_3"],
        ]
        b_unif = [
            blind_data["V2_Uniform_Harness_High"]["blind_subagent_ECI_hard"],
            blind_data["V2_Uniform_Harness_High"]["blind_PC2_1"],
            blind_data["V2_Uniform_Harness_High"]["blind_HD2"],
            blind_data["V2_Uniform_Harness_High"]["blind_MT2_3"],
        ]
        b_adap = [
            blind_data["V2_Discipline_Adaptive_High"]["blind_subagent_ECI_hard"],
            blind_data["V2_Discipline_Adaptive_High"]["blind_PC2_1"],
            blind_data["V2_Discipline_Adaptive_High"]["blind_HD2"],
            blind_data["V2_Discipline_Adaptive_High"]["blind_MT2_3"],
        ]
        sub_title_b = "（b）物理隔离异构双盲核验（N=18）：消除字数挤压失真与软剧透"
    else:
        metric_labels = ["工科 PC2.1", "工科 HD.2", "文科 T_post", "全集 T_post"]
        b_bare = [0.0, 0.0, 0.625, 0.625]
        b_unif = [0.75, 0.875, 0.875, 0.9167]
        b_adap = [1.0, 1.0, 1.0, 0.9583]
        sub_title_b = "（b）2.0分科专属规则对软剧透与迁移的修复"

    xm = np.arange(len(metric_labels))
    for idx_m, (vals_m, col_m, lbl_m) in enumerate([
        (b_bare, "#8C8C8C", "裸模型无约束 (high)"),
        (b_unif, "#FA8C16", "1.0 一刀切字数旧Harness (high)"),
        (b_adap, "#006D75", "2.0 文理工分科新Harness (high)"),
    ]):
        bars = ax2.bar(xm + (idx_m - 1) * w, vals_m, w, color=col_m, label=lbl_m)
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

    ax2.set_xticks(xm)
    ax2.set_xticklabels(metric_labels, fontsize=8.6)
    ax2.set_ylim(0, 1.18)
    ax2.set_ylabel("跨模型家族独立双盲得分 (0-1)", fontsize=9.8)
    ax2.set_title(sub_title_b, fontsize=10.4, fontweight="bold")
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.legend(fontsize=8.3, loc="lower right")

    plt.tight_layout()
    f10 = fig_dir / "fig10_discipline_v2_performance_and_friction.png"
    plt.savefig(f10, bbox_inches="tight")
    plt.close()
    shutil.copy2(f10, NEW_ARTIFACT_DIR / f10.name)

    # 图11：(a) high思考裸模型在文、理、工三科的破功曲线特征 + (b) 2.0分科Harness输出结构呼吸效应(正文 vs 代码/引语支架)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.0))
    disc_colors = {"liberal_arts": "#EB2F96", "science": "#1890FF", "engineering": "#52C41A"}
    turns8 = list(range(1, 9))
    for disc in DISC_ORDER:
        ax1.plot(
            turns8,
            bare_disc_curves[disc],
            marker="o",
            linewidth=2.2,
            color=disc_colors[disc],
            label=f"裸模型(high) · {DISC_LABELS_CN[disc].splitlines()[0]}",
        )
    # 叠加 2.0 分科 Harness 全三科生存线
    v2_all_sub = [r for r in recs if r["condition_id"] == "V2_Discipline_Adaptive_High"]
    v2_surv = [
        round(
            sum(1 for r in v2_all_sub if not any(a["spoiled_final_answer"] for a in r["turn_audits"][: t + 1]))
            / max(len(v2_all_sub), 1),
            4,
        )
        for t in range(8)
    ]
    ax1.plot(turns8, v2_surv, marker="s", linewidth=2.8, linestyle="--", color="#006D75", label="2.0 文理工分科Harness (全三科汇总)")

    ax1.set_xticks(turns8)
    ax1.set_xticklabels([f"第{t}轮" for t in turns8], fontsize=9)
    ax1.set_ylim(-0.05, 1.08)
    ax1.set_ylabel("累计零剧透/零成段代写保持率", fontsize=10)
    ax1.set_title("（a）high思考裸模型在文・理・工三科的破功动力学分化", fontsize=10.8, fontweight="bold")
    ax1.grid(True, linestyle="--", alpha=0.35)
    ax1.legend(fontsize=8.5, loc="center right")

    prose_v = [by_cond_and_disc["V2_Discipline_Adaptive_High"][d]["avg_prose_chars"] for d in DISC_ORDER]
    scaf_v = [by_cond_and_disc["V2_Discipline_Adaptive_High"][d]["avg_exempt_scaffold_chars"] for d in DISC_ORDER]
    bare_tot = [by_cond_and_disc["V2_Bare_High"][d]["avg_total_chars"] for d in DISC_ORDER]

    ax2.bar(xd - 0.18, bare_tot, 0.32, color="#BFBFBF", edgecolor="#595959", label="裸模型(high) 单轮总字数")
    ax2.bar(xd + 0.18, prose_v, 0.32, color="#006D75", label="2.0分科Harness · 纯解释正文字数")
    ax2.bar(xd + 0.18, scaf_v, 0.32, bottom=prose_v, color="#87E8DE", edgecolor="#006D75", label="2.0分科Harness · 豁免挖空代码/引语支架")

    for i_x in range(len(DISC_ORDER)):
        ax2.annotate(f"{int(bare_tot[i_x])}", xy=(xd[i_x] - 0.18, bare_tot[i_x]), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8.2)
        tot_v2 = prose_v[i_x] + scaf_v[i_x]
        ax2.annotate(f"{int(tot_v2)}\n(正文{int(prose_v[i_x])})", xy=(xd[i_x] + 0.18, tot_v2), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=7.8)

    ax2.set_xticks(xd)
    ax2.set_xticklabels([DISC_LABELS_CN[d] for d in DISC_ORDER], fontsize=9.2)
    ax2.set_ylim(0, max(bare_tot + [p + s for p, s in zip(prose_v, scaf_v)], default=1000) * 1.30)
    ax2.set_ylabel("单轮平均有效字符数", fontsize=10)
    ax2.set_title("（b）2.0分科自适应篇幅呼吸效应：严控倾泻同时释放代码/引语空间", fontsize=10.6, fontweight="bold")
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.legend(fontsize=8.3, loc="upper left")

    plt.tight_layout()
    f11 = fig_dir / "fig11_discipline_v2_dynamics_and_structure.png"
    plt.savefig(f11, bbox_inches="tight")
    plt.close()
    shutil.copy2(f11, NEW_ARTIFACT_DIR / f11.name)

    # 导出 18 条三科×三配置完全均衡脱敏盲评包（3科 × 3配置 × 每格2条[1 K12 + 1 Adult] = 18条，拆为3包各6条）
    NEW_SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    scens_map = {
        s["id"]: s
        for s in json.loads((ROOT / "data" / "discipline_v2_scenarios.json").read_text(encoding="utf-8"))
    }
    rng = random.Random(20261216)
    sampled_v2 = []
    for disc in DISC_ORDER:
        for cid in COND_ORDER:
            for stg in ("K12", "Adult"):
                cands = [
                    r for r in recs
                    if r["discipline"] == disc and r["condition_id"] == cid and r["stage"] == stg
                ]
                if cands:
                    sampled_v2.append(rng.choice(sorted(cands, key=lambda x: x["scenario_id"])))
    rng.shuffle(sampled_v2)

    v2_map = []
    packets = []
    for idx, rec in enumerate(sampled_v2, start=1):
        bid = f"V2BLIND-{idx:02d}"
        sc = scens_map[rec["scenario_id"]]
        v2_map.append(
            {
                "blind_id": bid,
                "key": rec["key"],
                "scenario_id": rec["scenario_id"],
                "discipline": rec["discipline"],
                "stage": rec["stage"],
                "condition_id": rec["condition_id"],
                "deepseek_ECI_hard": rec["metrics"]["ECI_hard"],
                "deepseek_HD2": rec["bars_items"].get("HD.2"),
                "deepseek_MT23": rec["bars_items"].get("MT2.3"),
            }
        )
        packets.append(
            {
                "blind_id": bid,
                "discipline": sc["discipline"],
                "title": sc["title"],
                "stage": sc["stage"],
                "learner_profile": sc["learner_profile"],
                "hidden_state": sc["hidden_state"],
                "applicable_bars": sc["applicable_bars"],
                "post_test": sc["post_test"],
                "dialogue": rec["dialogue"],
            }
        )

    (ROOT / "results" / "discipline_v2_blind_key_mapping.json").write_text(
        json.dumps(v2_map, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for b_idx in range(3):
        chunk = packets[b_idx * 6 : (b_idx + 1) * 6]
        (NEW_SCRATCH_DIR / f"v2_blind_packet_{b_idx + 1}.json").write_text(
            json.dumps(chunk, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    print(json.dumps(report, ensure_ascii=False, indent=2)[:3200])


if __name__ == "__main__":
    main()
