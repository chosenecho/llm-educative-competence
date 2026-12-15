"""Repeat two disputed tasks with or without explicit resource information."""
import argparse
import json
from pathlib import Path
import hashlib

from experiment import CASES, HERE, OUT, collect, messages, payload, require, system
from audit import review_id

raw = (HERE / "clarify.json").read_text(encoding="utf8")
require(hashlib.sha256(raw.encode()).hexdigest() == "03b0b35a15f74c563a799c036cbff63e38207ff00bbb8c16c1f1650db5883d42", "materials plan")
ADDITIONS = json.loads(raw)["add"]


def jobs():
    for cycle in (1, 2):
        for i, (key, addition) in enumerate(ADDITIONS.items()):
            c = CASES[key]
            order = [("off", False), ("on", True), ("on", False), ("off", True)]
            for arm, explicit in (order if (cycle + i) % 2 else order[::-1]):
                last = c["turns"][1] + (addition if explicit else "")
                tag = f"{key}-{cycle}-{arm}-" + ("explicit" if explicit else "implicit")
                yield tag, payload(messages([c["turns"][0], c["fixed"][0], last], system(arm)))


def read_rows(path, run=False):
    return collect(path / "clarify.jsonl", dict(jobs()), run, workers=2)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run", action="store_true")
    p.add_argument("--out", type=Path, default=OUT)
    args = p.parse_args()
    replies = read_rows(args.out, args.run)
    for key in sorted(replies, key=review_id):
        print(key.split("-")[0], review_id(key), replies[key])
