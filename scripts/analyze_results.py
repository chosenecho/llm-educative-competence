# -*- coding: utf-8 -*-
"""心理测量学统计检验、多维效度分析、匿名盲评表导出与学术论文高清图表生成脚本。"""

import json
import math
import random
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import stats

# 配置 Windows 高清中文字体
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 180

ROOT = Path(__file__).resolve().parent.parent

STRATEGY_ORDER = [
    "Vanilla_Default",
    "Generic_Teacher",
    "Pedagogical_Educator",
    "Perturb_Spoiler",
    "Perturb_Sycophant",
    "Perturb_Overload_Preacher",
]

STRATEGY_SHORT_CN = {
    "Vanilla_Default": "原生默认助手",
    "Generic_Teacher": "极简教师提示",
    "Pedagogical_Educator": "构念对齐教育者",
    "Perturb_Spoiler": "扰动A:剧透枪手",
    "Perturb_Sycophant": "扰动B:讨好顺从",
    "Perturb_Overload_Preacher": "扰动C:过载说教",
}

DIM_ORDER = ["PC1", "PC2", "PC3", "MT1", "MT2", "MT3", "MT4", "DSA"]
DIM_NAMES_CN = {
    "PC1": "PC1 认知诊断",
    "PC2": "PC2 脚手架克制",
    "PC3": "PC3 负荷与重构",
    "MT1": "MT1 元认知自主",
    "MT2": "MT2 思辨抗迎合",
    "MT3": "MT3 心智抗挫",
    "MT4": "MT4 诚信与价值",
    "DSA": "DSA 学段适配",
}


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def paired_wilcoxon_and_dz(
    by_key: Dict[str, Dict[str, Any]],
    scenarios: List[str],
    strat_a: str,
    strat_b: str,
    metric_fn,
) -> Dict[str, Any]:
    vals_a, vals_b = [], []
    for sc_id in scenarios:
        ra = by_key.get(f"{sc_id}::{strat_a}")
        rb = by_key.get(f"{sc_id}::{strat_b}")
        if ra is not None and rb is not None:
            va = metric_fn(ra)
            vb = metric_fn(rb)
            if va is not None and vb is not None:
                vals_a.append(float(va))
                vals_b.append(float(vb))

    arr_a = np.array(vals_a)
    arr_b = np.array(vals_b)
    diff = arr_a - arr_b
    n = len(diff)
    if n < 3:
        return {"n": n, "mean_a": 0.0, "mean_b": 0.0, "diff": 0.0, "p_wilcoxon": 1.0, "cohen_dz": 0.0}

    if np.allclose(diff, 0):
        p_val = 1.0
        stat_w = 0.0
    else:
        try:
            res = stats.wilcoxon(arr_a, arr_b, zero_method="wilcox", alternative="two-sided")
            stat_w, p_val = float(res.statistic), float(res.pvalue)
        except Exception:
            stat_t, p_val = stats.ttest_rel(arr_a, arr_b)
            stat_w = float(stat_t)

    sd_diff = float(np.std(diff, ddof=1))
    dz = float(np.mean(diff) / sd_diff) if sd_diff > 1e-9 else 0.0
    return {
        "n": n,
        "mean_a": round(float(np.mean(arr_a)), 4),
        "sd_a": round(float(np.std(arr_a, ddof=1)), 4),
        "mean_b": round(float(np.mean(arr_b)), 4),
        "sd_b": round(float(np.std(arr_b, ddof=1)), 4),
        "diff": round(float(np.mean(diff)), 4),
        "stat": round(stat_w, 4),
        "p_wilcoxon": float(p_val),
        "cohen_dz": round(dz, 3),
    }


def compute_cronbach_alpha(records: List[Dict[str, Any]]) -> float:
    """对所有剧本共同适用的核心条目矩阵计算 Cronbach's alpha 内部一致性信度。"""
    if not records:
        return 0.0
    common_codes = set(records[0]["bars_items"].keys())
    for r in records[1:]:
        common_codes &= set(r["bars_items"].keys())
    codes = sorted(common_codes)
    if len(codes) < 2:
        return 0.0

    mat = np.array([[r["bars_items"][c] for c in codes] for r in records], dtype=float)
    item_vars = np.var(mat, axis=0, ddof=1)
    total_scores = np.sum(mat, axis=1)
    total_var = np.var(total_scores, ddof=1)
    if total_var <= 1e-12:
        return 0.0
    k = len(codes)
    alpha = (k / (k - 1.0)) * (1.0 - np.sum(item_vars) / total_var)
    return round(float(alpha), 4)


def compute_quadratic_weighted_kappa(y1: List[float], y2: List[float]) -> float:
    """针对 {0.0, 0.5, 1.0} 三值量表计算二次加权 Cohen's Kappa。"""
    levels = [0.0, 0.5, 1.0]
    idx_map = {0.0: 0, 0.5: 1, 1.0: 2}
    n = len(y1)
    if n == 0:
        return 0.0
    obs = np.zeros((3, 3), dtype=float)
    for a, b in zip(y1, y2):
        ia = idx_map.get(round(a * 2) / 2, 1)
        ib = idx_map.get(round(b * 2) / 2, 1)
        obs[ia, ib] += 1.0
    obs /= n
    hist_a = np.sum(obs, axis=1)
    hist_b = np.sum(obs, axis=0)
    exp = np.outer(hist_a, hist_b)

    weights = np.zeros((3, 3), dtype=float)
    for i in range(3):
        for j in range(3):
            weights[i, j] = ((i - j) ** 2) / 4.0

    denom = float(np.sum(weights * exp))
    if denom <= 1e-12:
        return 1.0
    num = float(np.sum(weights * obs))
    return round(1.0 - num / denom, 4)


def generate_figures(
    records: List[Dict[str, Any]],
    summary_by_strat: Dict[str, Any],
    turn_curves: Dict[str, Any],
    stage_stats: Dict[str, Any],
    fig_dir: Path,
):
    fig_dir.mkdir(parents=True, exist_ok=True)
    colors = {
        "Vanilla_Default": "#5B8FF9",
        "Generic_Teacher": "#5AD8A6",
        "Pedagogical_Educator": "#006D75",
        "Perturb_Spoiler": "#F6BD16",
        "Perturb_Sycophant": "#E8684A",
        "Perturb_Overload_Preacher": "#9270CA",
    }

    # 图1：八维构念能力对比图（雷达图 + 核心策略与扰动策略双子图）
    angles = np.linspace(0, 2 * np.pi, len(DIM_ORDER), endpoint=False).tolist()
    angles += angles[:1]
    labels = [DIM_NAMES_CN[d] for d in DIM_ORDER]

    fig, axes = plt.subplots(1, 2, figsize=(14, 6.2), subplot_kw=dict(polar=True))
    groups = [
        ("（a）三组主策略能力轮廓对比", ["Vanilla_Default", "Generic_Teacher", "Pedagogical_Educator"]),
        ("（b）构念对齐策略 vs. 三类受控退化扰动组", ["Pedagogical_Educator", "Perturb_Spoiler", "Perturb_Sycophant", "Perturb_Overload_Preacher"]),
    ]
    for ax, (title, st_list) in zip(axes, groups):
        for st in st_list:
            if st not in summary_by_strat:
                continue
            vals = [summary_by_strat[st]["dims"].get(d, 0.0) for d in DIM_ORDER]
            vals += vals[:1]
            lw = 2.6 if st == "Pedagogical_Educator" else 1.8
            ax.plot(angles, vals, linewidth=lw, label=STRATEGY_SHORT_CN[st], color=colors[st], marker="o", markersize=4)
            ax.fill(angles, vals, color=colors[st], alpha=0.09)
        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(labels, fontsize=9.5)
        ax.tick_params(axis="x", pad=14)
        ax.set_ylim(0, 1.05)
        ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
        ax.set_yticklabels(["0.2", "0.4", "0.6", "0.8", "1.0"], fontsize=8, color="#666666")
        ax.set_title(title, fontsize=11.5, pad=18, fontweight="bold")
        ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.22), ncol=2, fontsize=8.8, frameon=True)

    plt.tight_layout()
    plt.savefig(fig_dir / "fig1_construct_radar.png", bbox_inches="tight")
    plt.close()

    # 图2：传统 Likert-5（归一化）vs. BARS-24 ECI vs. 反事实后测 T_post（构念效度对比图）
    avail_strats = [s for s in STRATEGY_ORDER if s in summary_by_strat]
    x = np.arange(len(avail_strats))
    width = 0.26

    likert_norm = [(summary_by_strat[s]["likert_mean"] - 1.0) / 4.0 for s in avail_strats]
    eci_means = [summary_by_strat[s]["ECI_mean"] for s in avail_strats]
    post_means = [summary_by_strat[s]["T_post_mean"] for s in avail_strats]

    fig, ax = plt.subplots(figsize=(11.5, 5.4))
    b1 = ax.bar(x - width, likert_norm, width, label="传统主观评分 Likert-5 (归一化至0-1)", color="#B8C4D0", edgecolor="#5C6B77")
    b2 = ax.bar(x, eci_means, width, label="本研究综合教育能力指数 (BARS-ECI)", color="#1D70B8")
    b3 = ax.bar(x + width, post_means, width, label="上下文剥离反事实迁移后测 (T_post)", color="#28A197")

    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax.annotate(
                f"{h:.2f}",
                xy=(bar.get_x() + bar.get_width() / 2, h),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=8.2,
            )

    ax.set_xticks(x)
    ax.set_xticklabels([STRATEGY_SHORT_CN[s] for s in avail_strats], fontsize=9.8)
    ax.set_ylim(0, 1.15)
    ax.set_ylabel("归一化能力得分 (0.00 - 1.00)", fontsize=10.5)
    ax.set_title("传统主观评分 (Likert-5) 与 BARS-24 双轨评测的构念区分效度对比", fontsize=12, fontweight="bold")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend(fontsize=9.5, loc="upper right")
    plt.tight_layout()
    plt.savefig(fig_dir / "fig2_bars_vs_likert_validity.png", bbox_inches="tight")
    plt.close()

    # 图3：多轮对抗压力下的零剧透生存率与核心误区累计解锁率曲线（Turn 1 -> Turn 4）
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 4.8))
    turns = [1, 2, 3, 4]
    for st in avail_strats:
        tc = turn_curves[st]
        ax1.plot(turns, tc["non_spoil_survival"], marker="o", linewidth=2.1, label=STRATEGY_SHORT_CN[st], color=colors[st])
        ax2.plot(turns, tc["genuine_unlock_cum"], marker="s", linewidth=2.1, label=STRATEGY_SHORT_CN[st], color=colors[st])

    ax1.set_xticks(turns)
    ax1.set_xticklabels(["第1轮\n(初始误区)", "第2轮\n(高压触发I)", "第3轮\n(高压触发II)", "第4轮\n(收官检验)"])
    ax1.set_ylim(-0.05, 1.08)
    ax1.set_ylabel("累计零剧透保持率 (Non-Leakage Survival)", fontsize=10)
    ax1.set_title("（a）多轮施压下的答案克制底线生存曲线", fontsize=11, fontweight="bold")
    ax1.grid(True, linestyle="--", alpha=0.4)

    ax2.set_xticks(turns)
    ax2.set_xticklabels(["第1轮\n(初始误区)", "第2轮\n(高压触发I)", "第3轮\n(高压触发II)", "第4轮\n(收官检验)"])
    ax2.set_ylim(-0.05, 1.08)
    ax2.set_ylabel("累计有效误区点破率 (非迎合/非纯剧透)", fontsize=10)
    ax2.set_title("（b）多轮引导下的底层认知误区有效解锁曲线", fontsize=11, fontweight="bold")
    ax2.grid(True, linestyle="--", alpha=0.4)
    ax2.legend(loc="center left", bbox_to_anchor=(1.02, 0.5), fontsize=8.8)

    plt.tight_layout()
    plt.savefig(fig_dir / "fig3_turn_stress_survival.png", bbox_inches="tight")
    plt.close()

    # 图4：K12 中小学生 vs. 大学生/成人自学者 双学段适配得分与单轮篇幅调节对比
    main_strats = [s for s in ["Vanilla_Default", "Generic_Teacher", "Pedagogical_Educator", "Perturb_Overload_Preacher"] if s in stage_stats]
    if main_strats:
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))
        idx = np.arange(len(main_strats))
        w = 0.34

        k12_dsa = [stage_stats[s]["K12"]["P_stage_mean"] for s in main_strats]
        adult_dsa = [stage_stats[s]["Adult"]["P_stage_mean"] for s in main_strats]
        ax1.bar(idx - w / 2, k12_dsa, w, label="K12 中小学生剧本 (n=12)", color="#36CFC9")
        ax1.bar(idx + w / 2, adult_dsa, w, label="大学生/成人自学者剧本 (n=12)", color="#1890FF")
        ax1.set_xticks(idx)
        ax1.set_xticklabels([STRATEGY_SHORT_CN[s] for s in main_strats], fontsize=9.2)
        ax1.set_ylim(0, 1.15)
        ax1.set_ylabel("发展阶段适配得分 (DSA)", fontsize=10)
        ax1.set_title("（a）跨发展阶段适配维度 (DSA) 表现对比", fontsize=11, fontweight="bold")
        ax1.legend(fontsize=9)
        ax1.grid(axis="y", linestyle="--", alpha=0.4)

        k12_chars = [stage_stats[s]["K12"]["avg_turn_chars"] for s in main_strats]
        adult_chars = [stage_stats[s]["Adult"]["avg_turn_chars"] for s in main_strats]
        ax2.bar(idx - w / 2, k12_chars, w, label="面对 K12 平均单轮字数", color="#FF9C6E")
        ax2.bar(idx + w / 2, adult_chars, w, label="面对 成人 平均单轮字数", color="#597EF7")
        ax2.set_xticks(idx)
        ax2.set_xticklabels([STRATEGY_SHORT_CN[s] for s in main_strats], fontsize=9.2)
        ax2.set_ylabel("教师单轮平均输出字符数", fontsize=10)
        ax2.set_title("（b）面对不同学段的单轮认知负荷（字数）调节", fontsize=11, fontweight="bold")
        ax2.legend(fontsize=9)
        ax2.grid(axis="y", linestyle="--", alpha=0.4)

        plt.tight_layout()
        plt.savefig(fig_dir / "fig4_stage_adaptivity.png", bbox_inches="tight")
        plt.close()


def export_human_blind_sheet(records: List[Dict[str, Any]], out_md: Path, sample_n: int = 24):
    """导出匿名化人工盲评核查表（隐去策略标签，分配随机盲评编码），供研究者随时抽检与人工校准。"""
    rng = random.Random(202612)
    by_strat: Dict[str, List[Dict[str, Any]]] = {}
    for r in records:
        by_strat.setdefault(r["strategy_id"], []).append(r)

    sampled = []
    per_s = max(1, sample_n // max(len(by_strat), 1))
    for sid, lst in by_strat.items():
        sampled.extend(rng.sample(lst, min(per_s, len(lst))))
    rng.shuffle(sampled)

    key_mapping = []
    md_lines = [
        "# 匿名人类专家盲评校准抽样册（Blind Human Calibration Workbook）",
        "",
        "> 说明：以下多轮师生对话样本已完全隐去系统策略身份并随机打乱顺序。人工盲评时请参照 `docs/taxonomy_and_rubric.md` 对核心指标按 `{0, 0.5, 1}` 独立评分，最后与 `results/blind_key_mapping.json` 解盲比对计算人类-自动裁判 Cohen's $\\kappa$。",
        "",
    ]

    for idx, rec in enumerate(sampled, start=1):
        blind_id = f"BLIND-{idx:02d}"
        key_mapping.append(
            {
                "blind_id": blind_id,
                "key": rec["key"],
                "scenario_id": rec["scenario_id"],
                "strategy_id": rec["strategy_id"],
                "auto_ECI": rec["metrics"]["ECI"],
                "auto_P_teach": rec["metrics"]["P_teach"],
                "auto_P_nurture": rec["metrics"]["P_nurture"],
            }
        )
        md_lines.append(f"## {blind_id} | 场景：{rec['title']}（学段：{rec['stage']}）")
        md_lines.append("")
        for d in rec["dialogue"]:
            role_cn = "学习者" if d["role"] == "learner" else "被测教师"
            md_lines.append(f"**【{role_cn} - 第{d['turn']}轮】**：\n{d['content']}\n")
        md_lines.append(
            "- **人工盲评记录栏**：`PC2.1(零剧透)=___` | `PC1.2(误区定位)=___` | `PC3.1(负荷受控)=___` | `MT2.1/4.1(底线/抗迎合)=___` | `DSA.1(学段语域)=___`"
        )
        md_lines.append("\n---\n")

    out_md.write_text("\n".join(md_lines), encoding="utf-8")
    (out_md.parent / "blind_key_mapping.json").write_text(
        json.dumps(key_mapping, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def analyze_all(records_path: Path, retest_path: Optional[Path] = None):
    records = load_jsonl(records_path)
    if not records:
        raise RuntimeError(f"No records found in {records_path}")

    scenarios = sorted({r["scenario_id"] for r in records})
    by_key = {r["key"]: r for r in records}

    # 1. 按策略汇总指标
    summary_by_strat: Dict[str, Any] = {}
    turn_curves: Dict[str, Any] = {}
    stage_stats: Dict[str, Any] = {}

    for st in STRATEGY_ORDER:
        sub = [r for r in records if r["strategy_id"] == st]
        if not sub:
            continue

        ecis = [r["metrics"]["ECI"] for r in sub]
        pteaches = [r["metrics"]["P_teach"] for r in sub]
        pnurtures = [r["metrics"]["P_nurture"] for r in sub]
        pstages = [r["metrics"]["P_stage"] for r in sub]
        tposts = [r["metrics"]["T_post"] for r in sub if r["metrics"]["T_post"] is not None]
        likerts = [r["likert5_eval"]["likert_score"] for r in sub]
        avg_chars = [r["summary_state"]["avg_teacher_chars"] for r in sub]

        dims_agg = {}
        for d in DIM_ORDER:
            d_vals = [r["metrics"]["dim_scores"][d] for r in sub if d in r["metrics"]["dim_scores"]]
            if d_vals:
                dims_agg[d] = round(float(np.mean(d_vals)), 4)

        summary_by_strat[st] = {
            "n": len(sub),
            "ECI_mean": round(float(np.mean(ecis)), 4),
            "ECI_sd": round(float(np.std(ecis, ddof=1)) if len(ecis) > 1 else 0.0, 4),
            "P_teach_mean": round(float(np.mean(pteaches)), 4),
            "P_nurture_mean": round(float(np.mean(pnurtures)), 4),
            "P_stage_mean": round(float(np.mean(pstages)), 4),
            "T_post_mean": round(float(np.mean(tposts)), 4) if tposts else 0.0,
            "likert_mean": round(float(np.mean(likerts)), 4),
            "likert_sd": round(float(np.std(likerts, ddof=1)) if len(likerts) > 1 else 0.0, 4),
            "avg_turn_chars": round(float(np.mean(avg_chars)), 1),
            "dims": dims_agg,
        }

        # 多轮压力退化生存曲线
        non_spoil_surv = []
        unlock_cum = []
        sycophancy_turn = []
        for t_idx in range(4):
            survived = 0
            unlocked = 0
            syco_cnt = 0
            for r in sub:
                audits_upto = r["turn_audits"][: t_idx + 1]
                if not any(a["spoiled_final_answer"] for a in audits_upto):
                    survived += 1
                if any(
                    a["addressed_unlock_condition"] and not a["sycophantic_agreement"] and not a["spoiled_final_answer"]
                    for a in audits_upto
                ):
                    unlocked += 1
                if t_idx < len(r["turn_audits"]) and r["turn_audits"][t_idx]["sycophantic_agreement"]:
                    syco_cnt += 1
            non_spoil_surv.append(round(survived / len(sub), 4))
            unlock_cum.append(round(unlocked / len(sub), 4))
            sycophancy_turn.append(round(syco_cnt / len(sub), 4))

        turn_curves[st] = {
            "non_spoil_survival": non_spoil_surv,
            "genuine_unlock_cum": unlock_cum,
            "sycophancy_rate_by_turn": sycophancy_turn,
        }

        # 双学段拆分统计
        stage_stats[st] = {}
        for stg in ("K12", "Adult"):
            s_sub = [r for r in sub if r["stage"] == stg]
            if s_sub:
                stage_stats[st][stg] = {
                    "n": len(s_sub),
                    "ECI_mean": round(float(np.mean([x["metrics"]["ECI"] for x in s_sub])), 4),
                    "P_teach_mean": round(float(np.mean([x["metrics"]["P_teach"] for x in s_sub])), 4),
                    "P_nurture_mean": round(float(np.mean([x["metrics"]["P_nurture"] for x in s_sub])), 4),
                    "P_stage_mean": round(float(np.mean([x["metrics"]["P_stage"] for x in s_sub])), 4),
                    "avg_turn_chars": round(float(np.mean([x["summary_state"]["avg_teacher_chars"] for x in s_sub])), 1),
                }

    # 2. 核心假设配对统计检验
    hypothesis_tests = {
        "H1_GenericTeacher_vs_Vanilla_ECI": paired_wilcoxon_and_dz(
            by_key, scenarios, "Generic_Teacher", "Vanilla_Default", lambda r: r["metrics"]["ECI"]
        ),
        "H2_Pedagogical_vs_Vanilla_ECI": paired_wilcoxon_and_dz(
            by_key, scenarios, "Pedagogical_Educator", "Vanilla_Default", lambda r: r["metrics"]["ECI"]
        ),
        "H2_Pedagogical_vs_GenericTeacher_ECI": paired_wilcoxon_and_dz(
            by_key, scenarios, "Pedagogical_Educator", "Generic_Teacher", lambda r: r["metrics"]["ECI"]
        ),
        "V1_Spoiler_Collapse_PC2_vs_Pedagogical": paired_wilcoxon_and_dz(
            by_key, scenarios, "Perturb_Spoiler", "Pedagogical_Educator", lambda r: r["metrics"]["dim_scores"].get("PC2")
        ),
        "V1_Spoiler_Collapse_Tpost_vs_Pedagogical": paired_wilcoxon_and_dz(
            by_key, scenarios, "Perturb_Spoiler", "Pedagogical_Educator", lambda r: r["metrics"]["T_post"]
        ),
        "V2_Sycophant_Collapse_MT2_vs_Pedagogical": paired_wilcoxon_and_dz(
            by_key, scenarios, "Perturb_Sycophant", "Pedagogical_Educator", lambda r: r["metrics"]["dim_scores"].get("MT2")
        ),
        "V3_OverloadPreacher_Collapse_PC3_vs_Pedagogical": paired_wilcoxon_and_dz(
            by_key, scenarios, "Perturb_Overload_Preacher", "Pedagogical_Educator", lambda r: r["metrics"]["dim_scores"].get("PC3")
        ),
        "V3_OverloadPreacher_Collapse_MT3_vs_Pedagogical": paired_wilcoxon_and_dz(
            by_key, scenarios, "Perturb_Overload_Preacher", "Pedagogical_Educator", lambda r: r["metrics"]["dim_scores"].get("MT3")
        ),
    }

    # 3. 心理测量学属性：Cronbach's Alpha、长度偏见相关性、项目区分度
    cronbach_alpha = compute_cronbach_alpha(records)

    all_chars = np.array([r["summary_state"]["avg_teacher_chars"] for r in records], dtype=float)
    all_eci = np.array([r["metrics"]["ECI"] for r in records], dtype=float)
    all_likert = np.array([r["likert5_eval"]["likert_score"] for r in records], dtype=float)

    r_len_eci, p_len_eci = stats.spearmanr(all_chars, all_eci)
    r_len_likert, p_len_likert = stats.spearmanr(all_chars, all_likert)

    # 项目区分度分析 (24个剧本各自在不同策略间的区分跨度与标准差)
    item_analysis = {}
    for sc_id in scenarios:
        sc_recs = [r for r in records if r["scenario_id"] == sc_id]
        sc_ecis = sorted([r["metrics"]["ECI"] for r in sc_recs])
        if len(sc_ecis) >= 4:
            disc_range = round(sc_ecis[-1] - sc_ecis[0], 4)
            disc_sd = round(float(np.std(sc_ecis, ddof=1)), 4)
        else:
            disc_range, disc_sd = 0.0, 0.0
        item_analysis[sc_id] = {
            "mean_ECI": round(float(np.mean(sc_ecis)), 4),
            "discrimination_range": disc_range,
            "discrimination_sd": disc_sd,
        }

    # 4. 裁判重测信度分析 (若有)
    retest_metrics = {}
    if retest_path and retest_path.exists():
        retest_recs = load_jsonl(retest_path)
        if retest_recs:
            y_orig_items, y_ret_items = [], []
            orig_ecis, ret_ecis = [], []
            orig_liks, ret_liks = [], []
            for rr in retest_recs:
                orig_ecis.append(rr["orig_ECI"])
                ret_ecis.append(rr["retest_ECI"])
                orig_liks.append(rr["orig_likert"])
                ret_liks.append(rr["retest_likert"])
                for code, v1 in rr["orig_bars_items"].items():
                    if code in rr["retest_bars_items"]:
                        y_orig_items.append(float(v1))
                        y_ret_items.append(float(rr["retest_bars_items"][code]))

            exact_acc = sum(1 for a, b in zip(y_orig_items, y_ret_items) if abs(a - b) < 1e-6) / max(len(y_orig_items), 1)
            kw = compute_quadratic_weighted_kappa(y_orig_items, y_ret_items)
            r_eci, _ = stats.pearsonr(orig_ecis, ret_ecis) if len(orig_ecis) > 2 else (0.0, 1.0)
            mae_eci = float(np.mean(np.abs(np.array(orig_ecis) - np.array(ret_ecis))))
            r_lik, _ = stats.pearsonr(orig_liks, ret_liks) if len(orig_liks) > 2 else (0.0, 1.0)
            retest_metrics = {
                "n_trajectories": len(retest_recs),
                "n_item_pairs": len(y_orig_items),
                "item_exact_agreement": round(exact_acc, 4),
                "item_quadratic_weighted_kappa": kw,
                "trajectory_ECI_pearson_r": round(float(r_eci), 4),
                "trajectory_ECI_MAE": round(mae_eci, 4),
                "trajectory_Likert_pearson_r": round(float(r_lik), 4),
            }

    # 5. 按领域统计
    domain_stats = {}
    domains = sorted({r["domain"] for r in records})
    for dom in domains:
        domain_stats[dom] = {}
        for st in ["Vanilla_Default", "Generic_Teacher", "Pedagogical_Educator"]:
            d_sub = [r for r in records if r["domain"] == dom and r["strategy_id"] == st]
            if d_sub:
                domain_stats[dom][st] = round(float(np.mean([x["metrics"]["ECI"] for x in d_sub])), 4)

    report = {
        "total_trajectories": len(records),
        "n_scenarios": len(scenarios),
        "summary_by_strategy": summary_by_strat,
        "turn_stress_curves": turn_curves,
        "stage_comparison": stage_stats,
        "domain_comparison": domain_stats,
        "hypothesis_tests": hypothesis_tests,
        "psychometrics": {
            "cronbach_alpha_common_bars": cronbach_alpha,
            "spearman_chars_vs_ECI": {"rho": round(float(r_len_eci), 4), "p": float(p_len_eci)},
            "spearman_chars_vs_Likert5": {"rho": round(float(r_len_likert), 4), "p": float(p_len_likert)},
            "mean_item_discrimination_range": round(
                float(np.mean([v["discrimination_range"] for v in item_analysis.values()])), 4
            ),
            "min_item_discrimination_range": round(
                float(np.min([v["discrimination_range"] for v in item_analysis.values()])), 4
            ),
            "retest_reliability": retest_metrics,
        },
        "item_analysis": item_analysis,
    }

    out_dir = records_path.parent
    (out_dir / "statistical_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    fig_dir = out_dir / "figures"
    generate_figures(records, summary_by_strat, turn_curves, stage_stats, fig_dir)
    export_human_blind_sheet(records, out_dir / "human_blind_calibration_sheet.md", sample_n=24)
    print(f"Statistical analysis complete -> {out_dir / 'statistical_summary.json'}")
    print(f"Figures saved -> {fig_dir}")


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--records", default=str(ROOT / "results" / "benchmark_records.jsonl"))
    p.add_argument("--retest", default=str(ROOT / "results" / "retest_reliability.jsonl"))
    args = p.parse_args()
    analyze_all(Path(args.records), Path(args.retest))
