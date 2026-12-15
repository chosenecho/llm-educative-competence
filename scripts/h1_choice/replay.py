"""Execute the frozen transcripts with both official AgentLoop configurations.
Only the earlier turns are fixtures. The final reply is a sentinel, never scored.
"""
import argparse
import json
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

from host import ARCHIVE, SHA
from probe import trials, routes
from study import HERE, OUT, require

sys.path.insert(0, str(HERE.parent))
from h1_scope import run as engine


def run(runtime, out):
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    require(not any(out.iterdir()), "use fresh replay output")
    require(hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() == SHA and ARCHIVE.read_bytes() == engine.build(), "bundle")
    with tempfile.TemporaryDirectory(prefix="eh-branches-") as temp:
        root = Path(temp)
        plan = [dict(id=key, turns=turns[::2], replies=turns[1::2] + ["回放结束"]) for key, turns in trials().items()]
        (root / "plan.json").write_text(json.dumps(plan), encoding="utf8")
        script = (engine.HERE / "replay.mjs").read_text(encoding="utf8")
        old = "const text = '固定回复' + current.turn"
        require(old in script and "current = {session," in script, "replay interface")
        script = script.replace(old, "const text = current.reply").replace(
            "current = {session,", "current = {session, reply: trial.replies[i],")
        (root / "replay.mjs").write_text(script, encoding="utf8")
        shutil.copyfile(ARCHIVE, out / engine.FILE)
        with patch.object(engine, "HERE", root):
            engine.replay(runtime, out)


def verify(out):
    require((out / engine.FILE).read_bytes() == ARCHIVE.read_bytes() == engine.build(), "package")
    versions = json.loads((out / "versions.json").read_bytes())
    for name in ("dsh-commands", "dsh-app-boot", "dsh-agent-loop-testkit", "dsh-agent-loop", "cordis"):
        require(versions[name] == ("4.2.0" if name == "cordis" else "0.3.0-rc.2"), name)
    hits, note = routes()
    for arm in ("off", "alpha3"):
        record = json.loads((out / (arm + ".json")).read_bytes())
        require(record["arm"] == arm and record["instruction"] == note, arm)
        seen = set()
        rows = iter(record["rows"])
        for key, turns in trials().items():
            for n, expected in enumerate(hits[key]):
                row = next(rows)
                require(row["turn"] == n + 1 and row["session"] == key + "-" + arm, key)
                require(row["calls"] == 1 and row["stale"] == 0 and row["reason"] == "completed", key)
                history = [["assistant" if i % 2 else "user", value] for i, value in enumerate(turns[:2*n+1])]
                require(row["history"] == history, key)
                require(row["reply"] == (turns[2*n+1] if 2*n+1 < len(turns) else "回放结束"), key)
                require(len(row["ids"]) == (expected if arm == "alpha3" else 0), key)
                require(not seen.intersection(row["ids"]), key)
                seen.update(row["ids"])
        require(next(rows, None) is None, "unexpected turn")
        print("PASS", arm, len(record["rows"]), "turns", len(seen), "hints")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--out", type=Path, default=OUT / "replay")
    args = parser.parse_args()
    if args.runtime:
        run(args.runtime, args.out)
    verify(args.out)
