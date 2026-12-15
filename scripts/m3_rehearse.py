#!/usr/bin/env python3
"""Render or replay the synthetic M3 rehearsal without external services."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.learning.pilot_report import analyze, rehearse, render  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, help="JSON array exported by --events")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--events", action="store_true", help="emit original synthetic events")
    output.add_argument("--json", action="store_true", help="emit metrics and event references")
    args = parser.parse_args()
    events = json.loads(args.replay.read_text(encoding="utf-8-sig")) if args.replay else rehearse()
    report = analyze(events)
    if args.json or args.events:
        print(json.dumps(events if args.events else report, ensure_ascii=False, indent=2))
    else:
        print(render(report))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
