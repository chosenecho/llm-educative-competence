"""Score frozen routes and check request traces independently of answer quality."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tarfile
import tempfile

from shadow import HERE, ITEMS, LABEL, OUT, PIN, PLAN, ROOT, require, results

sys.path.insert(0, str(HERE.parent))
from h1_model_compare import FLASH

POLICY = "8f0d162aa848bc583aca85f7cafd9bdefcdfba1c45c3abe8c07f2a81232820a4"
PACKAGE = "dsh-collab-local"
SHA = "84b9a5c80355b9c7adb9376f6749ce5cde2c616f7ceed65710934dd163e54c56"
ARCHIVE = OUT.parent / "switch" / (PACKAGE + "-0.3.0-alpha.2.tgz")
DRIVER = HERE.parent / "h1_model_loop.mjs"
FILES = {"package.json", "README.md", "chat.mjs", "index.mjs", "slots.mjs", "cordis.patch.yml", "policy.mjs"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def lf(path):
    return path.read_text(encoding="utf8").encode()


def score(out):
    require(digest(lf(HERE.parent / "h1_switch/policy.mjs")) == POLICY, "new policy drift")
    rule = json.loads(subprocess.check_output(["node", str(HERE / "score.mjs")]))
    for name, votes in [("alpha.1", rule["before"]), ("alpha.2", rule["after"]), ("Flash", results(out))]:
        groups = {k: [] for k in ("TP", "FP", "FN", "TN", "unknown")}
        for key, (label, _) in ITEMS.items():
            vote = votes[key]
            bucket = "unknown" if vote is None else ("TP" if label else "FP") if vote == "A" else ("FN" if label else "TN")
            groups[bucket].append(key)
        print(name, {k: len(v) for k, v in groups.items()}, "positive", groups["TP"], "false alarm", groups["FP"])
    rows = [json.loads(line) for line in (out / "predictions.jsonl").read_bytes().splitlines()]
    times = sorted(row["ms"] for row in rows)
    print("classifier reported tokens", sum(x.get("usage", {}).get("total_tokens", 0) for x in rows),
          "median ms", statistics.median(times), "nearest rank p95 ms", times[math.ceil(.95*len(times))-1])
    return rule


def package(dest=None):
    require(digest(ARCHIVE.read_bytes()) == SHA, "bundle drift")
    with tarfile.open(ARCHIVE) as arc:
        members = arc.getmembers()
        require(len(members) == len(FILES) and all(x.isfile() for x in members), "members")
        require({x.name for x in members} == {"package/" + f for f in FILES}, "package paths")
        files = {f: arc.extractfile("package/" + f).read() for f in FILES}
    require(digest(files["policy.mjs"]) == POLICY, "package policy")
    require(json.loads(files["package.json"])["version"] == "0.3.0-alpha.2", "version")
    if dest:
        dest.mkdir()
        for name, data in files.items():
            (dest / name).write_bytes(data)
    return SHA


def config(rule, audit):
    # The translation probe is deliberately separate, selected after seeing routes.
    ids = [["14"]] if audit else [row["ids"] for row in PLAN["live"]]
    return dict(holdout_sha256=PIN, package_sha256=package(), driver_sha256=digest(lf(DRIVER)),
                options=FLASH, endpoint="http://127.0.0.1:3425/v1/chat/completions", posthoc=audit,
                cases=[dict(id="-".join(keys), turns=[ITEMS[k][1] for k in keys],
                            hints=[int(rule["after"][k] == "A") for k in keys]) for keys in ids])


def run(runtime, folder, cfg):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "calls.jsonl"
    require(not path.exists(), "existing calls")
    with tempfile.TemporaryDirectory(prefix="eh-transfer-") as tmp:
        base = Path(tmp)
        deps = base / "node_modules"
        for name in ("dsh-commands", "dsh-app-boot", "dsh-agent-loop-testkit", "dsh-agent-loop", "cordis"):
            meta = runtime / "node_modules/@deepseek-ai" / name / "package.json"
            version = "4.2.0" if name == "cordis" else "0.3.0-rc.2"
            require(json.loads(meta.read_bytes())["version"] == version, name)
        shutil.copytree(runtime / "node_modules", deps)
        require(package(deps / PACKAGE) == cfg["package_sha256"], "changed archive")
        with (folder / "cases.json").open("x", encoding="utf8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        shutil.copyfile(folder / "cases.json", base / "cases.json")
        (base / "package.json").write_text(json.dumps(dict(name="eh-transfer", private=True, type="module",
                                                          dsh={"profile": {"bundles": [PACKAGE]}})))
        (base / "cordis.yml").write_text("[]\n")
        shutil.copyfile(DRIVER, base / "driver.mjs")
        subprocess.run(["node", "driver.mjs", str(path.resolve())], cwd=base, check=True, timeout=1800)


def verify(folder, cfg, note):
    require(json.loads((folder / "cases.json").read_bytes()) == cfg, "plan drift")
    rows = [json.loads(line) for line in (folder / "calls.jsonl").read_bytes().splitlines()]
    order = [(case, arm) for n, case in enumerate(cfg["cases"])
             for arm in (("on", "off") if n % 2 else ("off", "on"))]
    for (case, arm), row in zip(order, rows, strict=True):
        key = (case["id"], arm)
        require((row["id"], row["arm"]) == key and "error" not in row, key)
        history = [dict(role="system", content="You are an AI agent powered by DeepSeek Harness.")]
        for turn, count, call in zip(case["turns"], case["hints"], row["calls"], strict=True):
            n = count if arm == "on" else 0
            history.append(dict(role="user", content=turn))
            require(call["hints"] == n and call["messages"] == history + [dict(role="user", content=note)] * n, key)
            require(call["finish"] == "stop" and call["model"] == LABEL and call["text"].strip(), key)
            require(call["elapsed_ms"] >= 0 and "reasoning_content" not in call, key)
            usage = call["usage"]
            require(usage["prompt_tokens"] + usage["completion_tokens"] == usage["total_tokens"], key)
            history.append(dict(role="assistant", content=call["text"]))
    print(folder.name, "calls", sum(len(r["calls"]) for r in rows), "injections", sum(
        c["hints"] for r in rows for c in r["calls"]), "verified. Review visible answers separately.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--routes-only", action="store_true")
    args = parser.parse_args()
    rule = score(args.out)
    if not args.routes_only:
        for audit in (False, True):
            folder = args.out / ("audit" if audit else "paired")
            cfg = config(rule, audit)
            if args.runtime:
                run(args.runtime, folder, cfg)
            verify(folder, cfg, rule["instruction"])
