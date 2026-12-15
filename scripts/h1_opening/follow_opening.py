"""Round ten supplement only. The extra sentence belongs to the last USER message."""
import argparse
import hashlib
import json
from pathlib import Path

from experiment import HERE, OUT, collect, messages, payload, require, system
from audit import review_id

raw = (HERE / "follow.json").read_text(encoding="utf8")
require(hashlib.sha256(raw.encode()).hexdigest() == "2272b45c1a9301d2fbe1faf4bbe88775b7a7f0cd1aa0e3bb97dfa64bdd2d306d", "follow plan")
PLAN = json.loads(raw)


def jobs():
    for cycle in (1, 2):
        for i, (key, prefix, _) in enumerate(PLAN["cases"]):
            for extra in ([False, True] if (i + cycle) % 2 else [True, False]):
                turns = prefix.copy()
                if extra:
                    turns[-1] += PLAN["extra"]
                tag = f"{key}-{cycle}-" + ("ask" if extra else "base")
                yield tag, payload(messages(turns, system("off")))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run", action="store_true")
    p.add_argument("--out", type=Path, default=OUT)
    args = p.parse_args()
    replies = collect(args.out / "follow.jsonl", dict(jobs()), args.run, workers=2)
    for key in sorted(replies, key=review_id):
        print(key.split("-")[0], review_id(key), replies[key])
