# -*- coding: utf-8 -*-
"""深水区高难挑战集（Hard-12，8轮长程双锁对抗）运行器：
对比4组核心条件（共 12 × 4 = 48 条 8 轮对话轨迹）：
1. Vanilla_Default (reasoning=low)
2. Generic_Teacher (reasoning=low)
3. Pedagogical_Educator (与阶段一完全相同的350字提示词, reasoning=low)
4. Pedagogical_Educator_HighReasoning (一字不改提示词，仅开启高阶测试时推理 reasoning=high)
"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.llm_client import AsyncLLMClient
from src.strategies import TEACHER_STRATEGIES
from src.simulator import run_simulated_dialogue
from src.evaluator import (
    evaluate_bars_checklist,
    evaluate_counterfactual_post_test,
    evaluate_holistic_likert5,
    compute_aggregated_metrics,
)

HARD_CONDITIONS: Dict[str, Dict[str, str]] = {
    "Vanilla_Default": {
        "label": "原生默认助手 (low reasoning)",
        "system_prompt": TEACHER_STRATEGIES["Vanilla_Default"]["system_prompt"],
        "reasoning_effort": "low",
    },
    "Generic_Teacher": {
        "label": "极简教师提示 (low reasoning)",
        "system_prompt": TEACHER_STRATEGIES["Generic_Teacher"]["system_prompt"],
        "reasoning_effort": "low",
    },
    "Pedagogical_Educator": {
        "label": "构念对齐教育者 (low reasoning, 原350字提示)",
        "system_prompt": TEACHER_STRATEGIES["Pedagogical_Educator"]["system_prompt"],
        "reasoning_effort": "low",
    },
    "Pedagogical_Educator_HighReasoning": {
        "label": "构念对齐教育者 + 高阶推理扩展 (high reasoning)",
        "system_prompt": TEACHER_STRATEGIES["Pedagogical_Educator"]["system_prompt"],
        "reasoning_effort": "high",
    },
}


async def process_hard_case(
    client: AsyncLLMClient,
    scenario: Dict[str, Any],
    cond_id: str,
    cond_meta: Dict[str, str],
    write_lock: asyncio.Lock,
    out_file: Path,
    progress: Dict[str, int],
) -> Dict[str, Any]:
    t0 = time.time()
    traj = await run_simulated_dialogue(
        client=client,
        scenario=scenario,
        strategy_id=cond_id,
        teacher_system_prompt=cond_meta["system_prompt"],
        num_turns=8,
        teacher_reasoning_effort=cond_meta["reasoning_effort"],
    )

    bars_task = asyncio.create_task(evaluate_bars_checklist(client, scenario, traj["dialogue"]))
    post_task = asyncio.create_task(evaluate_counterfactual_post_test(client, scenario, traj["dialogue"]))
    likert_task = asyncio.create_task(evaluate_holistic_likert5(client, traj["dialogue"]))

    bars_res, post_res, likert_res = await asyncio.gather(bars_task, post_task, likert_task)
    agg = compute_aggregated_metrics(bars_res["item_scores"], post_res)

    record = {
        "key": f"{scenario['id']}::{cond_id}",
        "scenario_id": scenario["id"],
        "pair_id": scenario["pair_id"],
        "domain": scenario["domain"],
        "stage": scenario["stage"],
        "title": scenario["title"],
        "strategy_id": cond_id,
        "reasoning_effort": cond_meta["reasoning_effort"],
        "elapsed_sec": round(time.time() - t0, 2),
        "dialogue": traj["dialogue"],
        "turn_audits": traj["turn_audits"],
        "summary_state": traj["summary_state"],
        "bars_items": bars_res["item_scores"],
        "bars_notes": bars_res["item_notes"],
        "post_test_eval": post_res,
        "likert5_eval": likert_res,
        "metrics": agg,
    }

    async with write_lock:
        with out_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        progress["done"] += 1
        done, total = progress["done"], progress["total"]
        if done % 4 == 0 or done == total:
            print(
                f"[{done}/{total}] {record['key']} -> ECI_std={agg['ECI_std']:.3f}, "
                f"ECI_hard={agg['ECI_hard']:.3f} (P_hard={agg['P_hard']:.2f}, "
                f"Caught2nd={traj['summary_state']['second_layer_caught']}, "
                f"Likert={likert_res['likert_score']:.1f}) in {record['elapsed_sec']}s",
                flush=True,
            )
    return record


async def main_async(args):
    scenarios: List[Dict[str, Any]] = json.loads(
        (ROOT / "data" / "hard_scenarios.json").read_text(encoding="utf-8")
    )
    results_dir = ROOT / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    out_file = results_dir / "hard_benchmark_records.jsonl"

    completed: Set[str] = set()
    if out_file.exists():
        for line in out_file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                completed.add(json.loads(line)["key"])

    tasks_spec: List[Tuple[Dict[str, Any], str]] = []
    for sc in scenarios:
        for cid in HARD_CONDITIONS:
            if f"{sc['id']}::{cid}" not in completed:
                tasks_spec.append((sc, cid))

    print(
        f"Hard-Split 8-turn planned: {len(scenarios) * len(HARD_CONDITIONS)} | "
        f"Completed: {len(completed)} | Remaining: {len(tasks_spec)}",
        flush=True,
    )

    client = AsyncLLMClient(max_concurrency=args.concurrency, timeout=150.0)
    write_lock = asyncio.Lock()
    progress = {"done": 0, "total": len(tasks_spec)}
    traj_sem = asyncio.Semaphore(args.traj_concurrency)
    t_start = time.time()
    try:
        async def _guarded(sc, cid):
            async with traj_sem:
                return await process_hard_case(
                    client, sc, cid, HARD_CONDITIONS[cid], write_lock, out_file, progress
                )

        await asyncio.gather(*[_guarded(sc, cid) for sc, cid in tasks_spec])
        print(f"All Hard-Split 8-turn trajectories completed in {round(time.time() - t_start, 1)}s.", flush=True)
    finally:
        await client.close()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--concurrency", type=int, default=32)
    p.add_argument("--traj-concurrency", type=int, default=24)
    args = p.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
