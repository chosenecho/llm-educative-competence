"""Score the additional within-task material contrast separately."""
from collections import Counter
import argparse
import json
from audit import review_id, shape, load
from clarify import read_rows
from experiment import OUT, digest, require
from score import annotations


def compute():
    replies = read_rows(OUT)
    notes = annotations("clarify", replies)
    rows = {}
    counts = Counter()
    for tag, answer in replies.items():
        case, cycle, arm, context = tag.split("-")
        ident = review_id(tag)
        tags = notes[ident]
        ok = "content_fail" not in tags
        rows[tag] = dict(id=ident, content=ok, format=shape(case, 2, answer), notes=tags)
        counts[f"{case}-{context}-{arm}"] += int(ok)
        print(tag, ident, ok, rows[tag]["format"])
    print(dict(counts))
    return dict(evidence=digest(OUT / "clarify.jsonl"), review=digest(OUT / "clarify-review.json"),
                counts=dict(counts), rows=rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--save", action="store_true")
    path = OUT / "clarify-report.json"
    report = compute()
    if p.parse_args().save:
        with path.open("x", encoding="utf8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
    require(load(path) == report, "changed diagnostic")
