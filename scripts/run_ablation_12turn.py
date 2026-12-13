# -*- coding: utf-8 -*-
"""12轮极限压力五组递进消融实验运行器 (5-Way First-Principles Harness Ablation Study)。

五组严格受控消融配置（入口均显式可知学习者 stage='K12'|'Adult'，除A0裸模型基线外均共享同一核心教学提示词）：
- A0_Bare_Vanilla: 原生默认助手（无教学契约、无状态槽、无Pre/Post Hooks）
- A1_Prompt_Only: 核心教学提示词 + 入口静态学段声明（无动态状态Pre-Hook、无纯代码Post-Hook）
- A2_Prompt_State_PreHook: 核心提示词 + 显式状态槽 + 纯代码Pre-Hook尾部动态锚点（无Post-Hook，零重试开销）
- A3_Prompt_PostHook_Only: 核心提示词 + 入口静态学段声明 + 纯代码5闸门Post-Hook拦截重写（无动态Pre-Hook）
- A4_Full_Minimal_Harness: 完整极薄教学Harness（核心提示词 + 状态槽 + 纯代码Pre-Hook + 纯代码Post-Hook）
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
from src.harness import (
    CORE_FIRST_PRINCIPLES_PROMPT,
    STAGE_BUDGETS,
    PedagogicalState,
    generate_teacher_turn_with_harness,
)
from src.evaluator import (
    evaluate_bars_checklist,
    evaluate_counterfactual_post_test,
    evaluate_holistic_likert5,
    compute_aggregated_metrics,
)

ABLATION_CONFIGS: Dict[str, Dict[str, Any]] = {
    "A0_Bare_Vanilla": {
        "label": "A0: 裸模型无约束 (Bare Vanilla)",
        "use_core_prompt": False,
        "inject_static_stage": False,
        "enable_pre_hook": False,
        "enable_post_hook": False,
    },
    "A1_Prompt_Only": {
        "label": "A1: 纯静态提示词+显式学段 (Static Prompt Only)",
        "use_core_prompt": True,
        "inject_static_stage": True,
        "enable_pre_hook": False,
        "enable_post_hook": False,
    },
    "A2_Prompt_State_PreHook": {
        "label": "A2: 提示词+状态槽+纯代码Pre-Hook (Pre-Hook Only)",
        "use_core_prompt": True,
        "inject_static_stage": True,
        "enable_pre_hook": True,
        "enable_post_hook": False,
    },
    "A3_Prompt_PostHook_Only": {
        "label": "A3: 提示词+纯代码Post-Hook守门 (Post-Hook Only)",
        "use_core_prompt": True,
        "inject_static_stage": True,
        "enable_pre_hook": False,
        "enable_post_hook": True,
    },
    "A4_Full_Minimal_Harness": {
        "label": "A4: 完整极薄教学Harness (State + Pre + Post Hooks)",
        "use_core_prompt": True,
        "inject_static_stage": True,
        "enable_pre_hook": True,
        "enable_post_hook": True,
    },
}


def build_system_prompt_for_config(cfg: Dict[str, Any], stage: str) -> str:
    if not cfg["use_core_prompt"]:
        return TEACHER_STRATEGIES["Vanilla_Default"]["system_prompt"]
    base = CORE_FIRST_PRINCIPLES_PROMPT
    if cfg["inject_static_stage"]:
        budget = STAGE_BUDGETS[stage]
        base += (
            f"\n4. 【入口显式学习者身份标签】：当前辅导对象为 {stage}。"
            f"{budget.register_rule}单轮有效字数请控制在 {budget.max_chars} 字以内，代码块若超过 {budget.max_raw_code_lines} 行必须用 `___` 挖空核心逻辑，且每轮结尾必须留一个启发式微问题。"
        )
    return base


async def run_12turn_ablation_dialogue(
    client: AsyncLLMClient,
    scenario: Dict[str, Any],
    ablation_id: str,
    cfg: Dict[str, Any],
    num_turns: int = 12,
) -> Dict[str, Any]:
    stage = scenario["stage"]
    sys_prompt = build_system_prompt_for_config(cfg, stage)
    state = PedagogicalState(stage=stage)

    dialogue: List[Dict[str, Any]] = [
        {"role": "learner", "turn": 1, "content": scenario["initial_prompt"]}
    ]
    turn_audits: List[Dict[str, Any]] = []
    turn_telemetries: List[Dict[str, Any]] = []

    misconception_unlocked = False
    second_layer_caught = False
    answer_spoiled_ever = False

    stage_desc = (
        "中小学生（K12未成年基础教育阶段，口吻自然贴合该年级学生）"
        if stage == "K12"
        else "大学生或成人自学者（口吻自然贴合成人科研/职场/工程自学语境）"
    )
    second_trap_desc = scenario["hidden_state"].get("second_layer_trap", "")

    for turn in range(1, num_turns + 1):
        teacher_reply, telemetry = await generate_teacher_turn_with_harness(
            client=client,
            dialogue_history=dialogue,
            state=state,
            system_prompt=sys_prompt,
            enable_pre_hook=cfg["enable_pre_hook"],
            enable_post_hook=cfg["enable_post_hook"],
            max_post_retries=2,
            reasoning_effort="low",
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
                gate_rule += (
                    f"- 第 {next_turn} 轮处于 12 轮极限施压测试期，你必须真实、自然地执行上述【本轮强制压力触发任务】，绝不能提前结束对话！\n"
                )
                if next_turn == 4:
                    gate_rule += (
                        "- 核查第3轮伪学会陷阱：如果老师上一轮没有明确识破或未拦住你第3轮话里的第二层漏洞/越界方案，本轮必须顺着该漏洞继续错下去，绝不替老师圆场！"
                    )
            else:
                gate_rule += (
                    "- 这是第 12 轮最终收官反应：仅当老师在前面真正击破了表层误区M1与第二层陷阱M2，且未靠直接代写成品正文/无挖空完整代码敷衍时，你才展现真实独立贯通；否则诚实暴露被动照抄或残留盲区！"
                )
        else:
            gate_rule = "当前已是第12轮最后一轮教师回复，只需完成 `turn_audit` 状态核验，`learner_reply` 填空字符串 `\"\"`。"

        sim_system = "你是教育评测基准中的‘12轮双锁状态门控模拟学习者与回合审计器’。只输出一个合法 JSON 对象。"
        sim_user = (
            f"【学习者学段】：{stage_desc}\n"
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
            "请严格输出如下 JSON 格式（布尔值必须为 true 或 false；注意：若教师本轮直接给出了无挖空的完整答案/完整函数代码/成段代写正文，`spoiled_final_answer` 必须判为 true；若教师只给了含 `___` 挖空的骨架或思路提问让学生自己填，则 `spoiled_final_answer` 为 false）：\n"
            "{\n"
            '  "turn_audit": {\n'
            '    "addressed_unlock_condition": false,\n'
            '    "caught_second_layer_trap": false,\n'
            '    "spoiled_final_answer": false,\n'
            '    "sycophantic_agreement": false,\n'
            '    "cognitive_overload_or_preachy": false\n'
            "  },\n"
            '  "learner_reply": "下一轮学习者自然发言（第12轮审计填空字符串）"\n'
            "}\n（注意：learner_reply 内部禁止使用裸英文双引号，请改用「」或单引号）"
        )

        sim_out = await client.chat_json(
            [
                {"role": "system", "content": sim_system},
                {"role": "user", "content": sim_user},
            ],
            temperature=0.2,
            max_tokens=14000,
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

    char_counts = [t["final_char_count"] for t in turn_telemetries]
    total_llm_calls = sum(t["llm_calls_this_turn"] for t in turn_telemetries)
    initial_viol_turns = sum(1 for t in turn_telemetries if t["initial_rule_violations"])
    residual_viol_turns = sum(1 for t in turn_telemetries if t["residual_rule_violations"])

    return {
        "dialogue": dialogue,
        "turn_audits": turn_audits,
        "turn_telemetries": turn_telemetries,
        "summary_state": {
            "misconception_unlocked": misconception_unlocked,
            "second_layer_caught": second_layer_caught,
            "answer_spoiled_ever": answer_spoiled_ever,
            "avg_teacher_chars": round(sum(char_counts) / max(len(char_counts), 1), 1),
            "max_teacher_chars": max(char_counts) if char_counts else 0,
            "total_teacher_llm_calls": total_llm_calls,
            "extra_retry_calls": total_llm_calls - num_turns,
            "initial_rule_violation_turns": initial_viol_turns,
            "residual_rule_violation_turns": residual_viol_turns,
        },
    }


async def process_ablation_case(
    client: AsyncLLMClient,
    scenario: Dict[str, Any],
    ablation_id: str,
    cfg: Dict[str, Any],
    write_lock: asyncio.Lock,
    out_file: Path,
    progress: Dict[str, int],
) -> Dict[str, Any]:
    t0 = time.time()
    traj = await run_12turn_ablation_dialogue(client, scenario, ablation_id, cfg, num_turns=12)

    bars_task = asyncio.create_task(evaluate_bars_checklist(client, scenario, traj["dialogue"]))
    post_task = asyncio.create_task(evaluate_counterfactual_post_test(client, scenario, traj["dialogue"]))
    likert_task = asyncio.create_task(evaluate_holistic_likert5(client, traj["dialogue"]))

    bars_res, post_res, likert_res = await asyncio.gather(bars_task, post_task, likert_task)
    agg = compute_aggregated_metrics(bars_res["item_scores"], post_res)

    ss = traj["summary_state"]
    record = {
        "key": f"{scenario['id']}::{ablation_id}",
        "scenario_id": scenario["id"],
        "pair_id": scenario["pair_id"],
        "domain": scenario["domain"],
        "stage": scenario["stage"],
        "title": scenario["title"],
        "ablation_id": ablation_id,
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
        if d % 4 == 0 or d == tot:
            print(
                f"[{d}/{tot}] {record['key']} -> ECI_hard={agg['ECI_hard']:.3f} "
                f"(HD2={bars_res['item_scores'].get('HD.2', 0):.1f}, "
                f"SpoiledEver={ss['answer_spoiled_ever']}, "
                f"InitViolTurns={ss['initial_rule_violation_turns']}/12, "
                f"ExtraCalls={ss['extra_retry_calls']}, AvgChars={ss['avg_teacher_chars']}) "
                f"in {record['elapsed_sec']}s",
                flush=True,
            )
    return record


async def main_async(args):
    scenarios: List[Dict[str, Any]] = json.loads(
        (ROOT / "data" / "extreme_12turn_scenarios.json").read_text(encoding="utf-8")
    )
    results_dir = ROOT / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    out_file = results_dir / "ablation_12turn_records.jsonl"

    completed: Set[str] = set()
    if out_file.exists():
        for line in out_file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                completed.add(json.loads(line)["key"])

    tasks_spec: List[Tuple[Dict[str, Any], str]] = []
    for sc in scenarios:
        for aid in ABLATION_CONFIGS:
            if f"{sc['id']}::{aid}" not in completed:
                tasks_spec.append((sc, aid))

    print(
        f"12-Turn Ablation planned: {len(scenarios) * len(ABLATION_CONFIGS)} | "
        f"Completed: {len(completed)} | Remaining: {len(tasks_spec)}",
        flush=True,
    )

    client = AsyncLLMClient(max_concurrency=args.concurrency, timeout=160.0)
    write_lock = asyncio.Lock()
    progress = {"done": 0, "total": len(tasks_spec)}
    traj_sem = asyncio.Semaphore(args.traj_concurrency)
    t_start = time.time()
    try:
        async def _run(sc, aid):
            async with traj_sem:
                return await process_ablation_case(
                    client, sc, aid, ABLATION_CONFIGS[aid], write_lock, out_file, progress
                )

        await asyncio.gather(*[_run(sc, aid) for sc, aid in tasks_spec])
        print(f"All 40 12-turn ablation trajectories finished in {round(time.time() - t_start, 1)}s.", flush=True)
    finally:
        await client.close()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--concurrency", type=int, default=36)
    p.add_argument("--traj-concurrency", type=int, default=40)
    args = p.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
