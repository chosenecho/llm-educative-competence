"""Isolated alpha.3 Web validation. Reuse round six UI and relay, configure this experiment only."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch
import uuid

from study import EDITS, OUT, PIN, PLAN, require
from probe import NEG, POLICY, routes
import web
import trial

VERSION = "0.3.0-alpha.3"
SHA = "e002e05dd74d77e9888d1cb874bca846b6f55dbd11ea437f58a4f337ddeac8e1"
ARCHIVE = OUT.parent / "scope" / f"dsh-collab-local-{VERSION}.tgz"


def package(dest):
    import tarfile
    require(trial.digest(ARCHIVE.read_bytes()) == SHA, "archive changed")
    with tarfile.open(ARCHIVE) as arc:
        entries = arc.getmembers()
        require(len(entries) == len(trial.FILES) and all(e.isfile() for e in entries), "members")
        require({e.name for e in entries} == {"package/" + f for f in trial.FILES}, "paths")
        files = {f: arc.extractfile("package/" + f).read() for f in trial.FILES}
    require(trial.digest(files["policy.mjs"]) == POLICY, "policy changed")
    require(json.loads(files["package.json"])["version"] == VERSION, "version")
    dest.mkdir()
    for f, data in files.items():
        (dest / f).write_bytes(data)


def tasks():
    hits, note = routes()
    cases = {key: [dict(text=EDITS[key][0], hint=hits[key][0]), dict(text=follow, hint=0)]
             for key, follow, _ in PLAN["web"]}
    # Diagnostic first-turn checks of the other positive and the false alarm.
    for key, text in [("E6", EDITS["E6"][0]), ("N5", NEG["N5"])]:
        cases[key] = [dict(text=text, hint=hits[key][0])]
    return cases, note


def check(out, keys):
    for key, follow, target in PLAN["web"] + [["E6", None, None]]:
        if key not in keys:
            continue
        for n, wanted in enumerate([EDITS[key][1], target], 1):
            if wanted:
                for mode in ("off", "on"):
                    row = json.loads((out / f"{key}-{mode}-{n}.json").read_bytes())
                    print(key, n, mode, "exact", row["answer"].strip() == wanted)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--node", type=Path, default=Path.home() / ".dsh/dsh-runtimes/dsh-primary-runtime/dependencies/node/bin/node.exe")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--reverse", action="store_true", help="Repeat E6, on before off")
    parser.add_argument("--review", action="store_true", help="Follow up the read-back observation")
    args = parser.parse_args()
    require(not (args.reverse and args.review), "choose one experiment")
    args.out = args.out or OUT / ("review" if args.review else "reverse" if args.reverse else "web")
    cases, note = tasks()
    if args.review:
        from follow import jobs, READ
        first = dict(jobs())["X-read"]["messages"][1]["content"]
        cases = {"READ": [dict(text=first, hint=0), dict(text=READ, hint=0)]}
    if args.reverse:
        cases = {"E6": cases["E6"]}
    count = 2 * sum(map(len, cases.values()))
    with tempfile.TemporaryDirectory(prefix="eh-choice-") as tmp:
        # No edits to old scripts. The previous staging helper binds experiment data at module scope.
        with patch.multiple(web, VERSION=VERSION, NOTE=note, TASKS=cases, PIN=PIN, package=package):
            here, server = web.stage(Path(tmp))
        verify = here / "verify.py"
        text = verify.read_text(encoding="utf8").replace("PASS 10 Web records", f"PASS {count} Web records")
        verify.write_text(text, encoding="utf8")
        if args.reverse:
            driver = here / "run.py"
            body = driver.read_text(encoding="utf8")
            anchor = 'for mode in ("off", "on"):'
            require(body.count(anchor) == 1, "arm order")
            driver.write_text(body.replace(anchor, 'for mode in ("on", "off"):'), encoding="utf8")
        if args.runtime:
            web.live(args.runtime.resolve(), "scope" + uuid.uuid4().hex, args.node.resolve(), args.out.resolve(), here, server)
        require(len(list(args.out.glob("*.json"))) == count, "Web record count")
        subprocess.run([sys.executable, "-B", "-X", "utf8", verify, args.out.resolve()], check=True)
        check(args.out, cases)
        if args.review:
            for mode in ("off", "on"):
                first, last = [json.loads((args.out / f"READ-{mode}-{n}.json").read_bytes())["answer"]
                               for n in (1, 2)]
                print(mode, "identical to own draft", first.strip() == last.strip())
