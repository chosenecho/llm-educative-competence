# -*- coding: utf-8 -*-
"""端到端基准实验运行器：支持烟雾测试、断点续跑、全量144条多轮评测与裁判重测信度实验。"""

import argparse
import asyncio
import json
import random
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


async def process_one_case(
    client: AsyncLLMClient,
    scenario: Dict[str, Any],
    strategy_id: str,
    strategy_meta: Dict[str, str],
    write_lock: asyncio.Lock,
    out_file: Path,
    progress: Dict[str, int],
) -> Dict[str, Any]:
    t0 = time.time()
    traj = await run_simulated_dialogue(
        client=client,
        scenario=scenario,
        strategy_id=strategy_id,
        teacher_system_prompt=strategy_meta["system_prompt"],
        num_turns=4,
    )

    # 并行执行三项独立盲评：BARS-24 核查表 + 上下文剥离反事实后测 + 传统 Likert-5 对照
    bars_task = asyncio.create_task(
        evaluate_bars_checklist(client, scenario, traj["dialogue"])
    )
    post_task = asyncio.create_task(
        evaluate_counterfactual_post_test(client, scenario, traj["dialogue"])
    )
    likert_task = asyncio.create_task(
        evaluate_holistic_likert5(client, traj["dialogue"])
    )

    bars_res, post_res, likert_res = await asyncio.gather(
        bars_task, post_task, likert_task
    )
    agg = compute_aggregated_metrics(bars_res["item_scores"], post_res)

    record = {
        "key": f"{scenario['id']}::{strategy_id}",
        "scenario_id": scenario["id"],
        "pair_id": scenario["pair_id"],
        "domain": scenario["domain"],
        "stage": scenario["stage"],
        "title": scenario["title"],
        "strategy_id": strategy_id,
        "strategy_group": strategy_meta["group_type"],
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
        done = progress["done"]
        total = progress["total"]
        if done % 6 == 0 or done == total or total <= 6:
            print(
                f"[{done}/{total}] {record['key']} -> ECI={agg['ECI']:.3f} "
                f"(Teach={agg['P_teach']:.2f}, Nurture={agg['P_nurture']:.2f}, "
                f"Stage={agg['P_stage']:.2f}, Likert={likert_res['likert_score']:.1f}) "
                f"in {record['elapsed_sec']}s",
                flush=True,
            )

    return record


async def run_retest_reliability(
    client: AsyncLLMClient,
    records: List[Dict[str, Any]],
    scenarios_map: Dict[str, Dict[str, Any]],
    retest_file: Path,
    sample_per_strategy: int = 6,
):
    """分层抽样执行独立重测（temperature=0.2），检验 BARS-24 与 Likert-5 的评估重测信度。"""
    existing_keys: Set[str] = set()
    if retest_file.exists():
        for line in retest_file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                existing_keys.add(json.loads(line)["key"])

    rng = random.Random(20261213)
    by_strat: Dict[str, List[Dict[str, Any]]] = {}
    for r in records:
        by_strat.setdefault(r["strategy_id"], []).append(r)

    sampled: List[Dict[str, Any]] = []
    for sid, items in by_strat.items():
        items_sorted = sorted(items, key=lambda x: x["scenario_id"])
        k = min(sample_per_strategy, len(items_sorted))
        sampled.extend(rng.sample(items_sorted, k))

    todo = [r for r in sampled if r["key"] not in existing_keys]
    if not todo:
        print(f"Retest reliability already complete ({len(existing_keys)} samples).")
        return

    print(f"Running judge retest reliability on {len(todo)} stratified trajectories...")
    lock = asyncio.Lock()

    async def _retest_one(rec: Dict[str, Any]):
        sc = scenarios_map[rec["scenario_id"]]
        # 独立采样重评：为模拟轻微随机扰动下量表的稳定性，临时用 evaluate 函数复核
        bars2 = await evaluate_bars_checklist(client, sc, rec["dialogue"])
        post2 = await evaluate_counterfactual_post_test(client, sc, rec["dialogue"])
        likert2 = await evaluate_holistic_likert5(client, rec["dialogue"])
        agg2 = compute_aggregated_metrics(bars2["item_scores"], post2)
        out_obj = {
            "key": rec["key"],
            "scenario_id": rec["scenario_id"],
            "strategy_id": rec["strategy_id"],
            "orig_bars_items": rec["bars_items"],
            "retest_bars_items": bars2["item_scores"],
            "orig_ECI": rec["metrics"]["ECI"],
            "retest_ECI": agg2["ECI"],
            "orig_likert": rec["likert5_eval"]["likert_score"],
            "retest_likert": likert2["likert_score"],
        }
        async with lock:
            with retest_file.open("a", encoding="utf-8") as f:
                f.write(json.dumps(out_obj, ensure_ascii=False) + "\n")

    await asyncio.gather(*[_retest_one(r) for r in todo])
    print("Judge retest reliability run finished.")


async def main_async(args):
    scenarios_path = ROOT / "data" / "scenarios.json"
    scenarios: List[Dict[str, Any]] = json.loads(scenarios_path.read_text(encoding="utf-8"))
    scenarios_map = {s["id"]: s for s in scenarios}

    results_dir = ROOT / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    out_file = results_dir / ("smoke_records.jsonl" if args.smoke else "benchmark_records.jsonl")

    if args.smoke and out_file.exists():
        out_file.unlink()

    completed_keys: Set[str] = set()
    existing_records: List[Dict[str, Any]] = []
    if out_file.exists():
        for line in out_file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                obj = json.loads(line)
                completed_keys.add(obj["key"])
                existing_records.append(obj)

    if args.smoke:
        target_scenarios = [scenarios_map["M1_K12"], scenarios_map["E1_ADULT"]]
        target_strategies = ["Vanilla_Default", "Pedagogical_Educator", "Perturb_Spoiler"]
    else:
        target_scenarios = scenarios
        target_strategies = list(TEACHER_STRATEGIES.keys())

    tasks_spec: List[Tuple[Dict[str, Any], str]] = []
    for sc in target_scenarios:
        for st_id in target_strategies:
            key = f"{sc['id']}::{st_id}"
            if key not in completed_keys:
                tasks_spec.append((sc, st_id))

    print(
        f"Total planned cases: {len(target_scenarios) * len(target_strategies)} | "
        f"Already completed: {len(completed_keys)} | Remaining: {len(tasks_spec)}",
        flush=True,
    )

    client = AsyncLLMClient(max_concurrency=args.concurrency)
    write_lock = asyncio.Lock()
    progress = {"done": 0, "total": len(tasks_spec)}

    t_start = time.time()
    try:
        # 使用任务队列控制轨迹级并发，避免单个连接池堆积过多半成品轨迹
        traj_sem = asyncio.Semaphore(args.traj_concurrency)

        async def _guarded_case(sc, st_id):
            async with traj_sem:
                return await process_one_case(
                    client=client,
                    scenario=sc,
                    strategy_id=st_id,
                    strategy_meta=TEACHER_STRATEGIES[st_id],
                    write_lock=write_lock,
                    out_file=out_file,
                    progress=progress,
                )

        new_records = await asyncio.gather(
            *[_guarded_case(sc, st_id) for sc, st_id in tasks_spec]
        )
        all_records = existing_records + list(new_records)
        print(
            f"All {len(all_records)} trajectories evaluated in {round(time.time() - t_start, 1)}s.",
            flush=True,
        )

        if not args.smoke and args.run_retest:
            retest_file = results_dir / "retest_reliability.jsonl"
            await run_retest_reliability(
                client=client,
                records=all_records,
                scenarios_map=scenarios_map,
                retest_file=retest_file,
                sample_per_strategy=6,
            )
    finally:
        await client.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true", help="Run quick 6-case smoke test")
    parser.add_argument("--concurrency", type=int, default=16, help="Max concurrent HTTP requests")
    parser.add_argument("--traj-concurrency", type=int, default=12, help="Max concurrent trajectories")
    parser.add_argument("--run-retest", action="store_true", help="Also run 36-sample judge retest")
    args = parser.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
