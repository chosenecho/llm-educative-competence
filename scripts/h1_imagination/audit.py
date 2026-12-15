"""Verify retained ratings and compute paired outcomes, without model calls."""
import json
from collections import Counter
from probe import cfg, hashlib, OUT, pairs, re, require

raw = (OUT / "calls.jsonl").read_text(encoding="utf8")
book = json.loads((OUT / "ratings.json").read_text(encoding="utf8"))
require(hashlib.sha256(raw.encode()).hexdigest() == book["lf_sha256"], "changed replies")
ratings = book["ratings"]
answers = {}
for line, (name, req) in zip(raw.splitlines(), [j for pair in pairs() for j in pair], strict=True):
    row = json.loads(line)
    require(row["id"] == name and req == row["request"], "order")
    grade, reason = ratings[name]
    require(re.fullmatch("[01?]{3}", grade) and reason.strip(), name)
    answers[name] = grade
require(set(answers) == set(ratings), "score inventory")

first = [c[0] for c in cfg["cards"]]
fixes, regressions = [], []
for key in first + ["repeat-" + k for k in cfg["repeat"]]:
    a, b = (answers[key + "-" + arm] for arm in ("plain", "note"))
    if a[0] == "0" and b == "111":
        fixes.append(key)
    for axis, x, y in zip("EAC", a, b):
        if x == "1" and y == "0":
            regressions.append(key + "/" + axis)
    print(key, a, b)
for arm in ("plain", "note"):
    counts = Counter(answers[k + "-" + arm] for k in first)
    print(arm, "first eight", dict(counts))
eligible = {"D1", "D2", "M1", "M2", "R1"}
unknown = any("?" in g for g in answers.values())
print("fixes", fixes, "regressions", regressions, "unknown", unknown)
print("advance", len(eligible.intersection(fixes)) >= 2 and {"D1","repeat-D1"} <= set(fixes)
      and not regressions and not unknown)
