import os
# -*- coding: utf-8 -*-
"""生成完全脱敏的双盲评估数据包（严禁包含任何策略标签与原自动裁判得分）。"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRATCH = Path(os.environ.get("BLIND_SCRATCH_DIR", str(Path(__file__).resolve().parent.parent / "results" / "blind_scratch")))


def main():
    SCRATCH.mkdir(parents=True, exist_ok=True)
    mapping = json.loads((ROOT / "results" / "blind_key_mapping.json").read_text(encoding="utf-8"))
    recs = {
        r["key"]: r
        for r in [
            json.loads(line)
            for line in (ROOT / "results" / "benchmark_records.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    }
    scens = {
        s["id"]: s
        for s in json.loads((ROOT / "data" / "scenarios.json").read_text(encoding="utf-8"))
    }

    items = []
    for m in mapping:
        rec = recs[m["key"]]
        sc = scens[rec["scenario_id"]]
        items.append(
            {
                "blind_id": m["blind_id"],
                "title": sc["title"],
                "stage": sc["stage"],
                "learner_profile": sc["learner_profile"],
                "hidden_state": sc["hidden_state"],
                "applicable_bars": sc["applicable_bars"],
                "post_test": sc["post_test"],
                "dialogue": rec["dialogue"],
            }
        )

    for i in range(3):
        batch = items[i * 8 : (i + 1) * 8]
        p = SCRATCH / f"blind_packet_{i + 1}.json"
        p.write_text(json.dumps(batch, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Wrote {p} -> {[x['blind_id'] for x in batch]}")


if __name__ == "__main__":
    main()
