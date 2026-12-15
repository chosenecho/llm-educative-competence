"""Opt-in acceptance against the configured loopback model gateway."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.learning.live_check import CASES, ROUTE, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Send four synthetic turns through the local gateway")
    parser.add_argument("--show-replies", action="store_true", help="Show synthetic teaching replies on stderr")
    parser.add_argument("--out", type=Path, help="New file for metadata only")
    args = parser.parse_args()
    if not args.live:
        print(json.dumps(dict(status="offline", route=ROUTE, cases=list(CASES), sent=0)))
        return 0
    if args.out and (args.out.exists() or not args.out.parent.is_dir()):
        parser.error("Choose a new output file in an existing directory.")
    report = run(show=(lambda mode, text: print(mode, text, file=sys.stderr, flush=True))
                 if args.show_replies else None)
    encoded = json.dumps(report, indent=2, ensure_ascii=False)
    print(encoded)
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as f:
            f.write(encoded + "\n")
    return int(report["status"] != "pass")


if __name__ == "__main__":
    raise SystemExit(main())
