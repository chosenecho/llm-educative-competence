"""Isolated DSH profiles. Only the synthetic persona's 'complete' flag is varied."""
import argparse
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import uuid

from experiment import ARCHIVE, HERE, OUT, SHA, VERSION, digest, require
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "h1_versions"))
from h1_minimal import run as builder
import webtest


def execute(runtime, node, out, probe, complete):
    require(not complete or probe, "complete profile is a negative control only")
    require(digest(ARCHIVE) == SHA and ARCHIVE.read_bytes() == builder.build(), "package drift")
    with tempfile.TemporaryDirectory(prefix="eh-opening-") as tmp:
        with patch.multiple(webtest, VERSION=VERSION, ARCHIVE=ARCHIVE, HASH=SHA):
            here, server = webtest.stage(Path(tmp))
        config = server / "local.yml"
        raw = config.read_text(encoding="utf8")
        require(raw.count("complete: true") == 1, "persona")
        if not complete:
            config.write_text(raw.replace("complete: true", "complete: false"), encoding="utf8")
        (here / "run.py").write_text(
            f"import runpy,sys\nsys.path.insert(0,{str(HERE)!r})\n"
            f"if {probe!r}: sys.argv.append('--probe')\n"
            f"if {complete!r}: sys.argv.append('--complete')\n"
            "runpy.run_module('chat_trial',run_name='__main__')\n", encoding="utf8")
        webtest.live(runtime.resolve(), "opening" + uuid.uuid4().hex, node.resolve(), out.resolve(), here, server)
        (out / "bundle.sha256").write_text(SHA + "\n", encoding="ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--node", type=Path, default=Path.home() / ".dsh/dsh-runtimes/dsh-primary-runtime/dependencies/node/bin/node.exe")
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--complete", action="store_true")
    args = parser.parse_args()
    subdir = "complete" if args.complete else "sections" if args.probe else "web"
    execute(args.runtime, args.node, args.out / subdir, args.probe, args.complete)
