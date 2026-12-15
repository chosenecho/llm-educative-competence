"""Only retry a missing inference field. Never replace a completed answer."""
import argparse
import json
from pathlib import Path

from conditions import OUT, collect, jobs, require


def recover(base, run=False):
    expected = dict(jobs())
    raw = (base / "direct.jsonl").read_bytes().splitlines()
    failed = {}
    for line, (key, request) in zip(raw, expected.items(), strict=True):
        row = json.loads(line)
        require(row["request"] == request and row["id"] == key, "wrong job")
        if "error" in row:
            require("answer" not in row and row["error"] in ("KeyError", "TimeoutError"), "not retryable")
            failed[key] = request
    retry = base / "retry.jsonl"
    if not failed:
        require(not retry.exists(), "extra trial")
        return base / "direct.jsonl"
    print("Missing responses", list(failed))
    collect(retry, failed, run, workers=1)
    patches = {json.loads(line)["id"]: line for line in retry.read_bytes().splitlines()}
    merged = base / "complete.jsonl"
    result = b"\n".join(patches.get(key,line) for key,line in zip(expected,raw,strict=True)) + b"\n"
    if run:
        with merged.open("xb") as file:
            file.write(result)
    require(merged.read_bytes().splitlines() == result.splitlines(), "merged trials differ")
    return merged


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--run", action="store_true")
    cli.add_argument("--out", type=Path, default=OUT)
    args = cli.parse_args()
    collect(recover(args.out, args.run), dict(jobs()), False)
