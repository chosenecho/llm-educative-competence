"""Direct Flash diagnostic after local abstention; synthetic text only."""
import argparse
import json
from pathlib import Path

from compare import OUT, collect, messages, payload, require
from replay import PROBES
from runner import revised_cases


def inputs():
    _, cfg, _ = revised_cases()
    extra = {item[0]: item[1:] for item in cfg["negative"]}
    return {**{k: PROBES[k][0] for k in ("expired", "two", "feedback", "older", "newer")},
            **{k: extra[k] for k in ("T7", "T8")}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    evidence = json.loads((OUT / "revised-replay/alpha5.json").read_bytes())
    cases = inputs()
    for k, turns in cases.items():
        row = next(r for r in reversed(evidence["rows"]) if r["session"] == k + "-alpha5")
        require(row["calls"] == 1 and [s[1] for s in row["history"][:-1]] == turns, k)
    records = {k: payload(messages(turns)) for k, turns in cases.items()}
    results = collect(args.out / "fallback.jsonl", records, args.run, workers=2)
    for k, text in results.items():
        print(k, "matches", [n for n in range(1, len(cases[k]), 2) if cases[k][n] == text.strip()])
