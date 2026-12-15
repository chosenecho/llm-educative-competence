"""Build alpha.2 from a pinned alpha.1 archive. Replay uses only a local fixed adapter."""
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
BASE = ROOT / "results/h1/focus/dsh-collab-local-0.3.0-alpha.1.tgz"
OLD_SHA = "3219fbace6c64d51e97097ecaabd4005f551a43de92ead1ddcfc95e1740a35fb"
POLICY_SHA = "8f0d162aa848bc583aca85f7cafd9bdefcdfba1c45c3abe8c07f2a81232820a4"
VERSION = "0.3.0-alpha.2"
FILE = f"{PACKAGE}-{VERSION}.tgz"
OUT = ROOT / "results/h1/switch"
ARMS = ("off", "alpha1", "alpha2")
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
    check(sha(data) == OLD_SHA, "alpha.1 changed")
    entries = files(data)
    policy = (HERE / "policy.mjs").read_text(encoding="utf8").encode()
    check(sha(policy) == POLICY_SHA, "frozen policy changed")
    meta = json.loads(entries["package.json"])
    check(meta["name"] == PACKAGE and meta["version"] == "0.3.0-alpha.1", "manifest")
    check(list(entries) == ["package.json", *meta["files"]], "package entries")
    meta["version"] = VERSION
    entries["package.json"] = json.dumps(meta, ensure_ascii=False, indent=2).encode()
    entries["policy.mjs"] = policy
    entries["README.md"] = entries["README.md"].replace(b"0.3.0-alpha.1", VERSION.encode())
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
    for name in ("dsh-commands", "dsh-app-boot", "dsh-agent-loop-testkit", "dsh-agent-loop", "cordis"):
        meta = deps / "@deepseek-ai" / name / "package.json"
        versions[name] = json.loads(meta.read_bytes())["version"]
        check(versions[name] == ("4.2.0" if name == "cordis" else "0.3.0-rc.2"), name)
    with tempfile.TemporaryDirectory(prefix="eh-switch-") as temp:
        base = Path(temp)
        shutil.copytree(deps, base / "node_modules")
        target = base / "node_modules" / PACKAGE
        target.mkdir()
        (base / "package.json").write_text(json.dumps(dict(name="eh-switch", private=True, type="module",
            dsh={"profile": {"bundles": [PACKAGE]}})), encoding="utf8")
        (base / "cordis.yml").write_text("[]\n", encoding="utf8")
        for file in ("plan.json", "replay.mjs"):
            shutil.copyfile(HERE / file, base / file)
        for arm in ARMS:
            data = (BASE if arm == "alpha1" else out / FILE).read_bytes()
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
    instruction = json.loads((out / "alpha1.json").read_bytes())["instruction"]
    for arm in ARMS:
        result = json.loads((out / (arm + ".json")).read_bytes())
        check(result["arm"] == arm and result["instruction"] == instruction, arm)
        rows = iter(result["rows"])
        seen = set()
        for case in PLAN:
            history = []
            actual = []
            for i, text in enumerate(case["turns"], 1):
                row = next(rows)
                history.append(["user", text])
                check(row["history"] == history and row["turn"] == i and
                      row["session"] == case["id"] + "-" + arm, "history")
                check(row["reason"] == "completed" and row["stale"] == 0 and row["calls"] == 1, row)
                check(not seen.intersection(row["ids"]), "old hint replayed")
                seen.update(row["ids"])
                actual.append(len(row["ids"]))
                history.append(["assistant", "固定回复" + str(i)])
            print(arm, case["id"], actual)
            check(actual == case.get(arm, [0] * len(actual)), "unexpected hints")
        check(next(rows, None) is None, "extra turns")
    print("PASS package and 24 local AgentLoop turns")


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
