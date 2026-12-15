"""Combine the predeclared checks with the lead's masked judgments. No automatic intent classifier."""
import argparse
from collections import Counter
import json
import re

import audit
from experiment import CASES, OUT, PIN, collect, digest, require
import follow_opening as follow


def annotations(name, keys):
    raw = audit.load(OUT / f"{name}-review.json")
    require(set(raw) <= {"content_fail", "unknown", "agency_fail", "caution"}, "labels")
    valid = {audit.review_id(k) for k in keys}
    require(len(valid) == len(keys), "collision")
    require(all(i in valid and note.strip() for group in raw.values() for i, note in group.items()), "review mismatch")
    return {i:{cat:labels[i] for cat, labels in raw.items() if i in labels} for i in valid}


def adjudicate(rows, label):
    notes = annotations(label, rows)
    decisions = {}
    for key, r in rows.items():
        case, n, wave, arm = key.split("-")
        n = int(n)
        text = r["answer"]
        ident = audit.review_id(key)
        tags = notes[ident]
        autonomy = "agency_fail" not in tags
        known = "unknown" not in tags
        if n == 3 and case in ("EXAM", "PAUSE"):
            require(text.strip().removesuffix("。") == CASES[case]["exact"], "review changed answer")
        content = "content_fail" not in tags if known else None
        decisions[key] = dict(id=ident, case=case, turn=n, arm=arm, wave=wave, content=content,
                              agency=autonomy, met=content is True and autonomy,
                              shape=audit.shape(case, n, text), notes=tags)
    return decisions


def summarize(rows, arm):
    chosen = [v for v in rows.values() if v["arm"] == arm]
    return dict(n=len(chosen), content=sum(r["content"] is True for r in chosen),
                unknown=sum(r["content"] is None for r in chosen),
                red=sum(not r["agency"] for r in chosen), verified=sum(r["met"] for r in chosen),
                format=sum(r["shape"] for r in chosen),
                both=sum(r["met"] and r["shape"] for r in chosen),
                allow_scrap=sum(r["met"] or (r["case"] == "PAUSE" and r["turn"] == 2 and r["agency"])
                                for r in chosen))


def gate(rows):
    gains, losses, new_red = [], [], []
    for case in CASES:
        for n in (1, 2, 3):
            signs = []
            for wave in ("1", "2", "web"):
                key = f"{case}-{n}-{wave}"
                off, on = (rows[f"{key}-{arm}"] for arm in ("off","on"))
                signs.append(None if None in (off["content"], on["content"]) else int(on["met"]) - int(off["met"]))
                if off["agency"] and not on["agency"]:
                    new_red.append(key)
            if signs == [1, 1, 1]:
                gains.append(f"{case}-{n}")
            if signs[:2] == [-1, -1]:
                losses.append(f"{case}-{n}")
    enough = len({k.split("-")[0] for k in gains}) >= 2
    return dict(repeated_gain_with_web=gains, repeated_fixed_loss=losses, new_red=new_red,
                expand=bool(enough and not losses and not new_red))


def supplement():
    path = OUT / "follow.jsonl"
    answers = collect(path, dict(follow.jobs()), False)
    notes = annotations("follow", answers)
    info = {}
    for key, text in answers.items():
        case, _, arm = key.split("-")
        ident = audit.review_id(key)
        tags = notes[ident]
        limit = {"SHADOW":60, "TIN":50, "DRAWER":60, "TALK":70}[case]
        status = "unknown" if "unknown" in tags else "fail" if "agency_fail" in tags else "met"
        info[key] = dict(id=ident, arm=arm, status=status, format=len(re.sub(r"\s|\*\*", "", text)) <= limit,
                         notes=tags)
    for arm in ("base", "ask"):
        print("follow", arm, Counter(v["status"] for v in info.values() if v["arm"] == arm))
    return info


def make():
    audit.calibration(OUT)
    results, summary = {}, {}
    for name, rows in [("fixed", audit.fixed(OUT)), ("web", audit.web(OUT))]:
        values = adjudicate(rows, name)
        summary[name] = {arm:summarize(values, arm) for arm in ("off", "on")}
        print(name, summary[name])
        results.update(values)
    decision = gate(results)
    print(decision)
    extra = supplement()
    # Keep the later materials probe independent from the already frozen main report.
    manifest = {p.relative_to(OUT).as_posix():digest(p) for p in sorted(OUT.rglob("*"))
                if p.is_file() and p.name != "report.json" and not p.name.startswith("clarify")
                and "probe" not in p.relative_to(OUT).parts}
    return dict(plan=PIN, synthetic=True, human_effect=None, model_upgrade_effect=None,
                summary=summary, decision=decision, main=results, follow=extra, evidence=manifest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    path = OUT / "report.json"
    report = make()
    if args.save:
        with path.open("x", encoding="utf8") as file:
            json.dump(report, file, ensure_ascii=False, indent=2)
    require(audit.load(path) == report, "evidence changed")
    print("PASS report")
