#!/usr/bin/env python3
"""CLI audit validator for Learning v1 task bank, holdout manifest, M2 pack, and fixtures."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.learning.protocol_v1 import (  # noqa: E402
    PROTOCOL_VERSION,
    RUBRIC_VERSION,
    SCHEMA_VERSION,
    TASK_BANK_VERSION,
    load_json,
    score_attempt,
    validate_fixture,
    validate_holdout_manifest,
    validate_m2_sample_pack,
    validate_task_bank,
)
from src.learning.rotation import prepare_fixed_advice, resolve_advice  # noqa: E402


def main() -> int:
    data_dir = REPO_ROOT / "data" / "learning_v1"
    fixtures_dir = REPO_ROOT / "tests" / "fixtures" / "learning_v1"

    tasks_path = data_dir / "tasks_v1.json"
    holdout_path = data_dir / "holdout_manifest.json"
    m2_pack_path = data_dir / "m2_dev_sample_pack.json"

    all_errors: list[str] = []

    print("=" * 72)
    print(
        f"Learning v1 Protocol Audit "
        f"(protocol={PROTOCOL_VERSION}, task_bank={TASK_BANK_VERSION}, "
        f"rubric={RUBRIC_VERSION}, schema={SCHEMA_VERSION})"
    )
    print("=" * 72)

    # 1. Task bank
    task_bank = load_json(tasks_path)
    task_errors = validate_task_bank(task_bank)
    status = "PASS" if not task_errors else "FAIL"
    print(f"[{status}] Task Bank ({tasks_path.relative_to(REPO_ROOT)}): "
          f"{len(task_bank.get('sets', []))} sets, {len(task_bank.get('tasks', []))} tasks")
    for err in task_errors:
        print(f"  - ERROR: {err}")
    all_errors.extend(task_errors)
    if not task_errors:
        checked = 0
        rows = task_bank["rotation_schedule"]["cohorts"]
        for row in rows:
            for phase in ("pre", "immediate", "delayed_7d"):
                view, audit = prepare_fixed_advice(task_bank, row["cohort_id"], phase)
                for advice in view["fixed_ai_advice_pool"]:
                    original = resolve_advice(task_bank, audit, advice["display_label"])
                    if original["text"] != advice["text"] or set(advice) != {"text", "display_label"}:
                        all_errors.append(f"Advice view mismatch: {row['cohort_id']} / {phase}")
                    checked += 1
        print(f"    * {task_bank['rotation_schedule']['revision']}: "
              f"{len(rows)} assignments, {checked} fixed-advice round trips")

    # 2. Holdout manifest
    holdout_manifest = load_json(holdout_path)
    holdout_errors = validate_holdout_manifest(holdout_manifest)
    status = "PASS" if not holdout_errors else "FAIL"
    print(f"[{status}] Holdout Manifest ({holdout_path.relative_to(REPO_ROOT)}): "
          f"status={holdout_manifest.get('status')}, developer_access={holdout_manifest.get('developer_access')}")
    for err in holdout_errors:
        print(f"  - ERROR: {err}")
    all_errors.extend(holdout_errors)

    # 3. M2 dev sample pack
    m2_pack = load_json(m2_pack_path)
    m2_errors = validate_m2_sample_pack(m2_pack, task_bank)
    status = "PASS" if not m2_errors else "FAIL"
    print(f"[{status}] M2 Dev Sample Pack ({m2_pack_path.relative_to(REPO_ROOT)}): "
          f"{len(m2_pack.get('sample_tasks', []))} sample tasks, "
          f"{len(m2_pack.get('concept_graph', {}).get('nodes', []))} concepts, "
          f"{len(m2_pack.get('sample_learner_records', []))} learner records")
    for err in m2_errors:
        print(f"  - ERROR: {err}")
    all_errors.extend(m2_errors)

    # 4. Fictional profile fixtures
    fixture_files = sorted(fixtures_dir.glob("*.json"))
    if not fixture_files:
        msg = f"No fixture JSON files found in {fixtures_dir}"
        print(f"[FAIL] {msg}")
        all_errors.append(msg)
    for fpath in fixture_files:
        fixture = load_json(fpath)
        ferrors = validate_fixture(fixture, task_bank)
        status = "PASS" if not ferrors else "FAIL"
        cases = fixture.get("cases", [])
        print(f"[{status}] Fixture ({fpath.relative_to(REPO_ROOT)}): {len(cases)} case(s)")
        for case in cases:
            cid = case.get("case_id", "<unnamed>")
            try:
                scored = score_attempt(case["rating"], case["attempt"])
                print(
                    f"    * {cid}: task={scored['task_id']}, total={scored['total_score']}, "
                    f"mastery={scored['mastery_status']}, "
                    f"critical_flags={scored['critical_error_flags']}, "
                    f"autonomy_penalty={scored['autonomy_penalty_applied']}"
                )
            except Exception as exc:
                print(f"    * {cid}: EXCEPTION {exc}")
        for err in ferrors:
            print(f"  - ERROR: {err}")
        all_errors.extend(ferrors)

    print("-" * 72)
    if all_errors:
        print(f"AUDIT FAILED with {len(all_errors)} error(s).")
        return 1
    print("AUDIT PASSED: 0 errors across task bank, holdout manifest, M2 pack, and fixtures.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
