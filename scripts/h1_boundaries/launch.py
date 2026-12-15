"""Use the existing temporary DSH Web launcher with an independently checked package."""
import argparse
import hashlib
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import uuid

from cases import HERE, OUT, VERSION, require
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "h1_versions"))
from h1_barrier import run as engine
import webtest

ARCHIVE = engine.OUT / engine.FILE


def execute(runtime, node, out, change=False):
    data = ARCHIVE.read_bytes()
    require(data == engine.build() and engine.VERSION == VERSION, "candidate differs")
    digest = hashlib.sha256(data).hexdigest()
    with tempfile.TemporaryDirectory(prefix="eh-boundary-") as tmp:
        with patch.multiple(webtest, VERSION=VERSION, ARCHIVE=ARCHIVE, HASH=digest):
            here, server = webtest.stage(Path(tmp))
        (here / "run.py").write_text(
            f"import runpy,sys\nsys.path.insert(0,{str(HERE)!r})\n"
            f"if {change!r}: sys.argv.append('--change')\nrunpy.run_module('drive',run_name='__main__')\n",
            encoding="utf8")
        print("archive", digest, flush=True)
        webtest.live(runtime.resolve(), "boundary" + uuid.uuid4().hex, node.resolve(), out.resolve(), here, server)
        (out / "bundle.sha256").write_text(digest + "\n", encoding="ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    parser.add_argument("--change", action="store_true")
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--node", type=Path, default=Path.home() / ".dsh/dsh-runtimes/dsh-primary-runtime/dependencies/node/bin/node.exe")
    args = parser.parse_args()
    execute(args.runtime, args.node, args.out or OUT / ("change" if args.change else "web"), args.change)
