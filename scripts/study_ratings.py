"""Offline return, adjudication and analysis for an existing M3 field database."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.field_ratings import adjudicate, import_ratings, pending_cases, report, trace
from app.study import StudyError, _outside
from scripts.run_study import build_server
from src.learning.calibration import _read


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--mode", choices=("synthetic", "walkthrough", "pilot"), default="synthetic")
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--live", action="store_true", help="Match an existing live-provider study")
    commands = parser.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("import")
    collect.add_argument("--r1", type=Path, required=True)
    collect.add_argument("--r2", type=Path, required=True)
    collect.add_argument("--reviewers", nargs=2, required=True)
    commands.add_parser("adjudicate").add_argument("file", type=Path)
    for action in ("pending", "report", "trace"):
        commands.add_parser(action).add_argument("--out", type=Path, required=action != "report")
    args = parser.parse_args(argv)
    try:
        if not (_outside(args.data_dir) / "study.sqlite3").is_file():
            parser.error("请指定已有研究库。")
        with build_server(args.data_dir, mode=args.mode, approval=args.approval, live=args.live) as server:
            study, secret = server.study, server.secret
            if args.command == "import":
                result = import_ratings(study, secret, _read(_outside(args.r1)), _read(_outside(args.r2)),
                                        args.reviewers)
            elif args.command == "adjudicate":
                result = adjudicate(study, secret, _read(_outside(args.file)))
            else:
                action = {"pending": pending_cases, "report": report, "trace": trace}[args.command]
                result = action(study, secret)
        if getattr(args, "out", None):
            data = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False).encode()
            fd = os.open(_outside(args.out), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "wb") as out:
                out.write(data)
        else:
            print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    except (OSError, ValueError, sqlite3.Error, RuntimeError, OverflowError, ImportError) as exc:
        parser.error(str(exc) if isinstance(exc, StudyError) else "请检查研究配置、输入格式、量表与新输出路径。")


if __name__ == "__main__":
    main()
