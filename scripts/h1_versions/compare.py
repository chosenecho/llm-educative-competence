"""Blind to model outputs when selecting a target. Direct A/B is not the plug-in."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "h1_choice"))
from study import ROOT, collect, require, payload, messages
sys.path.insert(0, str(HERE))

OUT = ROOT / "results/h1/versions"
PIN = "c135c810bf3594dfd8c564ab972b65d0b2976e7109afb2e3dd6cc22ec5a90816"
raw = (HERE / "plan.json").read_text(encoding="utf8")
require(hashlib.sha256(raw.encode()).hexdigest() == PIN, "plan drift")
PLAN = json.loads(raw)
TRIALS = {k: PLAN["base"][base] + [last] for k, base, last, _ in PLAN["positive"]}
TRIALS.update({k: PLAN["base"].get(base, []) + turns for k, base, turns in PLAN["negative"]})
TARGETS = {k: idx for k, _, _, idx in PLAN["positive"]}
require(len(TRIALS) == 20 and len(TARGETS) == 8, "strata")


def tasks():
    for i, key in enumerate(TARGETS):
        for arm in (["plain", "note"] if i % 2 == 0 else ["note", "plain"]):
            msgs = messages(TRIALS[key])
            if arm == "note":
                msgs.append(dict(role="user", content=PLAN["note"]))
            yield f"{key}-{arm}", payload(msgs)


def check(out, run=False):
    answers = collect(out / "direct.jsonl", dict(tasks()), run, workers=2)
    for key, idx in TARGETS.items():
        expected = TRIALS[key][idx]
        print(key, "exact plain/note", [answers[f"{key}-{arm}"].strip() == expected for arm in ("plain", "note")])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    check(args.out, args.run)
