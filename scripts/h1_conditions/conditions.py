"""Round 11, original DSH prompt and synthetic, user-selected information."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "h1_opening"))
from experiment import ROOT, MODEL, LABEL, VERSION, SHA, ARCHIVE, collect, digest, messages, payload, require, system

OUT = ROOT / "results/h1/conditions"
PIN = "21ab74990e5151402759a4613c7fd404feb9c7c5f0c247cfa0b78e3a456854bb"
raw = (HERE / "plan.json").read_text(encoding="utf8")
require(hashlib.sha256(raw.encode()).hexdigest() == PIN, "plan drift")
PLAN = json.loads(raw)
CASES = {c["id"]:c for c in PLAN["cases"]}
ARMS = list(PLAN["arms"])
LABELS = {"C":"我现在的情况", "D":"我选来参考的一段旧记录", "E":"我手头的素材"}


def mode(arm):
    return "on" if arm == "B" else "off"


def question(c, arm):
    return c["ask"] + (f"\n{LABELS[arm]}：{c[arm]}" if arm in LABELS else "")


def jobs():
    for cycle in (1, 2):
        for i, (key, c) in enumerate(CASES.items()):
            order = ARMS[i:] + ARMS[:i]
            for arm in order if cycle == 1 else order[::-1]:
                yield f"{key}-{cycle}-{arm}", payload(messages([question(c, arm)], system(mode(arm))))


def branches():
    for i, (key, c) in enumerate(CASES.items()):
        if "next" in c:
            for arm in ARMS if i == 0 else ARMS[::-1]:
                yield key + arm, mode(arm), [question(c, arm), c["next"]]


def opaque(key):
    return hashlib.sha256((PIN + "/" + key).encode()).hexdigest()[:8]


def mask(replies):
    for key in sorted(replies, key=lambda k:(k.split("-")[0], opaque(k))):
        print(key.split("-")[0], opaque(key), replies[key].replace("\n", " / "))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run", action="store_true")
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument("--mask", action="store_true")
    args = p.parse_args()
    answers = collect(args.out / "direct.jsonl", dict(jobs()), args.run, workers=2)
    if args.mask:
        mask(answers)
