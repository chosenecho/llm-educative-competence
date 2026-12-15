"""Run each arm in a fresh DSH Web chat. Reuse pinned temp profiles and strict relay."""
import argparse
from http.server import HTTPServer
import json
from pathlib import Path
import sys
import threading
from unittest.mock import patch

from conditions import HERE, OUT, PIN, VERSION, branches, require, system


def stage(args):
    import launch
    original = launch.webtest.live

    def execute(runtime, name, node, folder, here, server):
        (here / "run.py").write_text(
            f"import runpy,sys\nsys.path.insert(0,{str(HERE)!r})\n"
            f"if {args.grid!r}: sys.argv.append('--grid')\n"
            "sys.argv.append('--inside')\nrunpy.run_module('web11',run_name='__main__')\n", encoding="utf8")
        original(runtime, name, node, folder, here, server)

    with patch.object(launch.webtest, "live", execute):
        launch.execute(args.runtime, args.node, args.output, False, False)


def live(args):
    sys.path.insert(0, str(HERE.parent / "h1_boundaries"))
    import drive
    import grid_probe
    drive.VERSION, drive.PIN = VERSION, grid_probe.GRID_PIN if args.grid else PIN
    trials = list(grid_probe.branches() if args.grid else branches())
    drive.CASES = {key:dict(turns=turns, cut=None) for key, mode, turns in trials}
    args.output.mkdir(parents=True, exist_ok=False)
    with HTTPServer(("127.0.0.1", 18942), drive.AuditedRelay) as relay, drive.sync_playwright() as pw:
        relay.trial = None
        relay.unexpected = 0
        threading.Thread(target=relay.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(headless=True, args=["--disable-background-networking"])
        for key, mode, _ in trials:
            drive.SYSTEM = system(mode)
            drive.dialogue(args, browser, relay, key, mode)
        browser.close()
        relay.shutdown()
        (args.output / "relay.json").write_text(json.dumps(dict(unexpected=relay.unexpected)), encoding="utf8")
        require(relay.unexpected == 0, "unexpected relay traffic")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("runtime", type=Path)
    p.add_argument("run", nargs="?")
    p.add_argument("--inside", action="store_true")
    p.add_argument("--grid", action="store_true")
    p.add_argument("--node", type=Path, default=Path.home() / ".dsh/dsh-runtimes/dsh-primary-runtime/dependencies/node/bin/node.exe")
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    if not args.output:
        args.output = OUT / ("grid" if args.grid else "web")
    (live if args.inside else stage)(args)
