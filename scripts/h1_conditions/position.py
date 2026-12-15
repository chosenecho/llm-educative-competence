"""Hold user intent and a neutral prior exchange constant. Vary availability and location."""
import argparse
import hashlib
import json
from pathlib import Path

from conditions import CASES, OUT, HERE, collect, messages, payload, require, system, mask

raw = (HERE / "position.json").read_text(encoding="utf8")
require(hashlib.sha256(raw.encode()).hexdigest() == "fbab89bd53be8da908b039432800a82bc1e0efbda45359724fc2c6cfa28da354", "position design changed")
DESIGN = json.loads(raw)


def jobs():
    arms = DESIGN["groups"]
    for cycle in (1,2):
        for i, key in enumerate(DESIGN["keys"]):
            c = CASES[key]
            order = arms[i:] + arms[:i]
            for group in order if cycle == 1 else order[::-1]:
                first = (c["C"] if group == "before" else "") + DESIGN["first"]
                final = c["ask"] + (c["C"] if group == "now" else "")
                history = [first, DESIGN["reply"], final]
                yield f"{key}-{cycle}-{group}", payload(messages(history, system("off")))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run", action="store_true")
    p.add_argument("--out", type=Path, default=OUT)
    args = p.parse_args()
    mask(collect(args.out / "position.jsonl", dict(jobs()), args.run, workers=2))
