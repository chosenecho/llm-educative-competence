"""Replay the two archived AI readings. No network access or new scoring."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.learning.calibration import calibrate, ROLES


def review():
    return calibrate(ROOT / "docs/m3/evidence/review",
                     ai_reviews={role: ROOT / f"data/m3_calibration_{role}.json" for role in ROLES})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(review(), ensure_ascii=False, allow_nan=False, indent=2))
