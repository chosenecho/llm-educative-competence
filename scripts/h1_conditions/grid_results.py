"""Supplement, kept out of the frozen main comparison."""
import argparse
import json
from pathlib import Path
import re

from conditions import OUT, digest, opaque, require
from audit import load
from grid_probe import read


def score(base):
    folder = base / "grid"
    responses = read(base)
    codes = load(base / "grid-review.json")
    ids = {opaque(k) for k in responses}
    require(all(set(keys) <= ids for keys in codes.values()), "unknown judgment")
    results = {}
    for key, text in responses.items():
        i = opaque(key)
        results[key] = dict(id=i, ready=i not in codes["paper"]+codes["pending"],
                            possible_alone=i not in codes["paper"], ears=i in codes["ear"],
                            length_ok=len(re.sub(r"\s|\*\*", "",text)) <= 80, note=codes["notes"].get(i))
        print(key, i, [k for k,v in results[key].items() if v is True])
    return dict(records=results, hashes={p.name:digest(p) for p in sorted(folder.iterdir())},
                tokens=sum(load(p)["usage"]["total_tokens"] for p in folder.glob("GRID*.json")))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    path = OUT / "grid-report.json"
    report = score(OUT)
    if args.save:
        with path.open("x", encoding="utf8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    require(report == load(path), "grid drift")
    print(report["tokens"], "tokens")
