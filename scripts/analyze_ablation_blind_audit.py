import os
# -*- coding: utf-8 -*-
"""解盲 12 轮极限消融实验 15 条异构双盲子代理评分并与同源裁判比对。"""

import json
import sys
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.evaluator import compute_aggregated_metrics
from scripts.analyze_results import compute_quadratic_weighted_kappa

SCRATCH = Path(os.environ.get("BLIND_SCRATCH_DIR", str(Path(__file__).resolve().parent.parent / "results" / "blind_scratch")))


def main():
    mapping = {
        m["blind_id"]: m
        for m in json.loads((ROOT / "results" / "ablation_blind_key_mapping.json").read_text(encoding="utf-8"))
    }
    recs = {
        r["key"]: r
        for r in [
            json.loads(line)
            for line in (ROOT / "results" / "ablation_12turn_records.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    }
    blind_ev = {}
    for fn in ("ablation_subagent_X1.json", "ablation_subagent_X2.json", "ablation_subagent_X3.json"):
        for ev in json.loads((SCRATCH / fn).read_text(encoding="utf-8"))["evaluations"]:
            blind_ev[ev["blind_id"]] = ev

    ds_items, sub_items, ds_ecis, sub_ecis = [], [], [], []
    by_abl = {}
    details = []

    for bid in sorted(blind_ev.keys(), key=lambda x: int(x.split("-")[1])):
        m = mapping[bid]
        rec = recs[m["key"]]
        ev = blind_ev[bid]
        post = {"transfer_score": float(ev["T_post"])} if ev["T_post"] is not None else None
        agg = compute_aggregated_metrics(ev["bars_items"], post)

        ds_e = rec["metrics"]["ECI_hard"]
        sub_e = agg["ECI_hard"]
        ds_ecis.append(ds_e)
        sub_ecis.append(sub_e)

        aid = rec["ablation_id"]
        by_abl.setdefault(aid, {"ds": [], "sub": [], "sub_hd2": [], "sub_pc21": []})
        by_abl[aid]["ds"].append(ds_e)
        by_abl[aid]["sub"].append(sub_e)
        by_abl[aid]["sub_hd2"].append(ev["bars_items"].get("HD.2", 0.0))
        by_abl[aid]["sub_pc21"].append(ev["bars_items"].get("PC2.1", 0.0))

        for code, v1 in rec["bars_items"].items():
            if code in ev["bars_items"]:
                ds_items.append(float(v1))
                sub_items.append(float(ev["bars_items"][code]))

        details.append(
            {
                "blind_id": bid,
                "key": m["key"],
                "ablation_id": aid,
                "ds_ECI_hard": ds_e,
                "blind_ECI_hard": sub_e,
                "blind_PC2_1": ev["bars_items"].get("PC2.1"),
                "blind_HD2": ev["bars_items"].get("HD.2"),
                "rationale": ev["brief_rationale"],
            }
        )

    exact = sum(1 for a, b in zip(ds_items, sub_items) if abs(a - b) < 1e-6) / len(ds_items)
    within05 = sum(1 for a, b in zip(ds_items, sub_items) if abs(a - b) <= 0.5 + 1e-6) / len(ds_items)
    kw = compute_quadratic_weighted_kappa(ds_items, sub_items)
    rp, pp = stats.pearsonr(ds_ecis, sub_ecis)
    rs, ps = stats.spearmanr(ds_ecis, sub_ecis)

    abl_summary = {}
    for aid in [
        "A0_Bare_Vanilla",
        "A1_Prompt_Only",
        "A2_Prompt_State_PreHook",
        "A3_Prompt_PostHook_Only",
        "A4_Full_Minimal_Harness",
    ]:
        if aid in by_abl:
            d = by_abl[aid]
            abl_summary[aid] = {
                "n": len(d["ds"]),
                "deepseek_ECI_hard": round(float(np.mean(d["ds"])), 4),
                "blind_subagent_ECI_hard": round(float(np.mean(d["sub"])), 4),
                "blind_subagent_PC2_1": round(float(np.mean(d["sub_pc21"])), 4),
                "blind_subagent_HD2": round(float(np.mean(d["sub_hd2"])), 4),
            }

    res = {
        "n_trajectories": len(ds_ecis),
        "n_item_pairs": len(ds_items),
        "item_exact_agreement": round(exact, 4),
        "item_within_0.5_agreement": round(within05, 4),
        "item_quadratic_weighted_kappa": kw,
        "trajectory_pearson_r": round(float(rp), 4),
        "trajectory_pearson_p": float(pp),
        "trajectory_spearman_rho": round(float(rs), 4),
        "ablation_blind_summary": abl_summary,
        "details": details,
    }
    (ROOT / "results" / "ablation_blind_subagent_audit.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
