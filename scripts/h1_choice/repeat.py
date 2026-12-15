"""Reverse the E4 direct-call order, the only strict discrepancy in manual.jsonl."""
import argparse
from pathlib import Path
from study import EDITS, OUT, collect
from probe import routes, prompts

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    _, note = routes()
    original = dict(prompts(note))
    jobs = {k: original[k] for k in ["E4-plain", "E4-manual"]}
    results = collect(args.out / "repeat.jsonl", jobs, args.run, workers=1)
    print([(k, v.strip() == EDITS["E4"][1]) for k, v in results.items()])
