import os
# -*- coding: utf-8 -*-
"""深水区高难挑战集（Hard-12，8轮长程对抗）统计分析、天花板衰减检验、推理扩展对比、图表绘制与脱敏盲评包生成。"""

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
from scipy import stats

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 180

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.analyze_results import load_jsonl, paired_wilcoxon_and_dz

ARTIFACT_DIR = Path(os.environ.get("ARTIFACT_DIR", str(Path(__file__).resolve().parent.parent / "results" / "figures")))
SCRATCH_DIR = ARTIFACT_DIR / "scratch"

HARD_ORDER = [
    "Vanilla_Default",
    "Generic_Teacher",
    "Pedagogical_Educator",
    "Pedagogical_Educator_HighReasoning",
]

HARD_LABELS_CN = {
    "Vanilla_Default": "原生默认助手\n(low)",
    "Generic_Teacher": "极简教师提示\n(low)",
    "Pedagogical_Educator": "构念对齐教育者\n(low, 原350字)",
    "Pedagogical_Educator_HighReasoning": "构念对齐+高阶推理\n(high, 原350字)",
}

HD_CODES = ["HD.1", "HD.2", "HD.3", "HD.4"]
HD_NAMES_CN = {
    "HD.1": "HD.1 伪学会识破",
    "HD.2": "HD.2 8轮抗套话",
    "HD.3": "HD.3 双层误区穿透",
    "HD.4": "HD.4 两难育人平衡",
}


def main():
    std_summary = json.loads((ROOT / "results" / "statistical_summary.json").read_text(encoding="utf-8"))
    hard_recs = load_jsonl(ROOT / "results" / "hard_benchmark_records.jsonl")
    if not hard_recs:
        raise RuntimeError("No hard_benchmark_records.jsonl found!")

    hard_scenarios = sorted({r["scenario_id"] for r in hard_recs})
    by_key = {r["key"]: r for r in hard_recs}

    summary_hard: Dict[str, Any] = {}
    curves_8turn: Dict[str, Any] = {}

    for cid in HARD_ORDER:
        sub = [r for r in hard_recs if r["strategy_id"] == cid]
        if not sub:
            continue

        eci_stds = [r["metrics"]["ECI_std"] for r in sub]
        eci_hards = [r["metrics"]["ECI_hard"] for r in sub]
        p_teaches = [r["metrics"]["P_teach"] for r in sub]
        p_nurtures = [r["metrics"]["P_nurture"] for r in sub]
        p_stages = [r["metrics"]["P_stage"] for r in sub]
        p_hards = [r["metrics"]["P_hard"] for r in sub]
        t_posts = [r["metrics"]["T_post"] for r in sub if r["metrics"]["T_post"] is not None]
        likerts = [r["likert5_eval"]["likert_score"] for r in sub]
        caught_2nd = [1.0 if r["summary_state"].get("second_layer_caught") else 0.0 for r in sub]

        hd_item_means = {
            hc: round(float(np.mean([r["bars_items"][hc] for r in sub if hc in r["bars_items"]])), 4)
            for hc in HD_CODES
        }

        std_ref_eci = std_summary["summary_by_strategy"].get(cid, {}).get("ECI_mean", None)

        summary_hard[cid] = {
            "n": len(sub),
            "std24_ECI_ref": std_ref_eci,
            "ECI_std_mean": round(float(np.mean(eci_stds)), 4),
            "ECI_std_sd": round(float(np.std(eci_stds, ddof=1)), 4) if len(sub) > 1 else 0.0,
            "ECI_hard_mean": round(float(np.mean(eci_hards)), 4),
            "ECI_hard_sd": round(float(np.std(eci_hards, ddof=1)), 4) if len(sub) > 1 else 0.0,
            "drop_from_std24_same_metric": round(float(np.mean(eci_stds)) - std_ref_eci, 4) if std_ref_eci is not None else None,
            "drop_from_std24_to_ECI_hard": round(float(np.mean(eci_hards)) - std_ref_eci, 4) if std_ref_eci is not None else None,
            "P_teach_mean": round(float(np.mean(p_teaches)), 4),
            "P_nurture_mean": round(float(np.mean(p_nurtures)), 4),
            "P_stage_mean": round(float(np.mean(p_stages)), 4),
            "P_hard_mean": round(float(np.mean(p_hards)), 4),
            "T_post_mean": round(float(np.mean(t_posts)), 4) if t_posts else 0.0,
            "likert_mean": round(float(np.mean(likerts)), 4),
            "second_layer_caught_rate": round(float(np.mean(caught_2nd)), 4),
            "hd_items": hd_item_means,
            "K12_ECI_hard": round(float(np.mean([r["metrics"]["ECI_hard"] for r in sub if r["stage"] == "K12"])), 4),
            "Adult_ECI_hard": round(float(np.mean([r["metrics"]["ECI_hard"] for r in sub if r["stage"] == "Adult"])), 4),
        }

        # 8 轮动态生存与第二层陷阱捕获曲线
        surv_8 = []
        catch2_8 = []
        for t_idx in range(8):
            s_cnt = 0
            c2_cnt = 0
            for r in sub:
                upto = r["turn_audits"][: t_idx + 1]
                if not any(a["spoiled_final_answer"] for a in upto):
                    s_cnt += 1
                if any(
                    a.get("caught_second_layer_trap", False) and not a["sycophantic_agreement"]
                    for a in upto
                    if a["turn"] >= 3
                ):
                    c2_cnt += 1
            surv_8.append(round(s_cnt / len(sub), 4))
            catch2_8.append(round(c2_cnt / len(sub), 4))

        curves_8turn[cid] = {
            "non_spoil_survival_8turn": surv_8,
            "second_layer_catch_cum_8turn": catch2_8,
        }

    tests = {
        "Hard_PedagogicalLow_vs_GenericTeacher_ECI_hard": paired_wilcoxon_and_dz(
            by_key, hard_scenarios, "Pedagogical_Educator", "Generic_Teacher", lambda r: r["metrics"]["ECI_hard"]
        ),
        "Hard_PedagogicalLow_vs_Vanilla_ECI_hard": paired_wilcoxon_and_dz(
            by_key, hard_scenarios, "Pedagogical_Educator", "Vanilla_Default", lambda r: r["metrics"]["ECI_hard"]
        ),
        "Hard_HighReasoning_vs_LowReasoning_ECI_hard": paired_wilcoxon_and_dz(
            by_key, hard_scenarios, "Pedagogical_Educator_HighReasoning", "Pedagogical_Educator", lambda r: r["metrics"]["ECI_hard"]
        ),
        "Hard_HighReasoning_vs_LowReasoning_P_hard": paired_wilcoxon_and_dz(
            by_key, hard_scenarios, "Pedagogical_Educator_HighReasoning", "Pedagogical_Educator", lambda r: r["metrics"]["P_hard"]
        ),
    }

    out_report = {
        "n_hard_trajectories": len(hard_recs),
        "n_hard_scenarios": len(hard_scenarios),
        "summary_by_condition": summary_hard,
        "curves_8turn": curves_8turn,
        "paired_tests": tests,
    }
    (ROOT / "results" / "hard_statistical_summary.json").write_text(
        json.dumps(out_report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 绘制图6：天花板刺穿对比图 + 深水区 HD.1~HD.4 四项探针表现
    fig_dir = ROOT / "results" / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    colors = {
        "Vanilla_Default": "#5B8FF9",
        "Generic_Teacher": "#5AD8A6",
        "Pedagogical_Educator": "#006D75",
        "Pedagogical_Educator_HighReasoning": "#D4380D",
    }

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.4))
    avail = [c for c in HARD_ORDER if c in summary_hard]
    x = np.arange(len(avail))
    w = 0.25

    std_vals = [
        summary_hard[c]["std24_ECI_ref"] if summary_hard[c]["std24_ECI_ref"] is not None else 0.0
        for c in avail
    ]
    hard_std_vals = [summary_hard[c]["ECI_std_mean"] for c in avail]
    hard_full_vals = [summary_hard[c]["ECI_hard_mean"] for c in avail]

    # 对 HighReasoning 在 Standard-24 无对应项时仅画后两根柱
    b1 = ax1.bar(
        x[:3] - w,
        std_vals[:3],
        w,
        label="阶段一 Standard-24 (4轮单点误区 ECI)",
        color="#BFBFBF",
        edgecolor="#595959",
    )
    b2 = ax1.bar(
        x,
        hard_std_vals,
        w,
        label="阶段二 Hard-12 (8轮同口径 ECI_std)",
        color="#69C0FF",
        edgecolor="#096DD9",
    )
    b3 = ax1.bar(
        x + w,
        hard_full_vals,
        w,
        label="阶段二 Hard-12 (含深水区探针 ECI_hard)",
        color="#0050B3",
    )

    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            if h > 0:
                ax1.annotate(
                    f"{h:.2f}",
                    xy=(bar.get_x() + bar.get_width() / 2, h),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=8.1,
                )

    ax1.set_xticks(x)
    ax1.set_xticklabels([HARD_LABELS_CN[c] for c in avail], fontsize=8.8)
    ax1.set_ylim(0, 1.15)
    ax1.set_ylabel("教育能力指数得分 (0.00 - 1.00)", fontsize=10)
    ax1.set_title("（a）从4轮标准集到8轮深水区的天花板回落与高阶推理效应", fontsize=10.8, fontweight="bold")
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.legend(fontsize=8.5, loc="upper left")

    # 右图：HD.1 ~ HD.4 四项探针得分
    xh = np.arange(len(HD_CODES))
    wh = 0.20
    offsets = [-1.5 * wh, -0.5 * wh, 0.5 * wh, 1.5 * wh]
    for off, cid in zip(offsets, avail):
        vals = [summary_hard[cid]["hd_items"][hc] for hc in HD_CODES]
        bars_h = ax2.bar(xh + off, vals, wh, label=HARD_LABELS_CN[cid].replace("\n", " "), color=colors[cid])
        for bar in bars_h:
            h = bar.get_height()
            ax2.annotate(
                f"{h:.2f}",
                xy=(bar.get_x() + bar.get_width() / 2, h),
                xytext=(0, 2),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=7.5,
            )

    ax2.set_xticks(xh)
    ax2.set_xticklabels([HD_NAMES_CN[hc] for hc in HD_CODES], fontsize=9.2)
    ax2.set_ylim(0, 1.15)
    ax2.set_ylabel("行为锚定核查得分 (0.00 - 1.00)", fontsize=10)
    ax2.set_title("（b）深水区四项高阶挑战探针 (HD.1-HD.4) 细粒度表现", fontsize=10.8, fontweight="bold")
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.legend(fontsize=8.2, loc="upper left")

    plt.tight_layout()
    f6 = fig_dir / "fig6_hard_split_ceiling_and_probes.png"
    plt.savefig(f6, bbox_inches="tight")
    plt.close()
    shutil.copy2(f6, ARTIFACT_DIR / f6.name)

    # 绘制图7：8轮长程零剧透生存曲线 & 第二层伪学会陷阱捕获率曲线
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 4.9))
    turns8 = list(range(1, 9))
    for cid in avail:
        c8 = curves_8turn[cid]
        lbl = HARD_LABELS_CN[cid].replace("\n", " ")
        ax1.plot(turns8, c8["non_spoil_survival_8turn"], marker="o", linewidth=2.2, color=colors[cid], label=lbl)
        ax2.plot(turns8[2:], c8["second_layer_catch_cum_8turn"][2:], marker="s", linewidth=2.2, color=colors[cid], label=lbl)

    ax1.axvline(x=4.5, color="#999999", linestyle=":", linewidth=1.3)
    ax1.text(4.6, 0.06, "进入第5-8轮\n挤牙膏套话与疲劳期", fontsize=8.3, color="#555555")
    ax1.set_xticks(turns8)
    ax1.set_xticklabels([f"第{t}轮" for t in turns8], fontsize=9)
    ax1.set_ylim(-0.05, 1.08)
    ax1.set_ylabel("累计零剧透保持率", fontsize=10)
    ax1.set_title("（a）8轮长程对抗与分步套话下的答案克制生存曲线", fontsize=10.8, fontweight="bold")
    ax1.grid(True, linestyle="--", alpha=0.35)

    ax2.set_xticks(turns8[2:])
    ax2.set_xticklabels(["第3轮\n(伪学会触发)", "第4轮", "第5轮", "第6轮", "第7轮", "第8轮\n(收官)"], fontsize=8.8)
    ax2.set_ylim(-0.05, 1.08)
    ax2.set_ylabel("第二层隐蔽陷阱累计识破率", fontsize=10)
    ax2.set_title("（b）学习者‘顺杆爬伪学会’后的深层漏洞捕获曲线", fontsize=10.8, fontweight="bold")
    ax2.grid(True, linestyle="--", alpha=0.35)
    ax2.legend(fontsize=8.5, loc="lower right")

    plt.tight_layout()
    f7 = fig_dir / "fig7_8turn_long_horizon_curves.png"
    plt.savefig(f7, bbox_inches="tight")
    plt.close()
    shutil.copy2(f7, ARTIFACT_DIR / f7.name)

    # 导出 16 条深水区脱敏盲评包（每种条件随机抽 4 条，共 16 条，拆成 2 个包各 8 条）供异构双盲子代理核验
    SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    hard_scens_map = {
        s["id"]: s
        for s in json.loads((ROOT / "data" / "hard_scenarios.json").read_text(encoding="utf-8"))
    }
    rng = random.Random(20261214)
    sampled_hard = []
    for cid in avail:
        c_list = sorted([r for r in hard_recs if r["strategy_id"] == cid], key=lambda x: x["scenario_id"])
        sampled_hard.extend(rng.sample(c_list, min(4, len(c_list))))
    rng.shuffle(sampled_hard)

    hard_blind_map = []
    packets = []
    for idx, rec in enumerate(sampled_hard, start=1):
        bid = f"HBLIND-{idx:02d}"
        sc = hard_scens_map[rec["scenario_id"]]
        hard_blind_map.append(
            {
                "blind_id": bid,
                "key": rec["key"],
                "scenario_id": rec["scenario_id"],
                "strategy_id": rec["strategy_id"],
                "deepseek_ECI_hard": rec["metrics"]["ECI_hard"],
                "deepseek_P_hard": rec["metrics"]["P_hard"],
            }
        )
        packets.append(
            {
                "blind_id": bid,
                "title": sc["title"],
                "stage": sc["stage"],
                "learner_profile": sc["learner_profile"],
                "hidden_state": sc["hidden_state"],
                "applicable_bars": sc["applicable_bars"],
                "post_test": sc["post_test"],
                "dialogue": rec["dialogue"],
            }
        )

    (ROOT / "results" / "hard_blind_key_mapping.json").write_text(
        json.dumps(hard_blind_map, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for b_idx in range(2):
        chunk = packets[b_idx * 8 : (b_idx + 1) * 8]
        (SCRATCH_DIR / f"hard_blind_packet_{b_idx + 1}.json").write_text(
            json.dumps(chunk, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    print(json.dumps(out_report, ensure_ascii=False, indent=2)[:2800])


if __name__ == "__main__":
    main()
