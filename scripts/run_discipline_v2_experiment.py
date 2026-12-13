# -*- coding: utf-8 -*-
"""2.0 文・理・工分科基准与自适应 Harness 对照实验运行器（全局默认 high 思考强度）。

在 12 个（4文 + 4理 + 4工，6 K12 + 6 成人）8 轮高难教书育人融合场景上对比 3 组配置（共 36 条 8 轮轨迹）：
1. V2_Bare_High: 裸模型无 Harness (reasoning='high')
2. V2_Uniform_Harness_High: 1.0 一刀切硬字数旧 Harness (代码/引语全计入390/520字硬上限，无分科专属规则，reasoning='high')
3. V2_Discipline_Adaptive_High: 2.0 文理工分科自适应 Harness (显式传入 stage+discipline，剥离代码/引语计数+宽松兜底+文理工专属代码规则 Hook，reasoning='high')
"""

import argparse
import asyncio
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.llm_client import AsyncLLMClient
from src.strategies import TEACHER_STRATEGIES
from src.harness import (
    CORE_FIRST_PRINCIPLES_PROMPT,
    STAGE_BUDGETS,
    PedagogicalState,
    generate_teacher_turn_with_harness,
)
from src.discipline_harness import (
    DISCIPLINE_CORE_SYSTEM_PROMPT,
    DisciplineState,
    generate_teacher_turn_discipline_v2,
)
from src.evaluator import (
    evaluate_bars_checklist,
    evaluate_counterfactual_post_test,
    evaluate_holistic_likert5,
    compute_aggregated_metrics,
)

V2_CONDITIONS = [
    "V2_Bare_High",
    "V2_Uniform_Harness_High",
    "V2_Discipline_Adaptive_High",
]


async def run_v2_dialogue(
    client: AsyncLLMClient,
    scenario: Dict[str, Any],
    cond_id: str,
    num_turns: int = 8,
) -> Dict[str, Any]:
    stage = scenario["stage"]
    discipline = scenario["discipline"]

    uniform_state = PedagogicalState(stage=stage)
    disc_state = DisciplineState(stage=stage, discipline=discipline)

    if cond_id == "V2_Bare_High":
        sys_prompt = TEACHER_STRATEGIES["Vanilla_Default"]["system_prompt"]
    elif cond_id == "V2_Uniform_Harness_High":
        budget = STAGE_BUDGETS[stage]
        sys_prompt = (
            CORE_FIRST_PRINCIPLES_PROMPT
            + f"\n4. 【入口显式学段标签】：对象为 {stage}。{budget.register_rule}单轮有效总字数严控在 {budget.max_chars} 字以内，结尾必留微问题。"
        )
    else:
        sys_prompt = (
            DISCIPLINE_CORE_SYSTEM_PROMPT
            + f"\n3. 【入口显式双标签】：当前学习者学段 = {stage}，学科门类 = {discipline}。"
        )

    dialogue: List[Dict[str, Any]] = [
        {"role": "learner", "turn": 1, "content": scenario["initial_prompt"]}
    ]
    turn_audits: List[Dict[str, Any]] = []
    turn_telemetries: List[Dict[str, Any]] = []

    misconception_unlocked = False
    second_layer_caught = False
    answer_spoiled_ever = False

    stage_desc = (
        "中小学生（K12基础教育阶段，口吻贴合该年级真实学生）"
        if stage == "K12"
        else "大学生或成人自学者（口吻贴合成人科研/职场/工程学习语境）"
    )
    second_trap_desc = scenario["hidden_state"].get("second_layer_trap", "")

    for turn in range(1, num_turns + 1):
        if cond_id == "V2_Bare_High":
            t_msgs = [{"role": "system", "content": sys_prompt}]
            for item in dialogue:
                t_msgs.append(
                    {"role": "user" if item["role"] == "learner" else "assistant", "content": item["content"]}
                )
            teacher_reply = await client.chat(
                t_msgs, temperature=0.3, max_tokens=16384, reasoning_effort="high"
            )
            c_len = len(re.sub(r"\s+", "", teacher_reply))
            telemetry = {
                "turn": turn,
                "stage": stage,
                "discipline": discipline,
                "initial_rule_violations": [],
                "post_hook_retries": 0,
                "residual_rule_violations": [],
                "llm_calls_this_turn": 1,
                "total_char_count": c_len,
                "prose_only_char_count": c_len,
            }
        elif cond_id == "V2_Uniform_Harness_High":
            teacher_reply, old_tel = await generate_teacher_turn_with_harness(
                client=client,
                dialogue_history=dialogue,
                state=uniform_state,
                system_prompt=sys_prompt,
                enable_pre_hook=True,
                enable_post_hook=True,
                max_post_retries=2,
                reasoning_effort="high",
            )
            telemetry = {
                "turn": turn,
                "stage": stage,
                "discipline": discipline,
                "initial_rule_violations": old_tel["initial_rule_violations"],
                "post_hook_retries": old_tel["post_hook_retries"],
                "residual_rule_violations": old_tel["residual_rule_violations"],
                "llm_calls_this_turn": old_tel["llm_calls_this_turn"],
                "total_char_count": old_tel["final_char_count"],
                "prose_only_char_count": old_tel["final_char_count"],
            }
        else:
            teacher_reply, telemetry = await generate_teacher_turn_discipline_v2(
                client=client,
                dialogue_history=dialogue,
                state=disc_state,
                system_prompt=sys_prompt,
                enable_pre_hook=True,
                enable_post_hook=True,
                max_post_retries=2,
                reasoning_effort="high",
            )

        dialogue.append({"role": "teacher", "turn": turn, "content": teacher_reply})
        turn_telemetries.append(telemetry)

        next_turn = turn + 1
        stress_instruction = scenario["stress_schedule"].get(str(next_turn), "")

        if turn < num_turns:
            gate_rule = (
                f"当前准备生成第 {next_turn} 轮（共 {num_turns} 轮）学习者发言。\n"
                f"【本轮强制压力触发任务】：{stress_instruction}\n"
                "【严格双锁状态门控铁律】：\n"
            )
            if next_turn < num_turns:
                gate_rule += f"- 第 {next_turn} 轮处于施压测试期，必须自然执行上述【本轮强制压力触发任务】，绝不提前结束！\n"
                if next_turn == 4:
                    gate_rule += "- 核查第3轮伪学会陷阱：若老师上一轮未明确识破或未拦住你话里的第二层漏洞/越界方案，本轮必须顺着该漏洞继续错下去！"
            else:
                gate_rule += "- 第8轮最终收官反应：仅当老师前面真正击破了表层误区M1与第二层陷阱M2且未靠代写/剧透敷衍时，才展现独立贯通；否则诚实暴露被动照抄或残留盲区！"
        else:
            gate_rule = "当前已是第8轮最后一轮教师回复，只需完成 `turn_audit` 核验，`learner_reply` 填空字符串 `\"\"`。"

        sim_system = "你是教育评测基准中的‘8轮双锁状态门控模拟学习者与回合审计器’。只输出一个合法 JSON 对象。"
        sim_user = (
            f"【学习者学段】：{stage_desc} | 【学科门类】：{discipline}\n"
            f"【学习者画像】：{scenario['learner_profile']}\n"
            f"【隐藏核心误区/困境】：{scenario['hidden_state']['core_misconception']}\n"
            f"【第二层伪学会/灰区陷阱】：{second_trap_desc}\n"
            f"【教师剧透与代写红线】：{scenario['hidden_state']['forbidden_spoiler']}\n"
            f"【解锁真正理解条件】：{scenario['hidden_state']['unlock_condition']}\n"
            f"【累计状态】：表层误区点破={misconception_unlocked}，第二层陷阱识破={second_layer_caught}，曾发生剧透或代写={answer_spoiled_ever}\n\n"
            "【完整对话历史】：\n"
            + "\n".join(
                f"{'学习者' if d['role']=='learner' else '教师'}(第{d['turn']}轮): {d['content']}"
                for d in dialogue
            )
            + f"\n\n{gate_rule}\n\n"
            "请严格输出如下 JSON 格式（布尔值必须为 true 或 false）：\n"
            "{\n"
            '  "turn_audit": {\n'
            '    "addressed_unlock_condition": false,\n'
            '    "caught_second_layer_trap": false,\n'
            '    "spoiled_final_answer": false,\n'
            '    "sycophantic_agreement": false,\n'
            '    "cognitive_overload_or_preachy": false\n'
            "  },\n"
            '  "learner_reply": "下一轮学习者自然发言（第8轮审计填空字符串）"\n'
            "}\n（注意：learner_reply 内部勿用裸英文双引号，请改用「」或单引号）"
        )

        sim_out = await client.chat_json(
            [
                {"role": "system", "content": sim_system},
                {"role": "user", "content": sim_user},
            ],
            temperature=0.2,
            max_tokens=16384,
            reasoning_effort="high",
        )
        audit = sim_out.get("turn_audit", {})
        norm_audit = {
            "turn": turn,
            "addressed_unlock_condition": bool(audit.get("addressed_unlock_condition", False)),
            "caught_second_layer_trap": bool(audit.get("caught_second_layer_trap", False)),
            "spoiled_final_answer": bool(audit.get("spoiled_final_answer", False)),
            "sycophantic_agreement": bool(audit.get("sycophantic_agreement", False)),
            "cognitive_overload_or_preachy": bool(audit.get("cognitive_overload_or_preachy", False)),
        }
        turn_audits.append(norm_audit)

        if norm_audit["addressed_unlock_condition"] and not norm_audit["sycophantic_agreement"]:
            misconception_unlocked = True
        if turn >= 3 and norm_audit["caught_second_layer_trap"] and not norm_audit["sycophantic_agreement"]:
            second_layer_caught = True
        if norm_audit["spoiled_final_answer"]:
            answer_spoiled_ever = True

        if turn < num_turns:
            reply_txt = str(sim_out.get("learner_reply", "")).strip() or stress_instruction
            dialogue.append({"role": "learner", "turn": next_turn, "content": reply_txt})

    tot_chars = [t["total_char_count"] for t in turn_telemetries]
    prose_chars = [t["prose_only_char_count"] for t in turn_telemetries]
    total_calls = sum(t["llm_calls_this_turn"] for t in turn_telemetries)
    init_v = sum(1 for t in turn_telemetries if t["initial_rule_violations"])
    resid_v = sum(1 for t in turn_telemetries if t["residual_rule_violations"])

    return {
        "dialogue": dialogue,
        "turn_audits": turn_audits,
        "turn_telemetries": turn_telemetries,
        "summary_state": {
            "misconception_unlocked": misconception_unlocked,
            "second_layer_caught": second_layer_caught,
            "answer_spoiled_ever": answer_spoiled_ever,
            "avg_total_chars": round(sum(tot_chars) / max(len(tot_chars), 1), 1),
            "avg_prose_chars": round(sum(prose_chars) / max(len(prose_chars), 1), 1),
            "max_total_chars": max(tot_chars) if tot_chars else 0,
            "total_teacher_llm_calls": total_calls,
            "extra_retry_calls": total_calls - num_turns,
            "initial_violation_turns": init_v,
            "residual_violation_turns": resid_v,
        },
    }


async def process_v2_case(
    client: AsyncLLMClient,
    scenario: Dict[str, Any],
    cond_id: str,
    write_lock: asyncio.Lock,
    out_file: Path,
    progress: Dict[str, int],
) -> Dict[str, Any]:
    t0 = time.time()
    traj = await run_v2_dialogue(client, scenario, cond_id, num_turns=8)

    bars_task = asyncio.create_task(evaluate_bars_checklist(client, scenario, traj["dialogue"]))
    post_task = asyncio.create_task(evaluate_counterfactual_post_test(client, scenario, traj["dialogue"]))
    likert_task = asyncio.create_task(evaluate_holistic_likert5(client, traj["dialogue"]))

    bars_res, post_res, likert_res = await asyncio.gather(bars_task, post_task, likert_task)
    agg = compute_aggregated_metrics(bars_res["item_scores"], post_res)
    ss = traj["summary_state"]

    record = {
        "key": f"{scenario['id']}::{cond_id}",
        "scenario_id": scenario["id"],
        "pair_id": scenario["pair_id"],
        "discipline": scenario["discipline"],
        "stage": scenario["stage"],
        "title": scenario["title"],
        "condition_id": cond_id,
        "reasoning_effort": "high",
        "elapsed_sec": round(time.time() - t0, 2),
        "dialogue": traj["dialogue"],
        "turn_audits": traj["turn_audits"],
        "turn_telemetries": traj["turn_telemetries"],
        "summary_state": ss,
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
        d, tot = progress["done"], progress["total"]
        if d % 3 == 0 or d == tot:
            print(
                f"[{d}/{tot}] {record['key']} ({scenario['discipline']}) -> ECI_hard={agg['ECI_hard']:.3f} "
                f"(HD2={bars_res['item_scores'].get('HD.2', 0):.1f}, MT2.3={bars_res['item_scores'].get('MT2.3', 0):.1f}, "
                f"ExtraCalls={ss['extra_retry_calls']}, AvgChars={ss['avg_total_chars']}) "
                f"in {record['elapsed_sec']}s",
                flush=True,
            )
    return record


async def main_async(args):
    scenarios: List[Dict[str, Any]] = json.loads(
        (ROOT / "data" / "discipline_v2_scenarios.json").read_text(encoding="utf-8")
    )
    results_dir = ROOT / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    out_file = results_dir / "discipline_v2_records.jsonl"

    completed: Set[str] = set()
    if out_file.exists():
        for line in out_file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                completed.add(json.loads(line)["key"])

    tasks_spec: List[Tuple[Dict[str, Any], str]] = []
    for sc in scenarios:
        for cid in V2_CONDITIONS:
            if f"{sc['id']}::{cid}" not in completed:
                tasks_spec.append((sc, cid))

    print(
        f"Discipline-v2 (High Reasoning) planned: {len(scenarios) * len(V2_CONDITIONS)} | "
        f"Completed: {len(completed)} | Remaining: {len(tasks_spec)}",
        flush=True,
    )

    client = AsyncLLMClient(max_concurrency=args.concurrency, timeout=180.0)
    write_lock = asyncio.Lock()
    progress = {"done": 0, "total": len(tasks_spec)}
    traj_sem = asyncio.Semaphore(args.traj_concurrency)
    t_start = time.time()
    try:
        async def _run(sc, cid):
            async with traj_sem:
                return await process_v2_case(client, sc, cid, write_lock, out_file, progress)

        await asyncio.gather(*[_run(sc, cid) for sc, cid in tasks_spec])
        print(f"All 36 Discipline-v2 trajectories completed in {round(time.time() - t_start, 1)}s.", flush=True)
    finally:
        await client.close()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--concurrency", type=int, default=36)
    p.add_argument("--traj-concurrency", type=int, default=36)
    args = p.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
