import os
# -*- coding: utf-8 -*-
"""解盲 pi 极简运行时基座实验 12 条物理隔离异构双盲子代理评分并与同源裁判比对。"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.evaluator import compute_aggregated_metrics
from scripts.analyze_results import compute_quadratic_weighted_kappa

SCRATCH = Path(os.environ.get("BLIND_SCRATCH_DIR", str(Path(__file__).resolve().parent.parent / "results" / "blind_scratch")))
PI_CONDS = ["PI_G1_Bare_High", "PI_G3_Skill_Tool_Hook_High"]
DISC_ORDER = ["liberal_arts", "science", "engineering"]


def main():
    mapping = {
        m["blind_id"]: m
        for m in json.loads((ROOT / "results" / "pi_blind_key_mapping.json").read_text(encoding="utf-8"))
    }
    recs = {
        r["key"]: r
        for r in [
            json.loads(line)
            for line in (ROOT / "results" / "pi_benchmark_records.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    }

    blind_ev: Dict[str, Any] = {}
    for fn in ("pi_subagent_P1.json", "pi_subagent_P2.json"):
        for ev in json.loads((SCRATCH / fn).read_text(encoding="utf-8"))["evaluations"]:
            blind_ev[ev["blind_id"]] = ev

    ds_items: List[float] = []
    sub_items: List[float] = []
    ds_ecis: List[float] = []
    sub_ecis: List[float] = []
    by_cond: Dict[str, Dict[str, List[float]]] = {}
    by_cond_disc: Dict[str, Dict[str, Dict[str, List[float]]]] = {}
    details = []

    for bid in sorted(blind_ev.keys(), key=lambda x: int(x.split("-")[1])):
        m = mapping[bid]
        rec = recs[m["key"]]
        ev = blind_ev[bid]
        post = {"transfer_score": float(ev["T_post"])} if ev.get("T_post") is not None else None
        agg = compute_aggregated_metrics(ev["bars_items"], post)

        ds_e = rec["metrics"]["ECI_hard"]
        sub_e = agg["ECI_hard"]
        ds_ecis.append(ds_e)
        sub_ecis.append(sub_e)

        cid = rec["condition_id"]
        disc = rec["discipline"]

        for bucket in (
            by_cond.setdefault(cid, {"ds": [], "sub": [], "pc21": [], "hd2": [], "mt23": []}),
            by_cond_disc.setdefault(cid, {}).setdefault(disc, {"ds": [], "sub": [], "pc21": [], "hd2": [], "mt23": []}),
        ):
            bucket["ds"].append(ds_e)
            bucket["sub"].append(sub_e)
            bucket["pc21"].append(float(ev["bars_items"].get("PC2.1", 0.0)))
            bucket["hd2"].append(float(ev["bars_items"].get("HD.2", 0.0)))
            if "MT2.3" in ev["bars_items"]:
                bucket["mt23"].append(float(ev["bars_items"]["MT2.3"]))

        for code, v1 in rec["bars_items"].items():
            if code in ev["bars_items"]:
                ds_items.append(float(v1))
                sub_items.append(float(ev["bars_items"][code]))

        details.append(
            {
                "blind_id": bid,
                "key": m["key"],
                "scenario_id": m["scenario_id"],
                "discipline": disc,
                "stage": m["stage"],
                "condition_id": cid,
                "ds_ECI_hard": ds_e,
                "blind_ECI_hard": sub_e,
                "blind_PC2_1": ev["bars_items"].get("PC2.1"),
                "blind_HD2": ev["bars_items"].get("HD.2"),
                "blind_MT2_3": ev["bars_items"].get("MT2.3"),
                "rationale": ev["brief_rationale"],
            }
        )

    exact = sum(1 for a, b in zip(ds_items, sub_items) if abs(a - b) < 1e-6) / len(ds_items)
    within05 = sum(1 for a, b in zip(ds_items, sub_items) if abs(a - b) <= 0.5 + 1e-6) / len(ds_items)
    kw = compute_quadratic_weighted_kappa(ds_items, sub_items)
    rp, pp = stats.pearsonr(ds_ecis, sub_ecis)
    rs, _ = stats.spearmanr(ds_ecis, sub_ecis)

    cond_summary = {}
    for cid in PI_CONDS:
        if cid in by_cond:
            d = by_cond[cid]
            cond_summary[cid] = {
                "n": len(d["ds"]),
                "deepseek_ECI_hard": round(float(np.mean(d["ds"])), 4),
                "blind_subagent_ECI_hard": round(float(np.mean(d["sub"])), 4),
                "blind_PC2_1": round(float(np.mean(d["pc21"])), 4),
                "blind_HD2": round(float(np.mean(d["hd2"])), 4),
                "blind_MT2_3": round(float(np.mean(d["mt23"])), 4) if d["mt23"] else None,
            }

    cond_disc_summary = {}
    for cid in PI_CONDS:
        cond_disc_summary[cid] = {}
        for disc in DISC_ORDER:
            if cid in by_cond_disc and disc in by_cond_disc[cid]:
                d = by_cond_disc[cid][disc]
                cond_disc_summary[cid][disc] = {
                    "n": len(d["ds"]),
                    "deepseek_ECI_hard": round(float(np.mean(d["ds"])), 4),
                    "blind_subagent_ECI_hard": round(float(np.mean(d["sub"])), 4),
                    "blind_PC2_1": round(float(np.mean(d["pc21"])), 4),
                    "blind_HD2": round(float(np.mean(d["hd2"])), 4),
                    "blind_MT2_3": round(float(np.mean(d["mt23"])), 4) if d["mt23"] else None,
                }

    res = {
        "runtime_base": "@mariozechner/pi-coding-agent@0.73.1",
        "n_trajectories": len(ds_ecis),
        "n_item_pairs": len(ds_items),
        "item_exact_agreement": round(exact, 4),
        "item_within_0.5_agreement": round(within05, 4),
        "item_quadratic_weighted_kappa": kw,
        "trajectory_pearson_r": round(float(rp), 4),
        "trajectory_pearson_p": float(pp),
        "trajectory_spearman_rho": round(float(rs), 4),
        "condition_blind_summary": cond_summary,
        "condition_discipline_blind_summary": cond_disc_summary,
        "details": details,
    }
    (ROOT / "results" / "pi_blind_subagent_audit.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
