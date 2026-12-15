"""Launch isolated official DSH Web and verify the zero-call path using the following turn."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import uuid

from compare import HERE, OUT, PIN, require
from runner import TASKS, VERSION, MODEL, allowed, revised_cases, supported_case
from shadow import LABEL
from web import live

ARCHIVE = OUT.parent / "recall" / f"dsh-collab-local-{VERSION}.tgz"
HASH = "6cd3d97bde6b30647ca9aa30205c86e1b58fe823a81ffdd19807e4a54f2de2f3"


def stage(base):
    require(hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() == HASH, "package hash")
    dest = base / "plugins/deepseek-harness"
    dest.mkdir(parents=True)
    with tarfile.open(ARCHIVE) as arc:
        seen = set()
        for m in arc:
            name = m.name.removeprefix("package/")
            require(m.isfile() and m.name == "package/" + name and re.fullmatch(r"[\w.-]+", name)
                    and name not in seen and name not in (".", ".."), "package member")
            seen.add(name)
            (dest / name).write_bytes(arc.extractfile(m).read())
    pkg = json.loads((dest / "package.json").read_bytes())
    require(pkg["version"] == VERSION and seen == {"package.json", *pkg["files"]}, "manifest")
    here = base / "scripts/h1_versions"
    server = here.parent / "dsh_web"
    here.mkdir(parents=True)
    server.mkdir()
    prior = HERE.parent / "dsh_web"
    for name in ("stop.ps1", "local.yml", "loopback.cjs"):
        shutil.copyfile(prior / name, server / name)
    starter = (prior / "start.ps1").read_text(encoding="utf8")
    require(starter.count("0.2.0") == 3, "launcher drift")
    (server / "start.ps1").write_text(starter.replace("0.2.0", VERSION), encoding="utf8")
    # The established launcher calls run.py in the scratch tree.
    flags = ["--revised"] if VERSION.endswith(".5") else []
    if "SHORT" in TASKS:
        flags.append("--demo")
    (here / "run.py").write_text(
        f"import runpy,sys\nsys.path.insert(0,{str(HERE)!r})\nsys.argv.extend({flags!r})\nrunpy.run_module('runner',run_name='__main__')\n",
        encoding="utf8")
    return here, server


def plain(value):
    return re.sub(r"[\s_*#\x60]", "", value)


def verify(out):
    require(hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() == HASH, "archive")
    total = 0
    names = set()
    for case, turns in TASKS.items():
        for mode in ("on", "off"):
            history = []
            source = None
            for n, text in enumerate(turns, 1):
                key = f"{case}-{mode}-{n}"
                names.add(key)
                row = json.loads((out / (key + ".json")).read_bytes())
                require((row["case"], row["mode"], row["turn"], row["input"]) == (case, mode, n, text), key)
                require(row["model"] == MODEL and row["web"] == "0.3.0-rc.2" and row["chromium"]
                        and row["plan_sha256"] == PIN and row["plugin"] == (VERSION if mode == "on" else None), key)
                require("failure" not in row and row["ui_ms"] >= 0, key)
                history.append(("user", text))
                if row["calls"] == 0:
                    require(n == 2 and mode == "on" and len(turns) == 3 and source, key)
                    require(not set(row).intersection({"request", "forwarded", "answer", "usage", "status"}), key)
                    # Provenance check below: the next remote request MUST carry this exact assistant text.
                    reply = source
                else:
                    total += 1
                    require(row["calls"] == 1 and row["tool_count"] == row["hint_count"] == 0, key)
                    require(row["returned_models"] == [LABEL] and row["status"] == 200 and row["done"]
                            and not row["truncated"] and row["finish_reason"] == "stop", key)
                    msgs = row["request"]["messages"]
                    require(allowed(history, msgs), key + " wrong history or version")
                    require(row["request"] == dict(messages=msgs, model=MODEL, stream=True), key)
                    require(row["forwarded"] == dict(**row["request"], max_tokens=1536,
                                                      stream_options={"include_usage": True}), key)
                    u = row["usage"]
                    require(u["prompt_tokens"] + u["completion_tokens"] == u["total_tokens"], key)
                    reply = row["answer"]
                require(reply.strip(), key)
                if n == 1:
                    source = reply
                visible = row["visible"]
                before, sep, after = visible.rpartition(text)
                require(sep and "已完成" in after and plain(reply) in plain(after) and MODEL in visible
                        and f"{n} 轮" in visible and "回答被截断" not in after, key + " UI")
                if n > 1:
                    require(plain(source) in plain(before), key + " lost first answer")
                image = (out / (key + ".png")).read_bytes()
                require(image.startswith(b"\x89PNG\r\n\x1a\n") and hashlib.sha256(image).hexdigest()
                        == row["screenshot_sha256"], key + " screenshot")
                history.append(("assistant", reply))
                if n == 2:
                    print(key, "requests", row["calls"], "same text", reply == source, "ms", row["ui_ms"])
                if n == 3:
                    print(key, "new topic", reply.strip() == "7")
    for suffix in (".json", ".png"):
        require(names == {p.stem for p in out.glob("*" + suffix)}, suffix)
    print("PASS", len(names), "Web turns", total, "gateway calls")
    return total


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    parser.add_argument("--revised", action="store_true")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--node", type=Path, default=Path.home() / ".dsh/dsh-runtimes/dsh-primary-runtime/dependencies/node/bin/node.exe")
    args = parser.parse_args()
    if args.revised or args.demo:
        VERSION = "0.3.0-alpha.5"
        ARCHIVE = OUT.parent / "recall-safe" / f"dsh-collab-local-{VERSION}.tgz"
        HASH = "d8150ada96a5564221b6d8e0397067406663b1db413d069f432b13ab1703d0a4"
        PIN, _, TASKS = revised_cases()
        if args.demo:
            PIN, TASKS = supported_case()
            args.out = args.out or OUT / "demo"
    args.out = args.out or OUT / ("revised" if args.revised else "web")
    if args.runtime:
        with tempfile.TemporaryDirectory(prefix="eh-recall-") as tmp:
            here, server = stage(Path(tmp))
            live(args.runtime.resolve(), "recall" + uuid.uuid4().hex, args.node.resolve(), args.out.resolve(), here, server)
    verify(args.out)
