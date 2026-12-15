"""Run the existing isolated Web harness with the frozen alpha.2 package and three probes."""
import argparse
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time

from shadow import HERE, ITEMS, OUT, PIN, require
from trial import package

VERSION = "0.3.0-alpha.2"
NOTE = "[collab:turn] 仅本轮：请把每个成品直接写在本条回复里，读者不用另做动作或切换工具。"
CASES = {"LIGHT": ["04", "08"], "BUTTON": ["22", "17"], "TRANSLATE": ["14"]}
TASKS = {k: [dict(text=ITEMS[i][1], hint=int(n == 0)) for n, i in enumerate(ids)] for k, ids in CASES.items()}


def stage(base):
    # Reuse the exact original relay, UI controls, shutdown checks and verification.
    # Adapt only a temporary copy. No changes to the previous round's files.
    here = base / "scripts/h1_revise"
    web = here.parent / "dsh_web"
    here.mkdir(parents=True)
    web.mkdir()
    (base / "plugins").mkdir()
    package(base / "plugins/deepseek-harness")
    for name in ["browser.py", "flash.py", "stop.ps1", "loopback.cjs", "local.yml"]:
        shutil.copyfile(HERE.parent / "dsh_web" / name, web / name)
    for path in [web / "start.ps1", here / "run.py", here / "verify.py"]:
        text = (HERE.parent / path.parent.name / path.name).read_text(encoding="utf8")
        require("'0.2.0'" in text or '"0.2.0"' in text, "version anchor")
        text = text.replace("0.2.0", VERSION).replace("PASS 8 Web records", "PASS 10 Web records")
        if path.name == "verify.py":
            # Chromium innerText omits CSS list markers. Strip only line-start
            # Markdown list prefixes from the model reply, keeping body numbers.
            text = text.replace('plain(row["answer"])', 'plain(unlist(row["answer"]))')
            text = text.replace('plain(prior)', 'plain(unlist(prior))')
            text = text.replace('def plain(value):', 'from display import unlist\n\ndef plain(value):')
            shutil.copyfile(HERE / "display.py", here / "display.py")
        path.write_text(text, encoding="utf8")
    contract = (HERE.parent / "h1_revise/contract.py").read_text(encoding="utf8")
    prefix = contract[:contract.index("DIGEST = ")]
    hints = {(name, 1): NOTE for name in TASKS}
    spec = f"DIGEST = {PIN!r}\nTASKS = {TASKS!r}\nHINTS = {hints!r}\n\n"
    (here / "contract.py").write_text(prefix + spec + contract[contract.index("def user("):], encoding="utf8")
    return here, web


def live(runtime, name, node, folder, here, web):
    require(not folder.exists(), "use a fresh evidence directory")
    require(runtime.is_relative_to(Path(tempfile.gettempdir()).resolve()), "temporary runtime only")
    cli = runtime / "node_modules/@deepseek-ai/dsh/package.json"
    require(json.loads(cli.read_bytes())["version"] == "0.3.0-rc.2", "DSH version")
    modes = ["off", "on"]
    homes = [runtime / f"{name}-{mode}" for mode in modes]
    require(all(not home.exists() for home in homes), "run id in use")
    for port in [18942, 18943, 18944]:
        with socket.socket() as s:
            s.bind(("127.0.0.1", port))
    common = ["-Runtime", str(runtime), "-Run", name]
    try:
        for mode in modes:
            subprocess.run(["pwsh", "-NoProfile", "-File", web / "start.ps1", *common,
                            "-Mode", mode, "-Node", node, "-Flash"], check=True, timeout=60)
        deadline = time.monotonic() + 120
        for home in homes:
            while "dsh web: http" not in (home / "out.log").read_text(encoding="utf8"):
                require(time.monotonic() < deadline, "Web startup")
                time.sleep(1)
        subprocess.run([sys.executable, "-B", "-X", "utf8", here / "run.py", runtime, name, "--output", folder],
                       check=True, timeout=3000)
    finally:
        subprocess.run(["pwsh", "-NoProfile", "-File", web / "stop.ps1", *common], check=True, timeout=60)


if __name__ == "__main__":
    import uuid
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--node", type=Path, default=Path.home() / ".dsh/dsh-runtimes/dsh-primary-runtime/dependencies/node/bin/node.exe")
    parser.add_argument("--out", type=Path, default=OUT / "web")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="eh-probe-") as tmp:
        here, web = stage(Path(tmp))
        if args.runtime:
            live(args.runtime.resolve(), "probe" + uuid.uuid4().hex, args.node.resolve(), args.out.resolve(), here, web)
        require(len(list(args.out.glob("*.json"))) == 10, "expected exactly ten Web trials")
        subprocess.run([sys.executable, "-B", "-X", "utf8", here / "verify.py", args.out.resolve()], check=True)
