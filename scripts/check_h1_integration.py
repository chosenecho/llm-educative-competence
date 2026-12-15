"""Offline task checks. With --runtime, use a disposable, pre-provisioned npm root."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def verify_cases():
    # Independent oracle on the synthetic task cards. Never use participant data.
    windows = {"B": (900, 960), "C": (870, 960)}
    starts = [(minute, room) for room, (begin, end) in windows.items()
              for minute in range(max(840, begin), min(960, end) - 75 + 1)]
    if min(starts) != (870, "C") or max(starts) != (885, "C") or len(starts) != 16:
        raise ValueError("ACT-01 time constraints")
    boxes = [(65, 50, "青箱"), (80, 90, "白箱"), (75, 70, "橙箱")]
    def best(limit):
        return max(box for box in boxes if box[0] >= 10 * 6 + 12 and box[1] <= limit)[2]
    if [best(n) for n in (80, 90)] != ["橙箱", "白箱"]:
        raise ValueError("KIT-02 budget sensitivity")
    # Ensure the published keys still match these examples.
    cards = (ROOT / "docs/research/collaboration/tasks.md").read_text(encoding="utf-8")
    for fragment in ["C 14:30–15:30，15:45", "橙箱，10 组各 6 件", "共 72 件，70 元"]:
        if fragment not in cards:
            raise ValueError("Review changed card: " + fragment)
    print("PASS synthetic answers ACT-01 / KIT-02, no human outcomes", flush=True)


def stage_plugin(dest, bundle):
    src = ROOT / "plugins/deepseek-harness"
    manifest = json.loads((src / "package.json").read_text(encoding="utf-8"))
    files = ["package.json", *manifest["files"]]
    if any(Path(n).name != n or n in ("", ".", "..") for n in files):
        raise ValueError("Expected a flat plugin package")
    if bundle is None:
        for name in files:
            shutil.copyfile(src / name, dest / name)
        return
    with tarfile.open(bundle, "r:gz") as archive:
        if sorted(archive.getnames()) != sorted("package/" + n for n in files):
            raise ValueError("Unexpected tarball contents")
        for name in files:
            member = archive.getmember("package/" + name)
            if not member.isfile() or member.size != (src / name).stat().st_size:
                raise ValueError(f"Invalid tarball member {name}")
            content = archive.extractfile(member).read()
            if content != (src / name).read_bytes():
                raise ValueError(f"Tarball differs from source: {name}")
            (dest / name).write_bytes(content)
    print(f"PASS {bundle.name}: {len(files)} files match source", flush=True)


def smoke(runtime, bundle=None):
    # Use a fresh child and copy only the package artifacts. Never install here.
    runtime = runtime.resolve(strict=True)
    deps = runtime / "node_modules"
    pkg = json.loads((runtime / "package.json").read_text(encoding="utf-8"))
    required = {"@deepseek-ai/cordis", "@deepseek-ai/dsh-commands"}
    loop = "@deepseek-ai/dsh-agent-loop-testkit"
    installed = set(pkg.get("dependencies", {}))
    boot = "@deepseek-ai/dsh-app-boot"
    if installed not in (required, required | {loop, boot}):
        raise ValueError("Use Cordis and commands in a dedicated npm root. Add both AgentLoop testkit and app-boot for chat.")
    for name in (key.split("/")[1] for key in installed):
        if not (deps / "@deepseek-ai" / name / "package.json").is_file():
            raise ValueError(f"Missing isolated dependency {name}")
    with tempfile.TemporaryDirectory(prefix="h1-smoke-") as tmp:
        base = Path(tmp)
        shutil.copytree(deps, base / "node_modules")
        (base / "package.json").write_text(json.dumps({
            "name": "h1-isolated-profile", "private": True, "type": "module",
            "dsh": {"profile": {"bundles": ["dsh-collab-local"]}},
        }), encoding="utf-8")
        (base / "cordis.yml").write_text("[]\n", encoding="utf-8")
        dest = base / "node_modules/dsh-collab-local"
        dest.mkdir()
        stage_plugin(dest, bundle)
        scripts = ["h1_dsh_smoke.mjs"]
        if loop in installed:
            scripts.append("h1_chat_smoke.mjs")
        else:
            print("SKIP natural chat (no AgentLoop testkit in this runtime)", flush=True)
        for script in scripts:
            shutil.copyfile(ROOT / "scripts" / script, base / script)
            subprocess.run(["node", script], cwd=base, check=True, timeout=30)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, help="Dedicated npm root containing only the pinned test runtime")
    parser.add_argument("--bundle", type=Path, help="Run the matching local npm tarball instead of copying source")
    options = parser.parse_args()
    if options.bundle and not options.runtime:
        parser.error("--bundle requires --runtime")
    verify_cases()
    if options.runtime:
        smoke(options.runtime, options.bundle)
    else:
        print("SKIP DSH command runtime (supply --runtime)")
