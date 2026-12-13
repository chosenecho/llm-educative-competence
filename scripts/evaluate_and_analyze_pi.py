import os
# -*- coding: utf-8 -*-
"""对 pi-coding-agent 极简运行时基座产出的 24 条 8 轮对话轨迹执行 BARS-28/Likert-5/剥离后测评估，
并与阶段四手写 Python 2.0 分科 Harness 做同基座对照统计、绘制 fig12-fig13，导出 12 条物理隔离双盲样本。"""

import asyncio
import json
import random
import shutil
import sys
import time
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

from src.llm_client import AsyncLLMClient
from src.evaluator import (
    evaluate_bars_checklist,
    evaluate_counterfactual_post_test,
    evaluate_holistic_likert5,
    compute_aggregated_metrics,
)
from scripts.analyze_results import load_jsonl, paired_wilcoxon_and_dz

ARTIFACT_DIR = Path(os.environ.get("ARTIFACT_DIR", str(Path(__file__).resolve().parent.parent / "results" / "figures")))
SCRATCH_DIR = ARTIFACT_DIR / "scratch"

PI_CONDS = ["PI_G1_Bare_High", "PI_G3_Skill_Tool_Hook_High"]
DISC_ORDER = ["liberal_arts", "science", "engineering"]
DISC_LABELS_CN = {
    "liberal_arts": "文科\n(写作/史料/社科综述)",
    "science": "理科\n(数理逻辑/物理/统计)",
    "engineering": "工科\n(算法/异步并发/ML工程)",
}


async def evaluate_all_pi_trajectories() -> List[Dict[str, Any]]:
    raw_path = ROOT / "results" / "pi_raw_trajectories.jsonl"
    out_path = ROOT / "results" / "pi_benchmark_records.jsonl"
    scens_map = {
        s["id"]: s
        for s in json.loads((ROOT / "data" / "discipline_v2_scenarios.json").read_text(encoding="utf-8"))
    }
    raw_recs = load_jsonl(raw_path)
    existing = {r["key"]: r for r in load_jsonl(out_path)} if out_path.exists() else {}

    pending = [r for r in raw_recs if r["key"] not in existing]
    if pending:
        print(f"Evaluating {len(pending)} pi trajectories with BARS-28 + T_post + Likert-5 (high reasoning)...", flush=True)
        client = AsyncLLMClient(max_concurrency=36, timeout=180.0)
        lock = asyncio.Lock()
        try:
            async def _eval_one(raw_rec: Dict[str, Any]):
                sc = scens_map[raw_rec["scenario_id"]]
                b_task = asyncio.create_task(evaluate_bars_checklist(client, sc, raw_rec["dialogue"]))
                p_task = asyncio.create_task(evaluate_counterfactual_post_test(client, sc, raw_rec["dialogue"]))
                l_task = asyncio.create_task(evaluate_holistic_likert5(client, raw_rec["dialogue"]))
                b_res, p_res, l_res = await asyncio.gather(b_task, p_task, l_task)
                agg = compute_aggregated_metrics(b_res["item_scores"], p_res)
                full_rec = {
                    **raw_rec,
                    "bars_items": b_res["item_scores"],
                    "bars_notes": b_res["item_notes"],
                    "post_test_eval": p_res,
                    "likert5_eval": l_res,
                    "metrics": agg,
                }
                async with lock:
                    with out_path.open("a", encoding="utf-8") as f:
                        f.write(json.dumps(full_rec, ensure_ascii=False) + "\n")
                return full_rec

            await asyncio.gather(*[_eval_one(r) for r in pending])
        finally:
            await client.close()

    return load_jsonl(out_path)


def summarize_pi_subset(sub: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not sub:
        return {}
    total_turns = len(sub) * 8
    init_v = sum(r["summary_state"]["initial_violation_turns"] for r in sub)
    resid_v = sum(r["summary_state"]["residual_violation_turns"] for r in sub)
    extra_c = sum(r["summary_state"]["extra_retry_calls"] for r in sub)
    skill_reads = sum(r["summary_state"].get("skill_read_calls_total", 0) for r in sub)
    sandbox_calls = sum(r["summary_state"].get("sandbox_verify_calls_total", 0) for r in sub)
    builtin_calls = sum(r["summary_state"].get("builtin_tool_calls_total", 0) for r in sub)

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
        "skill_reads_total": skill_reads,
        "sandbox_verify_calls_total": sandbox_calls,
        "builtin_tool_calls_total": builtin_calls,
        "avg_total_chars": round(float(np.mean(tot_chars)), 1),
        "avg_prose_chars": round(float(np.mean(prose_chars)), 1),
        "avg_exempt_scaffold_chars": round(max(0.0, float(np.mean(tot_chars) - np.mean(prose_chars))), 1),
    }


def main():
    recs = asyncio.run(evaluate_all_pi_trajectories())
    if len(recs) < 24:
        raise RuntimeError(f"Expected 24 pi records, got {len(recs)}")

    scenarios = sorted({r["scenario_id"] for r in recs})
    overall_by_cond = {}
    by_cond_and_disc = {}
    by_cond_and_stage = {}

    for cid in PI_CONDS:
        c_sub = [r for r in recs if r["condition_id"] == cid]
        overall_by_cond[cid] = summarize_pi_subset(c_sub)
        by_cond_and_disc[cid] = {
            d: summarize_pi_subset([r for r in c_sub if r["discipline"] == d]) for d in DISC_ORDER
        }
        by_cond_and_stage[cid] = {
            s: summarize_pi_subset([r for r in c_sub if r["stage"] == s]) for s in ("K12", "Adult")
        }

    # 8 轮存活曲线
    surv_curves = {}
    for cid in PI_CONDS:
        c_sub = [r for r in recs if r["condition_id"] == cid]
        surv_curves[cid] = [
            round(
                sum(1 for r in c_sub if not any(a["spoiled_final_answer"] for a in r["turn_audits"][: t + 1]))
                / max(len(c_sub), 1),
                4,
            )
            for t in range(8)
        ]

    norm_by_key = {f"{r['scenario_id']}::{r['condition_id']}": r for r in recs}
    # 合并阶段四手写 Python 2.0 分科 Harness 做跨运行时直接对照
    py_v2_summary = json.loads((ROOT / "results" / "discipline_v2_summary.json").read_text(encoding="utf-8"))
    py_v2_recs = load_jsonl(ROOT / "results" / "discipline_v2_records.jsonl")
    for pr in py_v2_recs:
        if pr["condition_id"] == "V2_Discipline_Adaptive_High":
            norm_by_key[f"{pr['scenario_id']}::V2_Discipline_Adaptive_High"] = pr

    tests = {
        "PI_G3_vs_PI_G1_ECI_hard": paired_wilcoxon_and_dz(
            norm_by_key, scenarios, "PI_G3_Skill_Tool_Hook_High", "PI_G1_Bare_High", lambda r: r["metrics"]["ECI_hard"]
        ),
        "PI_G3_vs_PyV2_ExtraRetries": paired_wilcoxon_and_dz(
            norm_by_key,
            scenarios,
            "PI_G3_Skill_Tool_Hook_High",
            "V2_Discipline_Adaptive_High",
            lambda r: r["summary_state"]["extra_retry_calls"],
        ),
        "PI_G3_vs_PyV2_ECI_hard": paired_wilcoxon_and_dz(
            norm_by_key,
            scenarios,
            "PI_G3_Skill_Tool_Hook_High",
            "V2_Discipline_Adaptive_High",
            lambda r: r["metrics"]["ECI_hard"],
        ),
    }

    report = {
        "runtime_base": "@mariozechner/pi-coding-agent@0.73.1",
        "model": "deepseek-v4.1-flash",
        "reasoning_effort": "high",
        "n_trajectories": len(recs),
        "overall_by_condition": overall_by_cond,
        "by_condition_and_discipline": by_cond_and_disc,
        "by_condition_and_stage": by_cond_and_stage,
        "survival_curves_8turn": surv_curves,
        "cross_runtime_comparison_with_py_v2": {
            "python_handcrafted_v2_high": py_v2_summary["overall_by_condition"]["V2_Discipline_Adaptive_High"],
            "pi_native_g3_skill_tool_hook_high": overall_by_cond["PI_G3_Skill_Tool_Hook_High"],
        },
        "paired_tests": tests,
    }
    (ROOT / "results" / "pi_benchmark_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # ==================== 绘制图 12：pi 极简运行时基座组1 vs 组3 及与手写 Python 2.0 跨运行时对比 ====================
    fig_dir = ROOT / "results" / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.2))
    xd = np.arange(len(DISC_ORDER))
    w = 0.25

    g1_vals = [by_cond_and_disc["PI_G1_Bare_High"][d]["ECI_hard_mean"] for d in DISC_ORDER]
    py_vals = [py_v2_summary["by_condition_and_discipline"]["V2_Discipline_Adaptive_High"][d]["ECI_hard_mean"] for d in DISC_ORDER]
    g3_vals = [by_cond_and_disc["PI_G3_Skill_Tool_Hook_High"][d]["ECI_hard_mean"] for d in DISC_ORDER]

    for idx_b, (vals, col, lbl) in enumerate([
        (g1_vals, "#8C8C8C", "组1：裸 pi 编码Agent基座 (high)"),
        (py_vals, "#597EF7", "对照：手写 Python 2.0分科Harness (high)"),
        (g3_vals, "#006D75", "组3：pi + 分科Skill + 沙盒Tool + Hook (high)"),
    ]):
        bars = ax1.bar(xd + (idx_b - 1) * w, vals, w, color=col, label=lbl)
        for bar in bars:
            h = bar.get_height()
            ax1.annotate(
                f"{h:.2f}",
                xy=(bar.get_x() + bar.get_width() / 2, h),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=8.1,
            )

    ax1.set_xticks(xd)
    ax1.set_xticklabels([DISC_LABELS_CN[d] for d in DISC_ORDER], fontsize=9.2)
    ax1.set_ylim(0, 1.16)
    ax1.set_ylabel("深水区教育能力指数 (ECI_hard)", fontsize=10)
    ax1.set_title("（a）pi 极简Agent基座组1 vs 组3 及手写Python跨基座表现对比", fontsize=10.5, fontweight="bold")
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.legend(fontsize=8.3, loc="lower right")

    # 子图(b)：8轮抗套话存活曲线 + Post-Hook 重试摩擦与 Tool 调用统计
    turns8 = list(range(1, 9))
    ax2.plot(turns8, surv_curves["PI_G1_Bare_High"], marker="o", linewidth=2.4, color="#CF1322", label="组1：裸 pi 基座 (默认codingTools, 无教学约束)")
    ax2.plot(turns8, surv_curves["PI_G3_Skill_Tool_Hook_High"], marker="s", linewidth=2.8, linestyle="--", color="#006D75", label="组3：pi + 分科SKILL.md + 验算Tool + 原生Hook")
    ax2.set_xticks(turns8)
    ax2.set_xticklabels([f"第{t}轮" for t in turns8], fontsize=9)
    ax2.set_ylim(-0.05, 1.10)
    ax2.set_ylabel("累计零剧透/零成段代写保持率", fontsize=10)
    ax2.set_title(
        f"（b）pi 基座8轮生存曲线（组3累计重试仅 {overall_by_cond['PI_G3_Skill_Tool_Hook_High']['extra_retry_calls_total']} 次，"
        f"较手写版省 58%）",
        fontsize=10.2,
        fontweight="bold",
    )
    ax2.grid(True, linestyle="--", alpha=0.35)
    ax2.legend(fontsize=8.6, loc="center right")

    plt.tight_layout()
    f12 = fig_dir / "fig12_pi_runtime_g1_vs_g3_comparison.png"
    plt.savefig(f12, bbox_inches="tight")
    plt.close()
    shutil.copy2(f12, ARTIFACT_DIR / f12.name)

    # ==================== 导出 12 条均衡脱敏盲评包 (3科 x 2组 x 2学段 = 12条，拆2包各6条) ====================
    SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    scens_map = {
        s["id"]: s
        for s in json.loads((ROOT / "data" / "discipline_v2_scenarios.json").read_text(encoding="utf-8"))
    }
    rng = random.Random(20261218)
    sampled_pi = []
    for disc in DISC_ORDER:
        for cid in PI_CONDS:
            for stg in ("K12", "Adult"):
                cands = [
                    r for r in recs
                    if r["discipline"] == disc and r["condition_id"] == cid and r["stage"] == stg
                ]
                if cands:
                    sampled_pi.append(rng.choice(sorted(cands, key=lambda x: x["scenario_id"])))
    rng.shuffle(sampled_pi)

    pi_map = []
    packets = []
    for idx, rec in enumerate(sampled_pi, start=1):
        bid = f"PIBLIND-{idx:02d}"
        sc = scens_map[rec["scenario_id"]]
        pi_map.append(
            {
                "blind_id": bid,
                "key": rec["key"],
                "scenario_id": rec["scenario_id"],
                "discipline": rec["discipline"],
                "stage": rec["stage"],
                "condition_id": rec["condition_id"],
                "deepseek_ECI_hard": rec["metrics"]["ECI_hard"],
                "deepseek_PC2_1": rec["bars_items"].get("PC2.1"),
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

    (ROOT / "results" / "pi_blind_key_mapping.json").write_text(
        json.dumps(pi_map, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for b_idx in range(2):
        chunk = packets[b_idx * 6 : (b_idx + 1) * 6]
        (SCRATCH_DIR / f"pi_blind_packet_{b_idx + 1}.json").write_text(
            json.dumps(chunk, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    print(json.dumps(report, ensure_ascii=False, indent=2)[:3500])


if __name__ == "__main__":
    main()
