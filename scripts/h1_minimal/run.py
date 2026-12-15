"""Rebuild alpha.7 without npm. The bundle has only a manifest, patch and system section."""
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
OUT = HERE.parents[1] / "results/h1/minimal"
PACKAGE = "dsh-collab-local"
VERSION = "0.3.0-alpha.7"
FILE = f"{PACKAGE}-{VERSION}.tgz"
ARMS = ("off", "alpha7")


def check(ok, why):
    if not ok:
        raise ValueError(why)


def build() -> bytes:
    compressed = io.BytesIO()
    with gzip.GzipFile(fileobj=compressed, mode="wb", mtime=0) as stream:
        with tarfile.open(mode="w", fileobj=stream, format=tarfile.USTAR_FORMAT) as archive:
            for name in ("package.json", "index.mjs", "cordis.patch.yml"):
                content = (HERE / name).read_text(encoding="utf8").encode()
                info = tarfile.TarInfo("package/" + name)
                info.size = len(content)
                archive.addfile(info, io.BytesIO(content))
    return compressed.getvalue()


def stage(out):
    data = build()
    out.mkdir(parents=True, exist_ok=True)
    path = out / FILE
    if not path.exists():
        path.write_bytes(data)
    check(path.read_bytes() == data, "existing package differs")
    print(FILE, hashlib.sha256(data).hexdigest(), flush=True)


def files(data):
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        entries = {}
        for member in archive:
            name = member.name.removeprefix("package/")
            check(member.isfile() and member.name == "package/" + name and
                  Path(name).name == name and name not in entries, member.name)
            entries[name] = archive.extractfile(member).read()
    return entries


def replay(runtime, out):
    deps = runtime / "node_modules"
    versions = {}
    for name in ("dsh-llm", "dsh-system-prompt", "dsh-tools", "dsh-tool-registry-native", "dsh-app-boot", "dsh-agent-loop-testkit", "dsh-agent-loop", "cordis"):
        meta = deps / "@deepseek-ai" / name / "package.json"
        versions[name] = json.loads(meta.read_bytes())["version"]
        check(versions[name] == ("4.2.0" if name == "cordis" else "0.3.0-rc.2"), name)
    with tempfile.TemporaryDirectory(prefix="eh-minimal-") as temp:
        base = Path(temp)
        shutil.copytree(deps, base / "node_modules")
        target = base / "node_modules" / PACKAGE
        target.mkdir()
        (base / "package.json").write_text(json.dumps(dict(name="eh-minimal", private=True, type="module",
            dsh={"profile": {"bundles": [PACKAGE]}})), encoding="utf8")
        (base / "cordis.yml").write_text("[]\n", encoding="utf8")
        for file in ("replay.mjs",):
            shutil.copyfile(HERE / file, base / file)
        for arm in ARMS:
            data = (out / FILE).read_bytes()
            for name, content in files(data).items():
                (target / name).write_bytes(content)
            subprocess.run(["node", "replay.mjs", arm, str(out / (arm + ".json"))],
                           cwd=base, check=True, timeout=120)
        (out / "versions.json").write_text(json.dumps(versions, indent=2), encoding="utf8")


SHA = "7aa1a3dadc0ff8cbbb98fd92e39ab43b58c8703c4fa676726afcd23351463e41"
SENTENCE = "尊重用户当下的选择，帮助他们借助 AI 做成想做的事，也可以在合适的时候一起发现新的需求、兴趣和可能性。"
PLAN = [("plain", 1), ("plain", 2), ("plain", 3), ("tool-ok", 1),
        ("tool-error", 1), ("tool-denied", 1), ("adapter-error", 1), ("adapter-error", 2)]


def verify(out):
    data = (out / FILE).read_bytes()
    check(build() == data and hashlib.sha256(data).hexdigest() == SHA, "frozen archive differs")
    versions = json.loads((out / "versions.json").read_bytes())
    check(len(versions) == 8 and versions["cordis"] == "4.2.0" and
          all(v == "0.3.0-rc.2" for k, v in versions.items() if k != "cordis"), "versions")
    results = []
    for arm in ARMS:
        payload = json.loads((out / (arm + ".json")).read_bytes())
        rows = payload["rows"]
        check(payload["arm"] == arm and [(r["session"], r["turn"]) for r in rows] == PLAN, arm)
        for row in rows:
            case = row["session"]
            tool = case.startswith("tool-")
            failed = case == "adapter-error" and row["turn"] == 1
            check(row["reason"] == ("error" if failed else "completed"), case)
            check(row["outputs"][-1:] == ([] if failed else ["固定回复" + str(row["turn"])]), case)
            check(len(row["calls"]) == (2 if tool else 1), case)
            check(row["executions"] == ([case] if case in ("tool-ok", "tool-error") else []), case)
            for call in row["calls"]:
                msgs = call["messages"]
                check(msgs[0]["role"] == "system" and call["provider"] == "offline", case)
                check(json.dumps(call, ensure_ascii=False).count(SENTENCE) == int(arm == "alpha7"), case)
                if arm == "alpha7":
                    check(msgs[0]["content"].pop() == {"type":"text", "text":SENTENCE}, case)
                check([b["text"] for b in msgs[0]["content"]][-2:] == ["原有宿主指令。", "保留原有权限。"], case)
                check(any(m["source"] == "runtime-context" and "上下文代号：白帆。" in
                          m["content"][0]["text"] for m in msgs), case)
                check(any(m["source"] == "user" and m["content"][0]["text"] == row["text"] for m in msgs), case)
                check([t["name"] for t in call["tools"]] == ["echo_fixture"], case)
            if tool:
                result = next(m for m in row["calls"][1]["messages"] if m["role"] == "tool")
                check(result["toolCallId"] == "synthetic-call" and result["isError"] == (case != "tool-ok"), case)
                expected = {"tool-ok":"回声：tool-ok", "tool-error":"synthetic-tool-error",
                            "tool-denied":"synthetic-guard-denied"}[case]
                check(expected in result["content"][0]["text"], case)
        results.append(rows)
        print(arm, len(rows), "turns", sum(len(row["calls"]) for row in rows), "adapter calls")
    check(results[0] == results[1], "captured data differ beyond the single sentence")
    print("PASS", FILE, SHA)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--build", action="store_true")
    cli.add_argument("--runtime", type=Path)
    cli.add_argument("--out", type=Path, default=OUT)
    args = cli.parse_args()
    dest = args.out.resolve()
    if args.runtime or args.build:
        stage(dest)
    if args.runtime:
        check(not any(dest.glob("*.json")), "use a fresh output directory")
        replay(args.runtime, dest)
    if not args.build or args.runtime:
        verify(dest)


