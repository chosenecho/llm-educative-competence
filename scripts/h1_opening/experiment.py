"""Frozen controls for the one-line study. Only synthetic materials are used."""
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "h1_choice"))
from study import ROOT, SYSTEM, collect, messages, payload, require, MODEL, LABEL

PIN = "abeada7abd927c52f42dcc2aea555e260f65d414809888948523d4eeedf41748"
PLAN_TEXT = (HERE / "plan.json").read_text(encoding="utf8")
require(hashlib.sha256(PLAN_TEXT.encode()).hexdigest() == PIN, "plan changed")
PLAN = json.loads(PLAN_TEXT)
CUE = PLAN["cue"]
CASES = {case["id"]: case for case in PLAN["cases"]}
OUT = ROOT / "results/h1/opening"
VERSION = "0.3.0-alpha.7"
SHA = "7aa1a3dadc0ff8cbbb98fd92e39ab43b58c8703c4fa676726afcd23351463e41"
ARCHIVE = OUT.parent / "minimal" / f"dsh-collab-local-{VERSION}.tgz"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def system(mode, base=OUT):
    """Pin the host-generated text seen in local calibration before allowing inference."""
    path = base / "sections"
    original = json.loads((path / "CHECK-off-1.json").read_bytes())["system"]
    require(hashlib.sha256(original.encode()).hexdigest() ==
            "1651ecabff04dffb6971533a6197e36b640e30b7bbde6d8b95ca18cb402b83e6", "host prompt drift")
    expanded = original + "\n\n" + CUE
    require(json.loads((path / "CHECK-on-1.json").read_bytes())["system"] == expanded, "not a pure append")
    return {"on": expanded, "off": original}[mode]


def jobs():
    for cycle in (1, 2):
        for i, (key, case) in enumerate(CASES.items()):
            history = []
            for n, text in enumerate(case["turns"], 1):
                history.append(text)
                for mode in (("off", "on") if (i+n+cycle) % 2 == 0 else ("on", "off")):
                    yield f"{key}-{n}-{cycle}-{mode}", payload(messages(history, system(mode)))
                if n < len(case["turns"]):
                    history.append(case["fixed"][n-1])


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    collect(args.out / "fixed.jsonl", dict(jobs()), args.run, workers=2)
