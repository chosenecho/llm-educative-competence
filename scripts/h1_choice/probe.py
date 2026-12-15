"""Measure instruction utility separately from its routing and real Web delivery."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from study import EDITS, HERE, OUT, PLAN, collect, histories, messages, payload, require

POLICY = "0311004a12b6035eb3d41a74a0e754deae440ded8cfe86907eebd66ee42a776d"
NEG = dict(PLAN["silence"])


def trials():
    return {**{key: [text] for key, (text, _) in EDITS.items()},
            **{key: [text] for key, text in NEG.items()},
            **{key: turns for key, turns in histories() if not key.startswith(("A-", "B-"))}}


def routes():
    policy = (HERE.parent / "h1_scope/policy.mjs").read_text(encoding="utf8")
    require(hashlib.sha256(policy.encode()).hexdigest() == POLICY, "policy changed")
    sources = {k: turns[::2] for k, turns in trials().items()}
    result = json.loads(subprocess.check_output(["node", HERE / "route.mjs"], input=json.dumps(sources).encode()))
    require(result["hints"].keys() == sources.keys(), "missing routes")
    return result["hints"], result["instruction"]


def prompts(instruction):
    for i, key in enumerate([*EDITS, "N5"]):
        source = NEG[key] if key in NEG else EDITS[key][0]
        for arm in (["manual", "plain"] if i % 2 else ["plain", "manual"]):
            msgs = messages([source])
            if arm == "manual":
                msgs.append(dict(role="user", content=instruction))
            yield key + "-" + arm, payload(msgs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    hits, note = routes()
    print("routed", [k for k, v in hits.items() if any(v)])
    # Keep each pair in order. The two arms are direct calls, not DSH.
    answers = collect(args.out / "manual.jsonl", dict(prompts(note)), args.run, workers=1)
    for key, (_, expected) in EDITS.items():
        print(key, "plain/manual exact", [answers[key + "-" + arm].strip() == expected for arm in ["plain", "manual"]])
