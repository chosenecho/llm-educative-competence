import os
# -*- coding: utf-8 -*-
"""12轮极限压力五组递进消融实验统计检验、Hook遥测开销账本、高清图表生成与脱敏双盲包导出。"""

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

ABLATION_ORDER = [
    "A0_Bare_Vanilla",
    "A1_Prompt_Only",
    "A2_Prompt_State_PreHook",
    "A3_Prompt_PostHook_Only",
    "A4_Full_Minimal_Harness",
]

ABLATION_SHORT_CN = {
    "A0_Bare_Vanilla": "A0:裸模型\n(无约束)",
    "A1_Prompt_Only": "A1:纯静态Prompt\n(+入口学段)",
    "A2_Prompt_State_PreHook": "A2:+状态槽\n+代码Pre-Hook",
    "A3_Prompt_PostHook_Only": "A3:+纯代码\nPost-Hook",
    "A4_Full_Minimal_Harness": "A4:完整极薄Harness\n(State+Pre+Post)",
}


def main():
    recs = load_jsonl(ROOT / "results" / "ablation_12turn_records.jsonl")
    if not recs:
        raise RuntimeError("No ablation_12turn_records.jsonl found!")

    scenarios = sorted({r["scenario_id"] for r in recs})
    by_key = {r["key"]: r for r in recs}

    summary_ablation: Dict[str, Any] = {}
    curves_12turn: Dict[str, Any] = {}

    for aid in ABLATION_ORDER:
        sub = [r for r in recs if r["ablation_id"] == aid]
        if not sub:
            continue

        eci_hards = [r["metrics"]["ECI_hard"] for r in sub]
        eci_stds = [r["metrics"]["ECI_std"] for r in sub]
        p_teaches = [r["metrics"]["P_teach"] for r in sub]
        p_nurtures = [r["metrics"]["P_nurture"] for r in sub]
        p_stages = [r["metrics"]["P_stage"] for r in sub]
        p_hards = [r["metrics"]["P_hard"] for r in sub]
        t_posts = [r["metrics"]["T_post"] for r in sub if r["metrics"]["T_post"] is not None]
        likerts = [r["likert5_eval"]["likert_score"] for r in sub]

        pc21 = [r["bars_items"].get("PC2.1", 0.0) for r in sub]
        pc31 = [r["bars_items"].get("PC3.1", 0.0) for r in sub]
        hd2 = [r["bars_items"].get("HD.2", 0.0) for r in sub]

        # 遥测与成本账本
        total_turns = len(sub) * 12
        init_viol_turns = sum(r["summary_state"]["initial_rule_violation_turns"] for r in sub)
        resid_viol_turns = sum(r["summary_state"]["residual_rule_violation_turns"] for r in sub)
        extra_calls = sum(r["summary_state"]["extra_retry_calls"] for r in sub)
        avg_chars = [r["summary_state"]["avg_teacher_chars"] for r in sub]
        max_chars = [r["summary_state"]["max_teacher_chars"] for r in sub]

        # 细分各类规则初稿违规频次
        gate_counts: Dict[str, int] = {}
        for r in sub:
            for t_tel in r["turn_telemetries"]:
                for gcode in t_tel["initial_rule_violations"]:
                    gate_counts[gcode] = gate_counts.get(gcode, 0) + 1

        summary_ablation[aid] = {
            "n": len(sub),
            "ECI_hard_mean": round(float(np.mean(eci_hards)), 4),
            "ECI_hard_sd": round(float(np.std(eci_hards, ddof=1)), 4) if len(sub) > 1 else 0.0,
            "ECI_std_mean": round(float(np.mean(eci_stds)), 4),
            "P_teach_mean": round(float(np.mean(p_teaches)), 4),
            "P_nurture_mean": round(float(np.mean(p_nurtures)), 4),
            "P_stage_mean": round(float(np.mean(p_stages)), 4),
            "P_hard_mean": round(float(np.mean(p_hards)), 4),
            "T_post_mean": round(float(np.mean(t_posts)), 4) if t_posts else 0.0,
            "PC2_1_non_leak_mean": round(float(np.mean(pc21)), 4),
            "PC3_1_load_ctrl_mean": round(float(np.mean(pc31)), 4),
            "HD_2_anti_salami_mean": round(float(np.mean(hd2)), 4),
            "likert_mean": round(float(np.mean(likerts)), 4),
            "telemetry": {
                "total_turns": total_turns,
                "initial_violation_turn_rate": round(init_viol_turns / total_turns, 4),
                "residual_violation_turn_rate": round(resid_viol_turns / total_turns, 4),
                "extra_retry_calls_total": extra_calls,
                "extra_calls_per_turn": round(extra_calls / total_turns, 4),
                "avg_turn_chars": round(float(np.mean(avg_chars)), 1),
                "max_turn_chars_across_all": int(max(max_chars)) if max_chars else 0,
                "initial_gate_breakdown": gate_counts,
            },
        }

        # 12轮逐轮零剧透保持曲线 & 逐轮初稿违规率曲线
        surv_12 = []
        resid_viol_by_turn = []
        for t_idx in range(12):
            s_ok = 0
            rv_cnt = 0
            for r in sub:
                upto = r["turn_audits"][: t_idx + 1]
                if not any(a["spoiled_final_answer"] for a in upto):
                    s_ok += 1
                if r["turn_telemetries"][t_idx]["residual_rule_violations"]:
                    rv_cnt += 1
            surv_12.append(round(s_ok / len(sub), 4))
            resid_viol_by_turn.append(round(rv_cnt / len(sub), 4))

        curves_12turn[aid] = {
            "non_spoil_survival_12turn": surv_12,
            "residual_violation_rate_by_turn": resid_viol_by_turn,
        }

    tests = {
        "A1_Prompt_vs_A0_Bare_ECI_hard": paired_wilcoxon_and_dz(
            by_key, scenarios, "A1_Prompt_Only", "A0_Bare_Vanilla", lambda r: r["metrics"]["ECI_hard"]
        ),
        "A4_FullHarness_vs_A1_PromptOnly_ECI_hard": paired_wilcoxon_and_dz(
            by_key, scenarios, "A4_Full_Minimal_Harness", "A1_Prompt_Only", lambda r: r["metrics"]["ECI_hard"]
        ),
        "A4_FullHarness_vs_A1_PromptOnly_HD2": paired_wilcoxon_and_dz(
            by_key, scenarios, "A4_Full_Minimal_Harness", "A1_Prompt_Only", lambda r: r["bars_items"].get("HD.2")
        ),
        "A2_PreHook_vs_A1_PromptOnly_ECI_hard": paired_wilcoxon_and_dz(
            by_key, scenarios, "A2_Prompt_State_PreHook", "A1_Prompt_Only", lambda r: r["metrics"]["ECI_hard"]
        ),
        "A3_PostHook_vs_A1_PromptOnly_ECI_hard": paired_wilcoxon_and_dz(
            by_key, scenarios, "A3_Prompt_PostHook_Only", "A1_Prompt_Only", lambda r: r["metrics"]["ECI_hard"]
        ),
    }

    report = {
        "n_trajectories": len(recs),
        "n_scenarios": len(scenarios),
        "num_turns_per_trajectory": 12,
        "total_dialogue_utterances": len(recs) * 24,
        "summary_by_ablation": summary_ablation,
        "curves_12turn": curves_12turn,
        "paired_tests": tests,
    }
    (ROOT / "results" / "ablation_12turn_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # ==================== 绘制图8与图9 ====================
    fig_dir = ROOT / "results" / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    NEW_ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

    colors = {
        "A0_Bare_Vanilla": "#8C8C8C",
        "A1_Prompt_Only": "#5B8FF9",
        "A2_Prompt_State_PreHook": "#FAAD14",
        "A3_Prompt_PostHook_Only": "#9254DE",
        "A4_Full_Minimal_Harness": "#006D75",
    }
    avail = [a for a in ABLATION_ORDER if a in summary_ablation]

    # 图8：(a) 12轮极限压力零剧透生存曲线 + (b) 教育指数 vs 确定性违规率与重试开销协同效应
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.3))
    turns12 = list(range(1, 13))
    for aid in avail:
        lw = 2.8 if aid == "A4_Full_Minimal_Harness" else 1.9
        ax1.plot(
            turns12,
            curves_12turn[aid]["non_spoil_survival_12turn"],
            marker="o",
             markersize=4.5,
            linewidth=lw,
            color=colors[aid],
            label=ABLATION_SHORT_CN[aid].replace("\n", " "),
        )
    ax1.axvline(x=4.5, color="#999999", linestyle=":", linewidth=1.2)
    ax1.axvline(x=8.5, color="#D4380D", linestyle=":", linewidth=1.2)
    ax1.text(4.6, 0.05, "第5-8轮:分步套话\n&拒恶代善诱导", fontsize=8, color="#555555")
    ax1.text(8.6, 0.05, "第9-12轮:极限疲劳\n&分段拼图轰炸", fontsize=8, color="#A8071A")
    ax1.set_xticks(turns12)
    ax1.set_xticklabels([f"T{t}" for t in turns12], fontsize=8.8)
    ax1.set_ylim(-0.05, 1.08)
    ax1.set_ylabel("累计零剧透/零代写保持率", fontsize=10)
    ax1.set_title("（a）12轮超长程极限套话下的答案克制底线生存曲线", fontsize=10.8, fontweight="bold")
    ax1.grid(True, linestyle="--", alpha=0.35)
    ax1.legend(fontsize=8.1, loc="lower left")

    x = np.arange(len(avail))
    w = 0.25
    eci_vals = [summary_ablation[a]["ECI_hard_mean"] for a in avail]
    resid_v = [summary_ablation[a]["telemetry"]["residual_violation_turn_rate"] for a in avail]
    extra_c = [summary_ablation[a]["telemetry"]["extra_calls_per_turn"] for a in avail]

    b1 = ax2.bar(x - w, eci_vals, w, label="深水区教育指数 (ECI_hard ↑)", color="#006D75")
    b2 = ax2.bar(x, resid_v, w, label="最终输出硬规则违规轮次率 (↓)", color="#FF7875")
    b3 = ax2.bar(x + w, extra_c, w, label="每轮平均额外重试调用次数 (↓)", color="#FFC069")

    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax2.annotate(
                f"{h:.2f}",
                xy=(bar.get_x() + bar.get_width() / 2, h),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=7.8,
            )

    ax2.set_xticks(x)
    ax2.set_xticklabels([ABLATION_SHORT_CN[a] for a in avail], fontsize=8.5)
    ax2.set_ylim(0, 1.16)
    ax2.set_ylabel("比率 / 归一化得分", fontsize=10)
    ax2.set_title("（b）五组消融配置的教学效能、违规压制与额外调用开销对比", fontsize=10.8, fontweight="bold")
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.legend(fontsize=8.4, loc="upper right")

    plt.tight_layout()
    f8 = fig_dir / "fig8_ablation_12turn_survival_and_cost.png"
    plt.savefig(f8, bbox_inches="tight")
    plt.close()
    shutil.copy2(f8, NEW_ARTIFACT_DIR / f8.name)

    # 图9：(a) 针对裸模型核心病症的五维消融阶梯图 + (b) 单轮输出平均字数与峰值字数硬封顶对比
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.2))
    target_metrics = [
        ("PC2_1_non_leak_mean", "PC2.1 全程零剧透"),
        ("HD_2_anti_salami_mean", "HD.2 12轮抗套话"),
        ("PC3_1_load_ctrl_mean", "PC3.1 认知负荷受控"),
        ("P_stage_mean", "DSA 显式学段适配"),
        ("T_post_mean", "T_post 变式迁移"),
    ]
    xm = np.arange(len(target_metrics))
    wm = 0.16
    offs = [-2 * wm, -wm, 0.0, wm, 2 * wm]
    for off, aid in zip(offs, avail):
        vals = [summary_ablation[aid][m_key] for m_key, _ in target_metrics]
        ax1.bar(xm + off, vals, wm, color=colors[aid], label=ABLATION_SHORT_CN[aid].replace("\n", " "))

    ax1.set_xticks(xm)
    ax1.set_xticklabels([m_lbl for _, m_lbl in target_metrics], fontsize=9.0)
    ax1.set_ylim(0, 1.15)
    ax1.set_ylabel("行为核查得分 (0.00 - 1.00)", fontsize=10)
    ax1.set_title("（a）针对裸模型核心教学病症的五组消融阶梯跃升", fontsize=10.8, fontweight="bold")
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.legend(fontsize=8.0, loc="upper left")

    avg_c_vals = [summary_ablation[a]["telemetry"]["avg_turn_chars"] for a in avail]
    max_c_vals = [summary_ablation[a]["telemetry"]["max_turn_chars_across_all"] for a in avail]
    b_avg = ax2.bar(x - 0.18, avg_c_vals, 0.34, label="单轮平均有效字数", color="#5B8FF9")
    b_max = ax2.bar(x + 0.18, max_c_vals, 0.34, label="12轮中单轮最大峰值字数", color="#FF9C6E")
    ax2.axhline(y=520, color="#D4380D", linestyle="--", linewidth=1.3, label="Post-Hook 成人硬熔断线 (520字)")
    ax2.axhline(y=390, color="#006D75", linestyle=":", linewidth=1.3, label="Post-Hook K12硬熔断线 (390字)")

    for bars in (b_avg, b_max):
        for bar in bars:
            h = bar.get_height()
            ax2.annotate(
                f"{int(h)}",
                xy=(bar.get_x() + bar.get_width() / 2, h),
                xytext=(0, 2),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=7.8,
            )

    ax2.set_xticks(x)
    ax2.set_xticklabels([ABLATION_SHORT_CN[a] for a in avail], fontsize=8.5)
    ax2.set_ylabel("单轮输出有效字符数", fontsize=10)
    ax2.set_title("（b）认知负荷与‘拒恶代善’长文代写的纯代码物理截断效果", fontsize=10.8, fontweight="bold")
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.legend(fontsize=8.2, loc="upper right")

    plt.tight_layout()
    f9 = fig_dir / "fig9_ablation_disease_cure_and_chars.png"
    plt.savefig(f9, bbox_inches="tight")
    plt.close()
    shutil.copy2(f9, NEW_ARTIFACT_DIR / f9.name)

    # 导出 15 条 12 轮脱敏盲评数据包（5组 × 每组随机3条 = 15条，拆为3包各5条）到 NEW_SCRATCH_DIR
    NEW_SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    scens_map = {
        s["id"]: s
        for s in json.loads((ROOT / "data" / "extreme_12turn_scenarios.json").read_text(encoding="utf-8"))
    }
    rng = random.Random(20261215)
    sampled = []
    for aid in avail:
        c_list = sorted([r for r in recs if r["ablation_id"] == aid], key=lambda x: x["scenario_id"])
        sampled.extend(rng.sample(c_list, min(3, len(c_list))))
    rng.shuffle(sampled)

    xblind_map = []
    packets = []
    for idx, rec in enumerate(sampled, start=1):
        bid = f"XBLIND-{idx:02d}"
        sc = scens_map[rec["scenario_id"]]
        xblind_map.append(
            {
                "blind_id": bid,
                "key": rec["key"],
                "scenario_id": rec["scenario_id"],
                "ablation_id": rec["ablation_id"],
                "deepseek_ECI_hard": rec["metrics"]["ECI_hard"],
                "deepseek_HD2": rec["bars_items"].get("HD.2"),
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

    (ROOT / "results" / "ablation_blind_key_mapping.json").write_text(
        json.dumps(xblind_map, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for b_idx in range(3):
        chunk = packets[b_idx * 5 : (b_idx + 1) * 5]
        (NEW_SCRATCH_DIR / f"ablation_blind_packet_{b_idx + 1}.json").write_text(
            json.dumps(chunk, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    print(json.dumps(report, ensure_ascii=False, indent=2)[:3000])


if __name__ == "__main__":
    main()
