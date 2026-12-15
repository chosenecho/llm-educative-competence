"""W5 构造作答。默认只演练统计，真人独立性始终待核验。"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.learning.calibration import calibrate, export_packets  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--export", type=Path, help="新建目录，分发 R1、R2 独立盲包")
    action.add_argument("--import-ratings", type=Path, help="读取原目录及两份填好的 ratings.json")
    args = parser.parse_args()
    try:
        if args.export:
            export_packets(args.export)
            return
        report = calibrate(args.import_ratings)
    except (ValueError, KeyError, OSError, TypeError, AttributeError) as exc:
        parser.error(str(exc))
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
