"""Validate actual model inputs and prepare arm-masked first replies."""
import argparse
from pathlib import Path
from unittest.mock import patch
from conditions import ARCHIVE, CASES, OUT, PIN, SHA, branches, collect, digest, jobs, mask, messages, require, system
import audit
import position
from recover import recover


def browser(base):
    folder = base / "web"
    require((folder / "bundle.sha256").read_text().strip() == digest(ARCHIVE) == SHA, "package")
    require(audit.load(folder / "relay.json") == {"unexpected":0}, "unexpected request")
    first, second, names, rows = {}, {}, set(), []
    for case, mode, turns in branches():
        key, arm = case[:-1], case[-1]
        history = []
        for n, text in enumerate(turns, 1):
            name = f"{case}-{mode}-{n}"
            names.add(name)
            with patch.object(audit, "PIN", PIN):
                r = audit.check_ui(folder, name, mode, case, n, text)
            history.append(text)
            audit.check_request(r, messages(history, system(mode)), name)
            history.append(r["answer"])
            rows.append(r)
        first[f"{key}-web-{arm}"] = history[1]
        second[case] = history[-1]
    require({p.name for p in folder.iterdir()} ==
            {"bundle.sha256","relay.json"} | {s+ext for s in names for ext in (".json",".png")}, "coverage")
    print("Web",len(rows),"requests",sum(r["usage"]["total_tokens"] for r in rows),"tokens")
    return first, second


def original(base):
    replies = collect(recover(base), dict(jobs()), False)
    plus, later = browser(base)
    replies.update(plus)
    return replies, later


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, default=OUT)
    cli.add_argument("--mask", action="store_true")
    args = cli.parse_args()
    main, second = original(args.out)
    extra = collect(args.out / "position.jsonl", dict(position.jobs()), False)
    print("Followup misses", [(key, text) for key,text in second.items()
                               if text.strip() != CASES[key[:-1]]["target"]])
    if args.mask:
        mask(main)
