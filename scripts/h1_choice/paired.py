"""Re-pair each actual Web draft with and without the read-back note.
Only pre-reviewed synthetic assistant replies are allowed, never page/host text.
"""
import argparse
import hashlib
import json
from pathlib import Path

from follow import jobs as original, READ
from retain import NOTE
from study import OUT, collect, messages, payload, require

PINS = {"off": "e69a6f0ba48972408938cdefb91a1fe4833cd035eb51ebc091bbd1538b77acf0", "on": "b621f088748e5007cea48a14909ea99d43318730798b92db6d8c0b17a72aa4a6"}


def jobs(out):
    first = dict(original())["X-read"]["messages"][1]["content"]
    for mode in ("off", "on"):
        source = json.loads((out / "review" / f"READ-{mode}-1.json").read_bytes())
        body = source["answer"]
        require(hashlib.sha256(body.encode()).hexdigest() == PINS[mode], "only reviewed drafts")
        require(source["input"] == first and source["mode"] == mode and source["turn"] == 1, "first turn")
        for arm in (["plain", "note"] if mode == "off" else ["note", "plain"]):
            msgs = messages([first, body, READ])
            if arm == "note":
                msgs.append(dict(role="user", content=NOTE))
            yield mode + "-" + arm, payload(msgs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=OUT)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    prompts = dict(jobs(args.source))
    replies = collect(args.out / "paired.jsonl", prompts, args.run, workers=2)
    for key, answer in replies.items():
        print(key, "exact", answer.strip() == prompts[key]["messages"][2]["content"].strip())
