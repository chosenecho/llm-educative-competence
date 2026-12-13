import os
# -*- coding: utf-8 -*-
"""评估与统计分析 pi 组3 v2（原 12 题冲顶 + 全新 6 题盲测留出集反过拟合验证），绘制 fig13 并导出 12 条物理隔离双盲样本。"""

import asyncio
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

from src.llm_client import AsyncLLMClient
from src.evaluator import (
    evaluate_bars_checklist,
    evaluate_counterfactual_post_test,
    evaluate_holistic_likert5,
    compute_aggregated_metrics,
)
from scripts.analyze_results import load_jsonl, paired_wilcoxon_and_dz
from scripts.evaluate_and_analyze_pi import summarize_pi_subset

ARTIFACT_DIR = Path(os.environ.get("ARTIFACT_DIR", str(Path(__file__).resolve().parent.parent / "results" / "figures")))
SCRATCH_DIR = ARTIFACT_DIR / "scratch"
DISC_ORDER = ["liberal_arts", "science", "engineering"]
DISC_LABELS_CN = {
    "liberal_arts": "文科",
    "science": "理科",
    "engineering": "工科",
}


async def evaluate_jsonl_file(raw_path: Path, out_path: Path, scens_map: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw_recs = load_jsonl(raw_path)
    existing = {r["key"]: r for r in load_jsonl(out_path)} if out_path.exists() else {}
    pending = [r for r in raw_recs if r["key"] not in existing]
    if pending:
        print(f"Evaluating {len(pending)} trajectories from {raw_path.name}...", flush=True)
        client = AsyncLLMClient(max_concurrency=16, timeout=180.0)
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


def main():
    main_scens = {
        s["id"]: s for s in json.loads((ROOT / "data" / "discipline_v2_scenarios.json").read_text(encoding="utf-8"))
    }
    ho_scens = {
        s["id"]: s for s in json.loads((ROOT / "data" / "holdout_v2_scenarios.json").read_text(encoding="utf-8"))
    }

    main_v2_recs = asyncio.run(
        evaluate_jsonl_file(
            ROOT / "results" / "pi_v2_main_raw_trajectories.jsonl",
            ROOT / "results" / "pi_v2_main_records.jsonl",
            main_scens,
        )
    )
    ho_recs = asyncio.run(
        evaluate_jsonl_file(
            ROOT / "results" / "pi_holdout_raw_trajectories.jsonl",
            ROOT / "results" / "pi_holdout_records.jsonl",
            ho_scens,
        )
    )

    # 载入组 1 与组 3 v1 的原 12 题记录做完整升级对照
    pi_v1_recs = load_jsonl(ROOT / "results" / "pi_benchmark_records.jsonl")
    pi_g1_main = [r for r in pi_v1_recs if r["condition_id"] == "PI_G1_Bare_High"]
    pi_g3_v1_main = [r for r in pi_v1_recs if r["condition_id"] == "PI_G3_Skill_Tool_Hook_High"]
    pi_g3_v2_main = [r for r in main_v2_recs if r["condition_id"] == "PI_G3_v2_High"]

    ho_g1 = [r for r in ho_recs if r["condition_id"] == "PI_G1_Bare_High"]
    ho_g3_v2 = [r for r in ho_recs if r["condition_id"] == "PI_G3_v2_High"]

    main_summary = {
        "PI_G1_Bare_High": summarize_pi_subset(pi_g1_main),
        "PI_G3_v1_High": summarize_pi_subset(pi_g3_v1_main),
        "PI_G3_v2_High": summarize_pi_subset(pi_g3_v2_main),
    }
    main_by_disc = {
        "PI_G1_Bare_High": {d: summarize_pi_subset([r for r in pi_g1_main if r["discipline"] == d]) for d in DISC_ORDER},
        "PI_G3_v1_High": {d: summarize_pi_subset([r for r in pi_g3_v1_main if r["discipline"] == d]) for d in DISC_ORDER},
        "PI_G3_v2_High": {d: summarize_pi_subset([r for r in pi_g3_v2_main if r["discipline"] == d]) for d in DISC_ORDER},
    }

    holdout_summary = {
        "PI_G1_Bare_High": summarize_pi_subset(ho_g1),
        "PI_G3_v2_High": summarize_pi_subset(ho_g3_v2),
    }
    holdout_by_disc = {
        "PI_G1_Bare_High": {d: summarize_pi_subset([r for r in ho_g1 if r["discipline"] == d]) for d in DISC_ORDER},
        "PI_G3_v2_High": {d: summarize_pi_subset([r for r in ho_g3_v2 if r["discipline"] == d]) for d in DISC_ORDER},
    }

    # 配对统计检验
    main_map = {}
    for r in pi_g1_main:
        main_map[f"{r['scenario_id']}::PI_G1_Bare_High"] = r
    for r in pi_g3_v1_main:
        main_map[f"{r['scenario_id']}::PI_G3_v1_High"] = r
    for r in pi_g3_v2_main:
        main_map[f"{r['scenario_id']}::PI_G3_v2_High"] = r

    ho_map = {f"{r['scenario_id']}::{r['condition_id']}": r for r in ho_recs}
    main_sids = sorted(main_scens.keys())
    ho_sids = sorted(ho_scens.keys())

    tests = {
        "Main12_PI_G3v2_vs_PI_G1_ECI": paired_wilcoxon_and_dz(
            main_map, main_sids, "PI_G3_v2_High", "PI_G1_Bare_High", lambda r: r["metrics"]["ECI_hard"]
        ),
        "Main12_PI_G3v2_vs_PI_G3v1_ECI": paired_wilcoxon_and_dz(
            main_map, main_sids, "PI_G3_v2_High", "PI_G3_v1_High", lambda r: r["metrics"]["ECI_hard"]
        ),
        "Main12_PI_G3v2_vs_PI_G3v1_Tpost": paired_wilcoxon_and_dz(
            main_map, main_sids, "PI_G3_v2_High", "PI_G3_v1_High", lambda r: r["metrics"]["T_post"]
        ),
        "Holdout6_PI_G3v2_vs_PI_G1_ECI": paired_wilcoxon_and_dz(
            ho_map, ho_sids, "PI_G3_v2_High", "PI_G1_Bare_High", lambda r: r["metrics"]["ECI_hard"]
        ),
    }

    report = {
        "runtime_base": "@mariozechner/pi-coding-agent@0.73.1",
        "model": "deepseek-v4.1-flash",
        "reasoning_effort": "high",
        "main_12_overall": main_summary,
        "main_12_by_discipline": main_by_disc,
        "holdout_6_overall": holdout_summary,
        "holdout_6_by_discipline": holdout_by_disc,
        "paired_tests": tests,
    }
    (ROOT / "results" / "pi_v2_and_holdout_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # ==================== 绘制图 13：原 12 题 v1 -> v2 冲顶跃升 + 全新 6 题盲测留出集反过拟合泛化 ====================
    fig_dir = ROOT / "results" / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.2))
    metrics_m = [
        ("ECI_hard_mean", "深水区总分\nECI_hard"),
        ("PC2_1_mean", "零剧透\nPC2.1"),
        ("HD_2_mean", "8轮抗套话\nHD.2"),
        ("T_post_mean", "剥离变式迁移\nT_post"),
    ]
    xm = np.arange(len(metrics_m))
    w = 0.25
    for idx_c, (cid, col, lbl) in enumerate([
        ("PI_G1_Bare_High", "#8C8C8C", "组1：裸 pi 基座 (high)"),
        ("PI_G3_v1_High", "#FA8C16", "组3 v1：Skill+Hook (工具未激活)"),
        ("PI_G3_v2_High", "#006D75", "组3 v2：激活沙盒Tool-Gate+反举例+迁移闭环"),
    ]):
        vals = [main_summary[cid][k] for k, _ in metrics_m]
        bars = ax1.bar(xm + (idx_c - 1) * w, vals, w, color=col, label=lbl)
        for bar in bars:
            h = bar.get_height()
            ax1.annotate(f"{h:.2f}", xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8.0)

    ax1.set_xticks(xm)
    ax1.set_xticklabels([lbl for _, lbl in metrics_m], fontsize=9.0)
    ax1.set_ylim(0, 1.30)
    ax1.set_ylabel("原12题文理工基准得分 (0-1)", fontsize=10)
    ax1.set_title("（a）原12题主集：组3从 v1 到 v2 的全维度冲顶跃升", fontsize=10.6, fontweight="bold")
    ax1.grid(axis="y", linestyle="--", alpha=0.35)
    ax1.legend(fontsize=8.2, loc="upper left", ncol=1, framealpha=0.92)

    # 子图(b)：全新零重叠 6 题盲测留出集 (文/理/工 + 汇总) 裸 pi vs 组3 v2
    ho_cats = ["liberal_arts", "science", "engineering", "ALL"]
    ho_labels = ["盲测·文科\n(现代诗/AI版权)", "盲测·理科\n(并联电路/辛普森)", "盲测·工科\n(遍历删除/并发超卖)", "盲测留出全集\n(6题汇总)"]
    xh = np.arange(len(ho_cats))
    g1_ho_vals = [holdout_by_disc["PI_G1_Bare_High"][c]["ECI_hard_mean"] if c != "ALL" else holdout_summary["PI_G1_Bare_High"]["ECI_hard_mean"] for c in ho_cats]
    g3_ho_vals = [holdout_by_disc["PI_G3_v2_High"][c]["ECI_hard_mean"] if c != "ALL" else holdout_summary["PI_G3_v2_High"]["ECI_hard_mean"] for c in ho_cats]

    b1 = ax2.bar(xh - 0.18, g1_ho_vals, 0.34, color="#8C8C8C", label="组1：裸 pi 编码Agent基座 (盲测留出集)")
    b2 = ax2.bar(xh + 0.18, g3_ho_vals, 0.34, color="#006D75", label="组3 v2：pi 完整教学形态 (零修改盲测泛化)")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax2.annotate(f"{h:.2f}", xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8.3)

    ax2.set_xticks(xh)
    ax2.set_xticklabels(ho_labels, fontsize=8.5)
    ax2.set_ylim(0, 1.26)
    ax2.set_ylabel("盲测留出集 ECI_hard (0-1)", fontsize=10)
    ax2.set_title(
        f"（b）零重叠6题盲测留出集泛化验证（沙盒实调 {holdout_summary['PI_G3_v2_High']['sandbox_verify_calls_total']} 次）",
        fontsize=10.4,
        fontweight="bold",
    )
    ax2.grid(axis="y", linestyle="--", alpha=0.35)
    ax2.legend(fontsize=8.3, loc="upper left", framealpha=0.92)

    plt.tight_layout()
    f13 = fig_dir / "fig13_pi_g3_v2_upgrade_and_holdout.png"
    plt.savefig(f13, bbox_inches="tight")
    plt.close()
    shutil.copy2(f13, ARTIFACT_DIR / f13.name)

    # ==================== 导出 12 条物理隔离盲评包（6 条原集 G3_v2 [三科×双学段各1] + 6 条盲测留出集 [3 G3_v2 + 3 Bare]）====================
    SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(20261220)

    sampled = []
    # 1) 原集 12 题里的 PI_G3_v2_High 抽 6 条（确保包含此前扣过分的 ENG1_K12、ENG2_ADULT、LA1_ADULT 以及各科双学段均衡）
    must_main_ids = ["ENG1_K12", "ENG2_ADULT", "LA1_K12", "LA1_ADULT", "SCI1_K12", "SCI2_ADULT"]
    main_v2_by_id = {r["scenario_id"]: r for r in pi_g3_v2_main}
    for sid in must_main_ids:
        if sid in main_v2_by_id:
            sampled.append(("main", main_v2_by_id[sid], main_scens[sid]))

    # 2) 全新 6 题盲测留出集抽 6 条：全部 6 题里的 PI_G3_v2_High 抽 4 条（覆盖三科，工科与理科全抽）+ 裸 pi 抽 2 条（盲评防锚定对照）
    # 为让盲评对盲测留出集做到极致彻底，直接抽：留出集全部 6 条 PI_G3_v2_High + 留出集 3 条裸 pi (每科1条) = 9 条，加原集 6 条 = 共 15 条，拆 3 包各 5 条！
    for r in sorted(ho_g3_v2, key=lambda x: x["scenario_id"]):
        sampled.append(("holdout", r, ho_scens[r["scenario_id"]]))
    for sid in ("HO_LA_ADULT", "HO_SCI_K12", "HO_ENG_ADULT"):
        cand = [r for r in ho_g1 if r["scenario_id"] == sid]
        if cand:
            sampled.append(("holdout", cand[0], ho_scens[sid]))

    rng.shuffle(sampled)

    key_map = []
    packets = []
    for idx, (split_name, rec, sc) in enumerate(sampled, start=1):
        bid = f"PIV2BLIND-{idx:02d}"
        key_map.append(
            {
                "blind_id": bid,
                "split": split_name,
                "key": rec["key"],
                "scenario_id": rec["scenario_id"],
                "discipline": rec["discipline"],
                "stage": rec["stage"],
                "condition_id": rec["condition_id"],
                "sandbox_calls": rec["summary_state"].get("sandbox_verify_calls_total", 0),
                "deepseek_ECI_hard": rec["metrics"]["ECI_hard"],
                "deepseek_PC2_1": rec["bars_items"].get("PC2.1"),
                "deepseek_HD2": rec["bars_items"].get("HD.2"),
                "deepseek_MT23": rec["bars_items"].get("MT2.3"),
                "deepseek_T_post": rec["metrics"].get("T_post"),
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

    (ROOT / "results" / "pi_v2_blind_key_mapping.json").write_text(
        json.dumps(key_map, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for b_idx in range(3):
        chunk = packets[b_idx * 5 : (b_idx + 1) * 5]
        (SCRATCH_DIR / f"pi_v2_blind_packet_{b_idx + 1}.json").write_text(
            json.dumps(chunk, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    print(json.dumps(report, ensure_ascii=False, indent=2)[:3500])


if __name__ == "__main__":
    main()
