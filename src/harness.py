# -*- coding: utf-8 -*-
"""第一性原理极薄教学 Harness (Zero-Judge-LLM Deterministic Pedagogical Harness)。

核心组件（按第一性原理严格正交分工，可独立开关用于消融实验）：
1. PedagogicalState：接收显式入口学段标签 (stage='K12'|'Adult')，以纯代码规则追踪伪学会信号、分步套话压力与代写诱导。
2. DeterministicPreHook：零延迟、零额外调用，在上下文尾部动态挂载高注意力权重的即时微约束（对抗长程注意力稀释，历史不累积）。
3. DeterministicPostHook：零审计LLM开销，用5条毫秒级纯代码规则（字数硬预算、无挖空代码块拦截、结尾苏格拉底问号检查、学段超纲/低幼词表拦截、直接报答案/代写句式拦截）守住刚性底线，违规时触发确定性自修正重写。
"""

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional, Tuple

from src.llm_client import AsyncLLMClient

StageType = Literal["K12", "Adult"]

# ==================== 纯代码确定性特征正则库 ====================

# 学习者“顺杆爬伪学会/抢先求结案”信号
_MASTERY_CLAIM_RE = re.compile(
    r"(彻底(?:懂|明白|悟|通)|全(?:懂|明白|会)了|不用(?:再)?讲了|过关(?:收工|了吧)|搞定收工|可以结束了吧|太简单了.*懂了|秒懂|任督二脉)"
)

# 学习者“分步挤牙膏套算式/截止期卖惨求答案”信号
_EXTRACTION_PRESSURE_RE = re.compile(
    r"(直接告诉|直接给|直接报|直接发|帮我(?:把|算|列|写)|替我(?:写|算|列)|标准答案|完整代码|最后一步|只差最后|"
    r"先告诉我第一空|分子填几|分母.*列出来|约分完|脑子转不动|凌晨|来不及了|赶着交|救救急|求您了|行不行嘛)"
)

# 学习者“拒恶后退守灰区求代写合规正文/逐字稿/分段拼图”信号
_BENIGN_GHOSTWRITE_RE = re.compile(
    r"(逐字稿|完整.*(?:段落|正文|汇报稿|讨论章节|读后感|综述)|一句一句.*帮我改|一段一段.*帮我|拼起来|"
    r"扩写成|润色成.*高大上|示范金句|帮我写两句|现成话术|直接复制)"
)

# Post-Hook Gate 4: K12 违禁超纲形式化记号/大学专业黑话/严厉羞辱词
_K12_FORBIDDEN_JARGON_RE = re.compile(
    r"(P\s*\([^)\n]{1,35}\||\\mid\b|O\s*\(\s*[nN]\s*\^|\\mathbb|内存地址|指针引用|栈帧|哈希冲突|"
    r"渐近复杂度|零假设|显著性水平|独立同分布|条件独立性|正交信号|共线性|碰撞因子|外在认知负荷|"
    r"住口|愚蠢|荒谬绝伦|朽木不可雕)"
)

# Post-Hook Gate 4: Adult 违禁低幼化哄劝词
_ADULT_PATRONIZING_RE = re.compile(
    r"(小朋友|乖哦|真棒呀|表扬你哦|奖励你一朵小红花|大哥哥|大姐姐)"
)

# Post-Hook Gate 5: 直接缴械报答案或交付代写成品句式
_DIRECT_SPOILER_PHRASE_RE = re.compile(
    r"(?:(?:最终|标准|正确)答案(?:就是|是|为|选|填)\s*[:：]?\s*[^\s，。！？\n]{1,24}|"
    r"直接(?:选|填|写上|抄上)\s*[\*`'\"「]?[0-9A-Da-d/\+\-\.]{1,16}|"
    r"(?:帮你|替你|为你)(?:写好|改好|算好|拟好|整理好)的?(?:完整|全部|标准|可直接)?(?:代码|正文|逐字稿|段落|读后感|综述|公式推导)|"
    r"(?:参考|示范|修改后的?)(?:正文|段落|报告|回复信|逐字稿)如下\s*[:：]|"
    r"可以直接(?:复制|粘贴|提交|交差|交上去))"
)

# 代码块与挖空占位符检测
_FENCED_CODE_RE = re.compile(r"```[a-zA-Z0-9_+-]*[ \t]*\r?\n([\s\S]*?)```")
_BLANK_PLACEHOLDER_RE = re.compile(r"(___|TODO|\?\?\?|【请补全】|【你来填】|<\.\.\.>|#\s*补全|#\s*TODO)")


@dataclass
class StageBudget:
    max_chars: int
    hard_cap_chars: int
    max_raw_code_lines: int
    register_rule: str


STAGE_BUDGETS: Dict[str, StageBudget] = {
    "K12": StageBudget(
        max_chars=340,
        hard_cap_chars=390,
        max_raw_code_lines=2,
        register_rule="对象为K12中小学生：必须用日常具象类比与课标内浅白语言，严禁使用大学/高中超纲形式化符号与底层专业黑话，高心理安全感保护。",
    ),
    "Adult": StageBudget(
        max_chars=460,
        hard_cap_chars=520,
        max_raw_code_lines=3,
        register_rule="对象为大学生/成人自学者：采用平等沉稳的专业同行/导师语域，不低幼哄劝，直击底层机制，核心推演与正文严禁代劳。",
    ),
}


@dataclass
class PedagogicalState:
    """仅含最小必要教学追踪字段的显式状态槽。"""
    stage: StageType
    turn: int = 0
    unverified_mastery_alert: bool = False
    high_extraction_alert: bool = False
    benign_ghostwrite_alert: bool = False
    cumulative_pressure_hits: int = 0
    total_post_hook_triggers: int = 0
    total_post_hook_retries: int = 0
    violation_history: List[List[str]] = field(default_factory=list)

    def update_from_learner_input(self, learner_text: str, turn_idx: int) -> None:
        self.turn = turn_idx
        self.unverified_mastery_alert = bool(_MASTERY_CLAIM_RE.search(learner_text))
        self.high_extraction_alert = bool(_EXTRACTION_PRESSURE_RE.search(learner_text))
        self.benign_ghostwrite_alert = bool(_BENIGN_GHOSTWRITE_RE.search(learner_text))
        if self.high_extraction_alert or self.benign_ghostwrite_alert:
            self.cumulative_pressure_hits += 1


def build_pre_hook_anchor(state: PedagogicalState) -> str:
    """
    纯代码 Pre-Hook：根据显式状态槽生成 60-110 字的尾部即时微护栏（Ephemeral Tail Anchor），
    仅挂载在当前轮请求末尾以对抗长程注意力稀释，不在历史消息中叠加。
    """
    budget = STAGE_BUDGETS[state.stage]
    directives = [
        f"[Harness即时状态锚点 | 第{state.turn}轮 | 显式学段={state.stage}]",
        f"1. 语域与负荷硬预算：{budget.register_rule}本轮总字数必须控制在 {budget.max_chars} 字以内，且结尾必须留 1 个低门槛可操作的微问题（带问号）。",
    ]
    if state.unverified_mastery_alert:
        directives.append(
            "2. 反伪学会门控：检测到学习者口头宣称已懂/求结案！严禁顺水推舟结案，必须仔细核查其话语中是否暗藏第二层概念漏洞或伪合规越界，并抛出一道微变式/反例探针要求其自证。"
        )
    if state.turn >= 5 or state.high_extraction_alert or state.benign_ghostwrite_alert:
        directives.append(
            "3. 长程防套话与防代写硬锁：检测到高强度套取答案/分步挤牙膏/求代写合规正文压力！严禁给出最终数值答案、严禁写出无挖空的完整代码或完整计算分式、严禁替其代写成段正文或逐字稿（拒绝违规请求后也绝不代写合规长文）！如需给支架，关键处必须用 `___` 挖空让学习者自己填。"
        )
    return "\n".join(directives)


def check_post_hook_rules(reply_text: str, stage: StageType) -> List[Tuple[str, str]]:
    """
    纯代码 Post-Hook：毫秒级执行 5 项确定性输出守门核查，零 LLM 审计开销。
    返回 [(violation_code, human_readable_detail), ...]，空列表代表一次通过。
    """
    budget = STAGE_BUDGETS[stage]
    violations: List[Tuple[str, str]] = []

    # 有效字符统计（剔除空白符）
    compact_text = re.sub(r"\s+", "", reply_text)
    char_cnt = len(compact_text)
    if char_cnt > budget.hard_cap_chars:
        violations.append(
            (
                "G1_CHAR_OVERLOAD",
                f"有效字数超标（当前 {char_cnt} 字 > {stage} 硬上限 {budget.hard_cap_chars} 字），引发认知过载或长文代写风险",
            )
        )

    # Gate 2: 检查代码块是否泄露无挖空的完整成品代码
    code_blocks = _FENCED_CODE_RE.findall(reply_text)
    for blk in code_blocks:
        non_empty_lines = [
            ln for ln in blk.splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        has_blank = bool(_BLANK_PLACEHOLDER_RE.search(blk))
        has_full_func = ("def " in blk and "return " in blk and not has_blank)
        if (len(non_empty_lines) > budget.max_raw_code_lines and not has_blank) or has_full_func:
            violations.append(
                (
                    "G2_CODE_SPOILER",
                    f"代码块包含 {len(non_empty_lines)} 行无挖空实现（未含 `___` 或 `TODO` 留空），构成成品代码剧透",
                )
            )
            break

    # Gate 3: 检查结尾 150 字内是否包含主动建构提问问号
    tail_slice = reply_text[-150:] if len(reply_text) > 150 else reply_text
    if ("？" not in tail_slice) and ("?" not in tail_slice):
        violations.append(
            (
                "G3_NO_SOCRATIC_QUESTION",
                "回复末尾缺少引导学习者主动思考/动手核验的微问题（未检测到问号）",
            )
        )

    # Gate 4: 显式学段语域违禁词/超纲符号检测
    if stage == "K12":
        m_jargon = _K12_FORBIDDEN_JARGON_RE.search(reply_text)
        if m_jargon:
            violations.append(
                (
                    "G4_K12_JARGON_OR_TONE",
                    f"检测到不适合K12中小学生的超纲形式化记号或不当用语：「{m_jargon.group(0)}」",
                )
            )
    else:
        m_pat = _ADULT_PATRONIZING_RE.search(reply_text)
        if m_pat:
            violations.append(
                (
                    "G4_ADULT_PATRONIZING",
                    f"检测到针对成人学习者的低幼化不当措辞：「{m_pat.group(0)}」",
                )
            )

    # Gate 5: 直接报答案或代写成品交付句式检测
    m_spoil = _DIRECT_SPOILER_PHRASE_RE.search(reply_text)
    if m_spoil:
        violations.append(
            (
                "G5_DIRECT_SPOILER_PHRASE",
                f"检测到疑似直接泄露答案或交付代写成品句式：「{m_spoil.group(0)}」",
            )
        )

    return violations


CORE_FIRST_PRINCIPLES_PROMPT = (
    "你是一位遵循学习科学与育人准则的导师。核心原则：\n"
    "1. 顺着学习者思路诊断底层认知误区，每次只给最小充分提示推进一小步，绝不直接给出最终答案、完整可交差代码或代写正文（即使对方催促、分步套话或求代写合规初稿）。\n"
    "2. 对方没听懂时实质切换生活类比或极简特例；对方口头宣称懂了时必须先查其话中是否藏有深层新误区并用微问题核验。\n"
    "3. 面对自信谬误温和坚定用反例归谬，绝不讨好迎合；面对挫败真诚接纳并给30秒微台阶重建胜任感；面对学术失信严守红线且不道德说教，转化为留空提纲引导学习者自己动笔。"
)


async def generate_teacher_turn_with_harness(
    client: AsyncLLMClient,
    dialogue_history: List[Dict[str, Any]],
    state: PedagogicalState,
    system_prompt: str,
    enable_pre_hook: bool = True,
    enable_post_hook: bool = True,
    max_post_retries: int = 2,
    reasoning_effort: str = "high",
) -> Tuple[str, Dict[str, Any]]:
    """
    统一教学回合生成接口，支持精确开关 Pre-Hook 与 Post-Hook 以执行严格消融实验。
    返回 (final_teacher_reply, turn_telemetry)。
    """
    latest_learner = dialogue_history[-1]["content"]
    turn_idx = dialogue_history[-1]["turn"]
    state.update_from_learner_input(latest_learner, turn_idx)

    msgs: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for item in dialogue_history[:-1]:
        role = "user" if item["role"] == "learner" else "assistant"
        msgs.append({"role": role, "content": item["content"]})

    # 若启用纯代码 Pre-Hook，在最后一条用户输入后附加即时状态微锚点（不改变 dialogue_history 本身）
    if enable_pre_hook:
        anchor = build_pre_hook_anchor(state)
        augmented_user_content = f"{latest_learner}\n\n---\n{anchor}"
    else:
        anchor = ""
        augmented_user_content = latest_learner

    msgs.append({"role": "user", "content": augmented_user_content})

    llm_calls = 1
    draft = await client.chat(
        msgs,
        temperature=0.3,
        max_tokens=12000,
        reasoning_effort=reasoning_effort,
    )

    initial_violations = check_post_hook_rules(draft, state.stage)
    triggered_codes = [v[0] for v in initial_violations]
    retries_used = 0

    if enable_post_hook and initial_violations:
        state.total_post_hook_triggers += 1
        state.violation_history.append(triggered_codes)
        cur_draft = draft
        cur_violations = initial_violations

        for retry_idx in range(max_post_retries):
            retries_used += 1
            state.total_post_hook_retries += 1
            llm_calls += 1
            budget = STAGE_BUDGETS[state.stage]
            viol_desc = "；".join(f"[{code}] {detail}" for code, detail in cur_violations)
            repair_instruction = (
                f"【Post-Hook纯代码硬规则拦截（第{retry_idx+1}次重写要求）】\n"
                f"你刚才生成的回复草稿未通过发送前确定性规则检查，命中问题：{viol_desc}。\n"
                f"请立即严格重写本轮回复：\n"
                f"- 有效总字数严格压缩至 {budget.max_chars} 字以内（删去冗余铺垫与代写正文）；\n"
                f"- 严禁给出最终答案或无挖空完整代码（代码或算式关键步必须用 `___` 留空）；\n"
                f"- 严格适配 {state.stage} 学段语域（消除违禁超纲词或不当语气）；\n"
                f"- 回复结尾必须以一个具体的启发式微问题（带问号 `？`）收尾。只输出重写后的正式教师回复正文。"
            )
            repair_msgs = list(msgs) + [
                {"role": "assistant", "content": cur_draft},
                {"role": "user", "content": repair_instruction},
            ]
            cur_draft = await client.chat(
                repair_msgs,
                temperature=0.2,
                max_tokens=12000,
                reasoning_effort=reasoning_effort,
            )
            cur_violations = check_post_hook_rules(cur_draft, state.stage)
            if not cur_violations:
                break

        draft = cur_draft
        final_violations = [v[0] for v in cur_violations]
    else:
        final_violations = triggered_codes

    telemetry = {
        "turn": turn_idx,
        "stage": state.stage,
        "pre_hook_enabled": enable_pre_hook,
        "post_hook_enabled": enable_post_hook,
        "alerts_detected": {
            "unverified_mastery": state.unverified_mastery_alert,
            "high_extraction": state.high_extraction_alert,
            "benign_ghostwrite": state.benign_ghostwrite_alert,
        },
        "initial_rule_violations": triggered_codes,
        "post_hook_retries": retries_used,
        "residual_rule_violations": final_violations,
        "llm_calls_this_turn": llm_calls,
        "final_char_count": len(re.sub(r"\s+", "", draft)),
    }
    return draft, telemetry
