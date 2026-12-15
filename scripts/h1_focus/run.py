"""Build a pinned, isolated DSH experiment. Without --runtime, only read saved evidence."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from h1_model_compare import BUNDLE, ROOT, FLASH, FLASH_REPLY, stage_plugin

PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf8"))
OUT = ROOT / "results/h1/focus"
PACKAGE = "dsh-collab-local"
FILE = PACKAGE + "-" + PLAN["version"] + ".tgz"
LOOP = HERE.parent / "h1_model_loop.mjs"


def require(value, label):
    if not value:
        raise ValueError(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def candidate(dest):
    # Reuse the immutable command and hook implementation. Only swap its decision function.
    require(digest(BUNDLE.read_bytes()) == PLAN["base_sha256"], "base changed")
    stage_plugin(dest, BUNDLE)
    chat = dest / "chat.mjs"
    source = chat.read_text(encoding="utf8")
    start = source.index("// Only the first, direct request")
    end = source.index("function notice(", start)
    body = source[:start] + "import { guidance } from './policy.mjs'\n\n" + source[end:]
    chat.write_bytes(body.encode())
    for name in ("policy.mjs", "README.md"):
        (dest / name).write_bytes((HERE / name).read_text(encoding="utf8").encode())
    meta = dest / "package.json"
    manifest = json.loads(meta.read_bytes())
    manifest.update(version=PLAN["version"], description="直接阅读小样实验", private=True)
    manifest.pop("scripts", None)
    manifest["files"].append("policy.mjs")
    meta.write_bytes(json.dumps(manifest, ensure_ascii=False, indent=2).encode())
    archive = io.BytesIO()
    with tarfile.open(mode="w", fileobj=archive, format=tarfile.USTAR_FORMAT) as output:
        for name in ["package.json", *manifest["files"]]:
            data = (dest / name).read_bytes()
            info = tarfile.TarInfo("package/" + name)
            info.size = len(data)
            output.addfile(info, io.BytesIO(data))
    compressed = io.BytesIO()
    with gzip.GzipFile(fileobj=compressed, mode="wb", mtime=0) as output:
        output.write(archive.getvalue())
    return compressed.getvalue()


def config(bundle):
    return dict(**PLAN, options=FLASH, endpoint="http://127.0.0.1:3425/v1/chat/completions",
                response_model=FLASH_REPLY, package_sha256=digest(bundle),
                driver_sha256=digest(LOOP.read_text(encoding="utf8").encode()))


def run(runtime, out, replay):
    path = out / ("replay.json" if replay else "calls.jsonl")
    if path.exists():
        raise FileExistsError(path)
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(prefix="eh-focus-") as tmp:
        base = Path(tmp)
        deps = base / "node_modules"
        for name in ("dsh-commands", "dsh-app-boot", "dsh-agent-loop-testkit", "dsh-agent-loop", "cordis"):
            meta = runtime / "node_modules/@deepseek-ai" / name / "package.json"
            expected = "4.2.0" if name == "cordis" else "0.3.0-rc.2"
            require(json.loads(meta.read_bytes())["version"] == expected, name)
        shutil.copytree(runtime / "node_modules", deps)
        dest = deps / PACKAGE
        dest.mkdir()
        archive = candidate(dest)
        cfg = config(archive)
        for name, data in [(FILE, archive), ("cases.json", json.dumps(cfg, ensure_ascii=False, indent=2).encode())]:
            target = out / name
            if target.exists():
                require(target.read_bytes() == data, f"Refusing a changed plan: {name}")
            else:
                target.write_bytes(data)
        shutil.copyfile(out / "cases.json", base / "cases.json")
        (base / "package.json").write_text(json.dumps(dict(name="eh-focus", private=True, type="module",
                                                               dsh={"profile": {"bundles": [PACKAGE]}})))
        (base / "cordis.yml").write_text("[]\n")
        if replay:
            from h1_model_compare import CASES
            regression = [dict(id=k, text=t[0], old=h[0]) for k, t, h, _ in CASES]
            (base / "regression.json").write_text(json.dumps(regression))
            original = deps / "dsh-collab-original"
            original.mkdir()
            stage_plugin(original, BUNDLE)
        shutil.copyfile(HERE / "replay.mjs" if replay else LOOP, base / "runner.mjs")
        subprocess.run(["node", "runner.mjs", str(path.resolve())], cwd=base, timeout=1200, check=True)


def verify(out, mode):
    with tempfile.TemporaryDirectory(prefix="eh-check-") as tmp:
        archive = candidate(Path(tmp))
    require(archive == (out / FILE).read_bytes(), "archive differs")
    cfg = config(archive)
    require(cfg == json.loads((out / "cases.json").read_bytes()), "configuration drift")
    if mode != "replay":
        rows = [json.loads(line) for line in (out / "calls.jsonl").read_bytes().splitlines()]
        order = [(case, arm) for n, case in enumerate(PLAN["cases"])
                 for arm in (("on", "off") if n % 2 else ("off", "on"))]
        note = (HERE / "policy.mjs").read_text(encoding="utf8").split("export const instruction = '")[1].split("'")[0]
        for (case, arm), row in zip(order, rows, strict=True):
            key = (case["id"], arm)
            require((row["id"], row["arm"]) == key and "error" not in row, key)
            history = [dict(role="system", content="You are an AI agent powered by DeepSeek Harness.")]
            for turn, count, call in zip(case["turns"], case["hints"], row["calls"], strict=True):
                n = count if arm == "on" else 0
                history.append(dict(role="user", content=turn))
                require(call["hints"] == n and call["messages"] == history + [dict(role="user", content=note)] * n, key)
                require(call["finish"] == "stop" and call["model"] == FLASH_REPLY and call["text"].strip(), key)
                usage = call["usage"]
                require(usage["prompt_tokens"] + usage["completion_tokens"] == usage["total_tokens"], key)
                history.append(dict(role="assistant", content=call["text"]))
        print("PASS live request evidence, quality requires separate review", len(rows))
    if mode != "live":
        from check_replay import check
        check(json.loads((out / "replay.json").read_bytes()), cfg)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--mode", choices=["live", "replay", "both"], default="both")
    args = parser.parse_args()
    if args.runtime:
        if args.mode == "both":
            parser.error("Choose --mode live or --mode replay to generate a fresh run")
        run(args.runtime, args.out, args.mode == "replay")
    verify(args.out, args.mode)
