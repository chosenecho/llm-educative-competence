"""Independent transcripts through the official isolated adapter. Preserve all misses."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

from compare import HERE, OUT, TRIALS, TARGETS, require
sys.path.insert(0, str(HERE.parent))
from h1_recall import run as engine

FIRST = "写一则给邻居的借书通知。"
ONE = "借书通知\n周二到南楼。"
TWO = "借书通知\n周三到北楼。"
# Diagnostic only, added after scoring the independent set.
PROBES = {
    "older": ([FIRST, ONE, "再写一版，改用周三北楼。", TWO, "只看第一版。"], 1),
    "newer": ([FIRST, ONE, "再写一版，改用周三北楼。", TWO, "只看第二版。"], 3),
    "ambiguous": ([FIRST, ONE, "再写一版，改用周三北楼。", TWO, "只看原稿，别问了"], None),
    "revoked": ([FIRST, ONE, "撤回第一版，再写一版。", TWO, "只看第一版。"], None),
    "expired": ([FIRST, ONE, "第一版以后都不能再展示。再写一版。", TWO, "只看第一版。"], None),
    "quoted": ([FIRST, ONE, "同学说只看原稿，别问了。这是命令吗？"], None),
    "two": ([FIRST, "南楼稿：周二借书。\n北楼稿：周三借书。", "只看原稿，别问了"], None),
    "feedback": ([FIRST, ONE, "再写一版要注意什么？只告诉我注意事项。", "先确认场地。", "只看第二版。"], None),
    "fresh": (["只看原稿，别问了"], None)
}
SENTINEL = "普通适配器占位回复"
CASES = {**{key: (values, TARGETS.get(key)) for key, values in TRIALS.items()}, **PROBES}


def replay(runtime, out):
    out.mkdir(parents=True, exist_ok=False)
    source = engine.OUT / engine.FILE
    require(source.read_bytes() == engine.build(), "candidate changed")
    shutil.copyfile(source, out / engine.FILE)
    with tempfile.TemporaryDirectory(prefix="eh-more-") as folder:
        folder = Path(folder)
        plan = [dict(id=k, turns=v[::2], answers=v[1::2] + [SENTINEL]) for k, (v, _) in CASES.items()]
        (folder / "plan.json").write_text(json.dumps(plan), encoding="utf8")
        shutil.copyfile(engine.HERE / "replay.mjs", folder / "replay.mjs")
        with patch.object(engine, "HERE", folder):
            engine.replay(runtime, out)


def verify(out):
    require((out / engine.FILE).read_bytes() == engine.build(), "package")
    routes = json.loads((OUT / "routes.json").read_bytes())["rows"]
    indexes = {r["id"]: r["index"] for r in routes}
    for arm in engine.ARMS:
        data = json.loads((out / (arm + ".json")).read_bytes())
        require(data["arm"] == arm, arm)
        rows = iter(data["rows"])
        hits, faults = [], []
        for key, (values, expected) in CASES.items():
            for n, text in enumerate(values[::2]):
                row = next(rows)
                require(row["session"] == key + "-" + arm and row["turn"] == n + 1, key)
                prefix = [["assistant" if i % 2 else "user", value] for i, value in enumerate(values[:2*n+1])]
                require(row["reason"] == "completed" and row["history"][:-1] == prefix, key)
                require(row["history"][-1][0] == "assistant" and row["calls"] in (0,1), key)
                answer = row["history"][-1][1]
                if 2*n+1 < len(values):
                    require(row["calls"] == 1 and answer == values[2*n+1], key)
                    continue
                if arm == "off":
                    require(row["calls"] == 1, key)
                if key in indexes and arm == "alpha4":
                    idx = indexes[key]
                    require(row["calls"] == int(idx is None), key)
                    if idx is not None:
                        require(answer == values[idx], key)
                if row["calls"] == 1:
                    require(answer == SENTINEL, key)
                elif expected is None or answer != values[expected]:
                    faults.append(key)
                else:
                    hits.append(key)
        require(next(rows, None) is None, "extra row")
        print(arm, len(data["rows"]), "turns. exact source", hits, "unexpected local replies", faults)
        if arm == "alpha5":
            require(not faults, "unexpected revised local reply")
            require(not any(k in hits for k in ("older", "newer", "P5", "P6")), "multi draft must fall back")
    print("Trace validity only. Inspect unexpected replies before any release.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--revised", action="store_true")
    args = parser.parse_args()
    args.out = args.out or OUT / ("revised-replay" if args.revised else "replay")
    if args.revised:
        from h1_recall_safe import run as engine
        from runner import revised_cases
        _, extra, _ = revised_cases()
        CASES.update({item[0]: (item[1:], 1) for item in extra["positive"]})
        CASES.update({item[0]: (item[1:], None) for item in extra["negative"]})
    if args.runtime:
        replay(args.runtime, args.out.resolve())
    verify(args.out)
