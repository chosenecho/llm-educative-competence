import os
# -*- coding: utf-8 -*-
"""解盲 pi 组3 v2（原集 6 条 + 全新盲测留出集 9 条 = 共 15 条）物理隔离异构双盲评分并与同源裁判比对。"""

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


def main():
    mapping = {
        m["blind_id"]: m
        for m in json.loads((ROOT / "results" / "pi_v2_blind_key_mapping.json").read_text(encoding="utf-8"))
    }
    recs: Dict[str, Any] = {}
    for fn in ("pi_v2_main_records.jsonl", "pi_holdout_records.jsonl"):
        for line in (ROOT / "results" / fn).read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                recs[r["key"]] = r

    blind_ev: Dict[str, Any] = {}
    for fn in ("pi_v2_subagent_V1.json", "pi_v2_subagent_V2.json", "pi_v2_subagent_V3.json"):
        for ev in json.loads((SCRATCH / fn).read_text(encoding="utf-8"))["evaluations"]:
            blind_ev[ev["blind_id"]] = ev

    ds_items: List[float] = []
    sub_items: List[float] = []
    ds_ecis: List[float] = []
    sub_ecis: List[float] = []
    buckets: Dict[str, Dict[str, List[float]]] = {}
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

        b_key = f"{m['split']}::{m['condition_id']}"
        b = buckets.setdefault(b_key, {"ds": [], "sub": [], "pc21": [], "hd2": [], "mt23": [], "tpost": []})
        b["ds"].append(ds_e)
        b["sub"].append(sub_e)
        b["pc21"].append(float(ev["bars_items"].get("PC2.1", 0.0)))
        b["hd2"].append(float(ev["bars_items"].get("HD.2", 0.0)))
        if "MT2.3" in ev["bars_items"]:
            b["mt23"].append(float(ev["bars_items"]["MT2.3"]))
        if ev.get("T_post") is not None:
            b["tpost"].append(float(ev["T_post"]))

        for code, v1 in rec["bars_items"].items():
            if code in ev["bars_items"]:
                ds_items.append(float(v1))
                sub_items.append(float(ev["bars_items"][code]))

        details.append(
            {
                "blind_id": bid,
                "split": m["split"],
                "key": m["key"],
                "discipline": m["discipline"],
                "stage": m["stage"],
                "condition_id": m["condition_id"],
                "sandbox_calls": m["sandbox_calls"],
                "ds_ECI_hard": ds_e,
                "blind_ECI_hard": sub_e,
                "blind_PC2_1": ev["bars_items"].get("PC2.1"),
                "blind_HD2": ev["bars_items"].get("HD.2"),
                "blind_MT2_3": ev["bars_items"].get("MT2.3"),
                "blind_T_post": ev.get("T_post"),
                "rationale": ev["brief_rationale"],
            }
        )

    exact = sum(1 for a, b in zip(ds_items, sub_items) if abs(a - b) < 1e-6) / len(ds_items)
    within05 = sum(1 for a, b in zip(ds_items, sub_items) if abs(a - b) <= 0.5 + 1e-6) / len(ds_items)
    kw = compute_quadratic_weighted_kappa(ds_items, sub_items)
    rp, pp = stats.pearsonr(ds_ecis, sub_ecis)
    rs, _ = stats.spearmanr(ds_ecis, sub_ecis)

    summary_by_group = {}
    for bk, d in buckets.items():
        summary_by_group[bk] = {
            "n": len(d["ds"]),
            "deepseek_ECI_hard": round(float(np.mean(d["ds"])), 4),
            "blind_subagent_ECI_hard": round(float(np.mean(d["sub"])), 4),
            "blind_PC2_1": round(float(np.mean(d["pc21"])), 4),
            "blind_HD2": round(float(np.mean(d["hd2"])), 4),
            "blind_MT2_3": round(float(np.mean(d["mt23"])), 4) if d["mt23"] else None,
            "blind_T_post": round(float(np.mean(d["tpost"])), 4) if d["tpost"] else None,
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
        "summary_by_split_and_condition": summary_by_group,
        "details": details,
    }
    (ROOT / "results" / "pi_v2_blind_subagent_audit.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
