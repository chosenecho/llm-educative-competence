"""Build alpha.6 from a pinned alpha.5 archive. Replay uses only a local fixed adapter."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PACKAGE = "dsh-collab-local"
BASE = ROOT / "results/h1/recall-safe/dsh-collab-local-0.3.0-alpha.5.tgz"
OLD_SHA = "d8150ada96a5564221b6d8e0397067406663b1db413d069f432b13ab1703d0a4"
POLICY_SHA = "a2bd6a17df5b630f9aa41e3b6eaf54865a34ccbfcedd3b35bde4898db7285117"
VERSION = "0.3.0-alpha.6"
FILE = f"{PACKAGE}-{VERSION}.tgz"
OUT = ROOT / "results/h1/barrier"
ARMS = ("off", "alpha6")
PLAN = json.loads((HERE / "plan.json").read_bytes())


def check(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def files(data):
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        entries = {}
        for member in archive:
            name = member.name.removeprefix("package/")
            check(member.isfile() and member.name == "package/" + name and
                  Path(name).name == name and name not in entries, member.name)
            entries[name] = archive.extractfile(member).read()
    return entries


def build():
    data = BASE.read_bytes()
    check(sha(data) == OLD_SHA, "alpha.5 changed")
    entries = files(data)
    policy = (HERE / "policy.mjs").read_text(encoding="utf8").encode()
    check(sha(policy) == POLICY_SHA, "frozen policy changed")
    meta = json.loads(entries["package.json"])
    check(meta["name"] == PACKAGE and meta["version"] == "0.3.0-alpha.5", "manifest")
    check(list(entries) == ["package.json", *meta["files"]], "package entries")
    meta["version"] = VERSION
    meta["description"] = "仅本会话的文字请求边界实验"
    entries["package.json"] = json.dumps(meta, ensure_ascii=False, indent=2).encode()
    entries["policy.mjs"] = policy
    entries["index.mjs"] = entries["index.mjs"].replace(b"inject = ['commands']", b"inject = ['commands', 'llm']")
    chat = (HERE / "chat.mjs").read_text(encoding="utf8")
    old_chat = entries["chat.mjs"].decode()
    slots = old_chat[old_chat.index("export function hasSchedulingConstraints"):]
    entries["chat.mjs"] = (chat + "\n" + slots).encode()
    entries["README.md"] = (HERE / "README.md").read_text(encoding="utf8").encode()
    compressed = io.BytesIO()
    with gzip.GzipFile(fileobj=compressed, mode="wb", mtime=0) as stream:
        with tarfile.open(mode="w", fileobj=stream, format=tarfile.USTAR_FORMAT) as archive:
            for name, content in entries.items():
                info = tarfile.TarInfo("package/" + name)
                info.size = len(content)
                archive.addfile(info, io.BytesIO(content))
    return compressed.getvalue()


def replay(runtime, out):
    deps = runtime / "node_modules"
    versions = {}
    for name in ("dsh-llm", "dsh-commands", "dsh-app-boot", "dsh-agent-loop-testkit", "dsh-agent-loop", "cordis"):
        meta = deps / "@deepseek-ai" / name / "package.json"
        versions[name] = json.loads(meta.read_bytes())["version"]
        check(versions[name] == ("4.2.0" if name == "cordis" else "0.3.0-rc.2"), name)
    with tempfile.TemporaryDirectory(prefix="eh-barrier-") as temp:
        base = Path(temp)
        shutil.copytree(deps, base / "node_modules")
        target = base / "node_modules" / PACKAGE
        target.mkdir()
        (base / "package.json").write_text(json.dumps(dict(name="eh-barrier", private=True, type="module",
            dsh={"profile": {"bundles": [PACKAGE]}})), encoding="utf8")
        (base / "cordis.yml").write_text("[]\n", encoding="utf8")
        for file in ("plan.json", "replay.mjs"):
            shutil.copyfile(HERE / file, base / file)
        for arm in ARMS:
            data = (out / FILE).read_bytes()
            for name, content in files(data).items():
                (target / name).write_bytes(content)
            subprocess.run(["node", "replay.mjs", arm, str(out / (arm + ".json"))],
                           cwd=base, check=True, timeout=120)
        (out / "versions.json").write_text(json.dumps(versions, indent=2), encoding="utf8")


def verify(out):
    data = build()
    check((out / FILE).read_bytes() == data, "non-reproducible package")
    print(FILE, sha(data))
    versions = json.loads((out / "versions.json").read_bytes())
    check(versions["dsh-agent-loop"] == "0.3.0-rc.2" and versions["cordis"] == "4.2.0", "runtime")
    policy = files(data)["policy.mjs"].decode()
    ack, system, block = [policy.split("export const " + name + " = '")[1].split("'")[0]
                          for name in ["confirmation", "system", "blocked"]]
    checks = json.loads((out / "blocked.json").read_bytes())
    check([c["kind"] for c in checks] == ["user", "fixture-unknown", "user"] and
          [c["reply"] for c in checks] == [ack, block, block] and
          all(c["calls"] == [] for c in checks), "unknown source not blocked")
    ids = set()
    for arm in ARMS:
        result = json.loads((out / (arm + ".json")).read_bytes())
        check(result["arm"] == arm, arm)
        rows = iter(result["rows"])
        for case in PLAN:
            history = []
            suffix = None
            for i, text in enumerate(case["turns"]):
                row = next(rows)
                history.append(["user", text])
                local = arm == "alpha6" and i in case.get("barriers", [])
                expected = ack if local else case["answers"][i]
                if local:
                    suffix = [["system", system]]
                    check(not row["calls"], row)
                else:
                    check(len(row["calls"]) == 1, row)
                    call = row["calls"][0]
                    if suffix is not None:
                        suffix.append(["user", text])
                        check(call["messages"] == suffix and call["session"] not in ids and
                              call["session"] != row["session"] and call["clean"], row)
                        ids.add(call["session"])
                        suffix.append(["assistant", expected])
                    else:
                        check(call["session"] == row["session"] and
                              [m for m in call["messages"] if m[0] != "system"] == history, row)
                history.append(["assistant", expected])
                check(row["history"] == history and row["turn"] == i+1 and row["reason"] == "completed"
                      and row["session"] == case["id"] + "-" + arm, row)
        check(next(rows, None) is None, "extra turns")
    print("PASS package and", len(ARMS) * sum(len(c["turns"]) for c in PLAN), "local AgentLoop turns")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve()
    if args.runtime or args.build:
        out.mkdir(parents=True, exist_ok=True)
        bundle = build()
        path = out / FILE
        if path.exists():
            check(path.read_bytes() == bundle, "existing package differs")
        else:
            path.write_bytes(bundle)
        print(path, sha(bundle), flush=True)
    if args.runtime:
        check(not any(out.glob("*.json")), "use a fresh output directory")
        replay(args.runtime, out)
    if not args.build or args.runtime:
        verify(out)
