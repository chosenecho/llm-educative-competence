"""Offline-only M3 rehearsal audit and coordinator kit. Never admits humans or calls an LLM."""
from __future__ import annotations

import argparse
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import sys
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.m3_blind_review import review
from src.learning.calibration import calibrate, export_packets, ROLES, VERSIONS
from src.learning.live_check import CASES, REFS, ROUTE
from src.learning.pilot import LESSON
from src.learning.pilot_report import analyze, rehearse, render

DOCS = ROOT / "docs/m3"
EVIDENCE = DOCS / "evidence"
MODEL_IDS = (ROUTE, "deepseek-v4.1-flash", "group/auto-deepseek-v4-1-flash")


def check(condition, label):
    if not condition:
        raise ValueError(label)


def read(file):
    return file.read_text(encoding="utf-8")


def verify_files(files, root=ROOT):
    check(bool(files), "empty freeze")
    for name, digest in files.items():
        file = (root / name).resolve()
        check(file.is_relative_to(root) and file.is_file() and
              sha256(read(file).encode()).hexdigest() == digest, f"file mismatch: {name}")
    return len(files)


def live_evidence(record):
    check(record["kind"] == "gateway" and record["synthetic"] is True and
          record["status"] == "pass" and record["step"] == "complete" and record["retries"] == 0 and
          record["material"] == LESSON["version"] and record["route"] == ROUTE, "gateway evidence")
    rows = record["rows"]
    check([r["mode"] for r in rows] == list(CASES), "mode coverage")
    totals = dict(input_tokens=0, output_tokens=0)
    rates = [Decimal(record["rates_per_token"][key]) for key in ("prompt", "completion")]
    check(all(r.is_finite() and r > 0 for r in rates), "pricing")
    total = Decimal(0)
    for r in rows:
        check(r["status"] == "pass" and r["sent"] is True and r["reported_model"] in MODEL_IDS and
              set(REFS) <= set(r["refs"]) <= {b["id"] for b in LESSON["blocks"]} and
              re.fullmatch("[0-9a-f]{64}", r["response_sha256"]), "response checks")
        for key in (*totals, "latency_ms"):
            check(type(r[key]) is int and r[key] > 0, "usage")
        cost = sum(rate * r[k] for rate, k in zip(rates, totals))
        check(cost == Decimal(r["estimated_cost"]), "row cost")
        total += cost
        for key in totals:
            totals[key] += r[key]
    check(total == Decimal(record["estimated_cost"]), "batch cost")
    return dict(**totals, requests=len(rows), estimated_cost=str(total), historical=True)


def audit():
    frozen = json.loads(read(DOCS / "freeze.json"))
    check(frozen["versions"] == VERSIONS and frozen["route"] == ROUTE and
          frozen["rotation"] == "m1-r2" and frozen["material"] == LESSON["version"], "version")
    m3 = verify_files(frozen["files"])
    m2 = verify_files(json.loads(read(ROOT / "docs/m2/m2.1.json")))
    gateway = live_evidence(json.loads(read(EVIDENCE / "live.json")))
    browser = json.loads(read(EVIDENCE / "browser.json"))
    check(browser["synthetic"] is True and browser["status"] == "pass"
          and browser["row"]["reported_model"] in MODEL_IDS and browser["row"]["status"] == "received"
          and browser["persisted"] is False and browser["citation_highlight"] is True
          and browser["reload_equal"] is True, "browser evidence")
    scripted = calibrate()
    blind = review()
    check(blind["mode"] == "AI_BLIND_PRECALIBRATION" and not blind["human_independence_verified"]
          and blind["constructed_n"] >= 20 and scripted["disagreements"], "rating source")
    events = json.loads(read(EVIDENCE / "events.json"))
    check(events == rehearse(), "frozen events differ")
    report = analyze(events)
    check(render(report) + "\n" == read(DOCS / "report.md"), "rehearsal report differs")
    groups = report["groups"]
    n = len(report["people"])
    complete, submitted, enrolled = (sum(g[key] for g in groups.values()) for key in ("complete", "submitted", "enrolled"))
    check(enrolled == n and submitted > 0, "denominators")
    returned = sum(g["flow"]["submitted"] for g in groups.values())
    check(0 == groups["on_request"]["offered"] < groups["proactive"]["offered"], "no treatment contrast")
    check(sum(len(ids) for p in report["people"] for ids in p["refs"].values()) == len(events), "audit trail")
    return {
        "version": frozen["version"], "offline_checks": "PASS", "files": {"m2": m2, "m3": m3},
        "gateway_evidence": gateway, "browser_historical_check": browser["status"],
        "scripted_disagreements": len(scripted["disagreements"]),
        "ai_blind": {"n": blind["constructed_n"], "disagreements": len(blind["disagreements"]),
                     "observed": sum(v["observed_n"] for v in blind["dimensions"].values())},
        "synthetic_only": {"submitted_complete": [complete, submitted], "followups": [returned, n],
                           "completeness_met": complete/submitted >= .95,
                           "followup_met": returned/n >= .75},
        "human_data": {"raters_verified": 0, "walkthroughs": 0, "enrolled": 0,
                       "agreement": None, "followup_rate": None, "effect": None},
        "human_launch": "HOLD",
        "pending": ["independent_human_ratings", "independent_subject_review", "ethics_and_consent",
                    "provider_retention_and_costs", "field_system_and_deletion", "adult_walkthroughs", "final_signoff"],
    }


def prepare(target):
    """Produce fresh synthetic packets only. The shared tree never receives returned forms."""
    target = target.expanduser().resolve()
    check(not target.is_relative_to(ROOT), "choose a new directory outside the repository")
    target.mkdir(parents=True, exist_ok=False)
    export_packets(target / "coordinator")
    protocol = read(ROOT / "docs/measurement/protocol-v1.md")
    rubric = protocol[protocol.index("## 5. "):protocol.index("## 7. ")]
    instructions = read(DOCS / "fieldwork.md").split("<!-- rater -->")
    check(len(instructions) == 3, "rater instructions")
    for role in ROLES:
        with ZipFile(target / f"{role}.zip", "x", compression=ZIP_DEFLATED) as out:
            for file in ("packets.json", "ratings.json"):
                out.write(target / "coordinator" / role / file, file)
            out.writestr("instructions.md", instructions[1].strip() + "\n\n" + rubric)
    shutil.copyfile(DOCS / "fieldwork.md", target / "fieldwork.md")
    (target / "walkthrough.csv").write_text(
        "walk_id,independent,goal,mode_switch,trace,transfer,correction,decline,exit,blocker_code,burden_0_3\n",
        encoding="utf-8")
    (target / "adjudication.csv").write_text(
        "attempt_id,dimension,flag,r1_rating_id,r2_rating_id,decision,reason,reviewer_code,utc,rubric_version\n",
        encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", type=Path, help="New external directory for synthetic forms and field templates")
    parser.add_argument("--require-human-ready", action="store_true", help="Return 2 while fieldwork is on hold")
    args = parser.parse_args()
    try:
        summary = audit()
        if args.prepare:
            prepare(args.prepare)
    except (ValueError, TypeError, KeyError, OSError, ArithmeticError) as exc:
        parser.error(str(exc))
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 2 if args.require_human_ready and summary["human_launch"] != "GO" else 0


if __name__ == "__main__":
    raise SystemExit(main())
