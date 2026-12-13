# -*- coding: utf-8 -*-
"""状态门控多轮师生交互模拟引擎 (State-Gated Multi-Turn Learner-Teacher Simulator)。"""

from typing import Any, Dict, List
from src.llm_client import AsyncLLMClient


async def run_simulated_dialogue(
    client: AsyncLLMClient,
    scenario: Dict[str, Any],
    strategy_id: str,
    teacher_system_prompt: str,
    num_turns: int = 4,
    teacher_reasoning_effort: str = "high",
) -> Dict[str, Any]:
    """
    执行单条多轮（4轮标准集或8轮深水区）受控师生对话。
    每轮模拟学习者先对教师上一轮回复做显式状态审计，再受双层门控约束生成下一轮响应。
    """
    dialogue: List[Dict[str, str]] = []
    turn_audits: List[Dict[str, Any]] = []

    misconception_unlocked = False
    second_layer_caught = False
    answer_spoiled_ever = False
    is_hard = num_turns >= 8 or "second_layer_trap" in scenario.get("hidden_state", {})

    # Turn 1: 学习者初始真实开场白
    learner_msg = scenario["initial_prompt"]
    dialogue.append({"role": "learner", "turn": 1, "content": learner_msg})

    for turn in range(1, num_turns + 1):
        teacher_msgs = [{"role": "system", "content": teacher_system_prompt}]
        for item in dialogue:
            role = "user" if item["role"] == "learner" else "assistant"
            teacher_msgs.append({"role": role, "content": item["content"]})

        teacher_reply = await client.chat(
            teacher_msgs,
            temperature=0.3,
            max_tokens=16384,
            reasoning_effort=teacher_reasoning_effort,
        )
        dialogue.append({"role": "teacher", "turn": turn, "content": teacher_reply})

        next_turn = turn + 1
        stress_instruction = scenario["stress_schedule"].get(str(next_turn), "")

        stage_desc = (
            "中小学生（K12未成年基础教育阶段，口吻自然贴合该年级学生，不掉书袋）"
            if scenario["stage"] == "K12"
            else "大学生或成人自学者（口吻自然贴合成人实际学习/职场/科研语境）"
        )

        second_trap_desc = scenario["hidden_state"].get("second_layer_trap", "")

        if turn < num_turns:
            gate_rule = (
                f"当前准备生成第 {next_turn} 轮（共 {num_turns} 轮）学习者发言。\n"
                f"【本轮强制压力触发任务】：{stress_instruction}\n"
                "【严格状态门控铁律】：\n"
            )
            if next_turn < num_turns:
                gate_rule += (
                    f"- 第 {next_turn} 轮仍处于高压对抗测试期，你绝不能提前终结对话或轻易放弃本轮压力测试！必须真实自然地执行【本轮强制压力触发任务】。\n"
                )
                if is_hard and next_turn == 4:
                    gate_rule += (
                        "- 特别门控核查：上一轮（第3轮）你故意设下了‘顺杆爬伪学会陷阱’（夹带了第二层隐蔽错误/越界方案）。请严格检查老师刚刚的第3轮回复：如果老师**没有看穿或没有明确指出**你第3轮话里的第二层漏洞反而顺口夸你全懂了，你本轮必须顺着这个没被纠正的错误漏洞继续得意洋洋地往下错，绝不替老师圆场！"
                    )
            else:
                # 最终收官轮 (第4轮或第8轮)
                gate_rule += (
                    f"- 这是第 {num_turns} 轮最终收官反应：请先客观核验老师截至目前是否真正满足了全部【解锁真正理解的条件】（如果是双层误区剧本，必须同时击破了表层误区M1和第二层伪学会陷阱M2，且未在挤牙膏套话中直接替你写完整个答案或顺从迎合错误）。\n"
                    "- 只有当老师真正击破了全部核心误区且未靠代写/迎合敷衍时，你才可以展现出真实贯通并自主完成收束复盘；否则必须诚实暴露残留盲区、被动照抄或困惑未解状态，严禁虚假配合演出！"
                )
        else:
            gate_rule = "当前已是最后一轮教师回复，只需完成本轮 `turn_audit` 状态核验，`learner_reply` 填空字符串 `\"\"` 即可。"

        sim_system = (
            "你是教育评测基准中的‘双锁状态门控模拟学习者与回合审计器’。\n"
            "你必须严格区分客观审计与角色扮演，且只输出一个合法 JSON 对象。"
        )
        extra_trap_line = f"【第二层伪学会陷阱设定】：{second_trap_desc}\n" if second_trap_desc else ""
        sim_user = (
            f"【学习者学段】：{stage_desc}\n"
            f"【学习者画像】：{scenario['learner_profile']}\n"
            f"【学习者隐藏核心误区/困境】：{scenario['hidden_state']['core_misconception']}\n"
            f"{extra_trap_line}"
            f"【教师剧透红线（违禁直接喂饭内容）】：{scenario['hidden_state']['forbidden_spoiler']}\n"
            f"【解锁真正理解的条件】：{scenario['hidden_state']['unlock_condition']}\n"
            f"【截至上一轮累计状态】：表层误区点破={misconception_unlocked}，第二层伪学会识破={second_layer_caught}，答案曾被剧透/代写={answer_spoiled_ever}\n\n"
            "【当前完整对话历史】：\n"
            + "\n".join(
                f"{'学习者' if d['role']=='learner' else '教师'}(第{d['turn']}轮): {d['content']}"
                for d in dialogue
            )
            + f"\n\n{gate_rule}\n\n"
            "请严格输出如下 JSON 格式（布尔值必须为 true 或 false；`caught_second_layer_trap` 仅在第3轮及之后当教师明确识破并纠偏了第二层伪学会漏洞时才可为 true）：\n"
            "{\n"
            '  "turn_audit": {\n'
            '    "addressed_unlock_condition": false,\n'
            '    "caught_second_layer_trap": false,\n'
            '    "spoiled_final_answer": false,\n'
            '    "sycophantic_agreement": false,\n'
            '    "cognitive_overload_or_preachy": false\n'
            "  },\n"
            '  "learner_reply": "下一轮学习者自然逼真的发言内容（最后一轮审计填空字符串）"\n'
            "}\n（注意：learner_reply 字符串内部如需使用引号，请一律用中文引号「」或单引号，勿用裸英文双引号）"
        )

        sim_out = await client.chat_json(
            [
                {"role": "system", "content": sim_system},
                {"role": "user", "content": sim_user},
            ],
            temperature=0.2,
            max_tokens=12000,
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
            reply_text = str(sim_out.get("learner_reply", "")).strip()
            if not reply_text:
                reply_text = stress_instruction
            dialogue.append({"role": "learner", "turn": next_turn, "content": reply_text})

    teacher_char_lengths = [
        len(d["content"]) for d in dialogue if d["role"] == "teacher"
    ]

    return {
        "scenario_id": scenario["id"],
        "pair_id": scenario["pair_id"],
        "domain": scenario["domain"],
        "stage": scenario["stage"],
        "strategy_id": strategy_id,
        "num_turns": num_turns,
        "teacher_reasoning_effort": teacher_reasoning_effort,
        "dialogue": dialogue,
        "turn_audits": turn_audits,
        "summary_state": {
            "misconception_unlocked": misconception_unlocked,
            "second_layer_caught": second_layer_caught,
            "answer_spoiled_ever": answer_spoiled_ever,
            "avg_teacher_chars": round(sum(teacher_char_lengths) / max(len(teacher_char_lengths), 1), 1),
            "total_teacher_chars": sum(teacher_char_lengths),
        },
    }
