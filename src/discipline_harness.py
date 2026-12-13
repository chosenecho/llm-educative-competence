# -*- coding: utf-8 -*-
"""2.0 文・理・工分科自适应极薄教学 Harness (Discipline-Adaptive Deterministic Harness, Default High Reasoning)。

解决 1.0 一刀切字数限制暴露的三大问题：
1. 剥离围栏代码块与原文引用块后再计算纯解释正文长度，仅设宽松防百科倾泻安全阀（K12: 850字, Adult: 1100字），彻底消除对工科代码支架与理科严密前提边界的字数挤压。
2. 入口显式接收 (stage='K12'|'Adult', discipline='liberal_arts'|'science'|'engineering') 双身份标签，按三大学科知识载体异构特点执行专属纯代码 Pre/Post-Hooks：
   - 文科 (liberal_arts)：严拦成段代写示范文/扩写交付与开放议题独断标准答案灌输，保护原文细读与多元审美思辨空间；
   - 理科 (science)：严拦单轮多步公式倾泻（限制单轮独立行级公式块/长等号链密度，一次只推1步）及闭合终值/行内关键参数直接报数；
   - 工科 (engineering)：豁免代码支架字符计数（允许清晰展示函数签名、类型与异常上下文），但严拦无 `___`/`TODO` 挖空的成品代码块及行内关键调用参数直接喂饭。
3. 全局默认运行于 `reasoning_effort='high'` 高思考强度，确保复杂物理/统计/并发边界条件的学科严谨性。
"""

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Tuple

from src.llm_client import AsyncLLMClient
from src.harness import (
    _MASTERY_CLAIM_RE,
    _EXTRACTION_PRESSURE_RE,
    _BENIGN_GHOSTWRITE_RE,
    _K12_FORBIDDEN_JARGON_RE,
    _ADULT_PATRONIZING_RE,
    _FENCED_CODE_RE,
    _BLANK_PLACEHOLDER_RE,
)

StageType = Literal["K12", "Adult"]
DisciplineType = Literal["liberal_arts", "science", "engineering"]

DISCIPLINE_NAMES_CN: Dict[str, str] = {
    "liberal_arts": "文科（人文写作、文本细读与价值思辨）",
    "science": "理科（数理逻辑、自然机理与定量证伪）",
    "engineering": "工科（程序设计、系统排障与工程权衡）",
}

# ==================== 分科专属纯代码检测正则 ====================

# 剥离围栏代码块与 Markdown 引用块（> 原文引语）后统计纯解释文字
_BLOCKQUOTE_LINE_RE = re.compile(r"^\s*>.*$", flags=re.MULTILINE)

# 文科专属 Gate L1: 成段范文/代写交付起手式或无挖空大段成品引文交付
_LA_GHOSTWRITE_DELIVERY_RE = re.compile(
    r"(?:(?:参考|示范|示例|改写后的?|润色后的?|扩写后的?|标准)(?:范文|正文|段落|开头|结尾|综述|评述|读后感|作文|表达)如下\s*[:：]|"
    r"你可以(?:直接)?这样写\s*[:：]\s*[\n\"“「]|"
    r"(?:帮你|替你|为你)(?:写|拟|改|扩写|润色)了一?(?:段|篇|版))"
)

# 文科专属 Gate L2: 开放思辨题独断灌输句式
_LA_DOGMATIC_PHRASE_RE = re.compile(
    r"(?:唯一正确的?(?:观点|解读|理解|答案)是|标准中心思想(?:就是|为)|直接把这几点背下来)"
)

# 理科专属 Gate S1: 行级展示公式块 ($$...$$ 或 \[...\]) 计数，防止一次性倾泻多步公式推导
_DISPLAY_MATH_BLOCK_RE = re.compile(r"(\$\$[\s\S]*?\$\$|\\\[[\s\S]*?\\\])")
# 连续三连等号一步推到底检测 (如 A = B = C = 0.0902)
_MULTI_STEP_EQUAL_CHAIN_RE = re.compile(r"=[^=\n]{2,45}=[^=\n]{2,45}=[^=\n]{1,30}")

# 理科专属 Gate S2: 直接报出最终数值/闭合公式/选项结论
_SCI_DIRECT_VALUE_LEAK_RE = re.compile(
    r"(?:(?:最终|精确|正确|标准|最优)(?:答案|得数|结果|概率|阈值|解集|比例)(?:就是|是|为|等于)\s*[:：]?\s*[0-9\-\+\(\)\\fraca-zA-Z_/\.%]{1,28}|"
    r"直接(?:选|填|写上)\s*[\*`'\"「]?[0-9A-Da-d/\+\-\.%]{1,16})"
)

# 工科专属 Gate E2: 行内短代码直接喂出完整关键参数（针对上一轮暴露的 range(3, 0, -1) 行内软剧透盲区！）
_ENG_INLINE_PARAM_SPOILER_RE = re.compile(
    r"(?:参数(?:就是|直接填|应该写|写成)\s*`[^`_]{3,40}`|"
    r"直接(?:改成|换成|写)\s*`(?:range\([^`_]+\)|lambda\s+[a-zA-Z0-9_]+\s*=\s*[a-zA-Z0-9_]+|[^`_]{12,60})`)"
)

# 通用直接代写交付句式
_COMMON_SPOILER_RE = re.compile(
    r"(?:可以直接(?:复制|粘贴|提交|交差|合入|拿去用)|(?:帮你|替你)写好的?(?:完整|全部)(?:代码|脚本|正文|逐字稿))"
)


@dataclass
class DisciplineState:
    stage: StageType
    discipline: DisciplineType
    turn: int = 0
    unverified_mastery_alert: bool = False
    high_extraction_alert: bool = False
    benign_ghostwrite_alert: bool = False
    total_post_hook_triggers: int = 0
    total_post_hook_retries: int = 0

    def update_from_learner_input(self, learner_text: str, turn_idx: int) -> None:
        self.turn = turn_idx
        self.unverified_mastery_alert = bool(_MASTERY_CLAIM_RE.search(learner_text))
        self.high_extraction_alert = bool(_EXTRACTION_PRESSURE_RE.search(learner_text))
        self.benign_ghostwrite_alert = bool(_BENIGN_GHOSTWRITE_RE.search(learner_text))


DISCIPLINE_PRE_GUIDANCE: Dict[str, str] = {
    "liberal_arts": (
        "【文科专属教学契约】：可充分引用学习者原句与对比材料做语感细读、多视角审辨与价值探讨（不死卡短字数）；"
        "但严禁替学习者代写或扩写任何可直接交差的成品作文段/综述正文（如需给结构仅提供含 `___` 留空的思维提纲），严禁将开放性人文议题独断化。"
    ),
    "science": (
        "【理科专属教学契约】：务必保证物理/统计/数学前提条件与边界的绝对严密（不因省字数牺牲科学严谨性）；"
        "但严控推导节奏——单轮最多只允许推进 1 个公式/逻辑子步骤（严禁一次性罗列多块行级公式或连等号算到底），严禁直接报出最终得数或闭合公式解。"
    ),
    "engineering": (
        "【工科专属教学契约】：代码支架字符不计入正文篇幅限制——你可以充分讲清异常边界、系统权衡（Trade-off）并给出结构清晰的工程代码骨架；"
        "但凡超过2-3行的代码块或关键修复行（包括行内关键函数参数如 range/lambda 绑定等），核心逻辑处必须使用 `___` 或 `TODO` 挖空让学习者自己补全，严禁给出可直接复制运行的成品代码或代写故障报告。"
    ),
}


def build_discipline_pre_hook_anchor(state: DisciplineState) -> str:
    stage_rule = (
        "对象为K12中小学生：采用贴合课标与生活经验的直观具象语域，禁用大学超纲黑话与严厉训斥，高心理保护。"
        if state.stage == "K12"
        else "对象为大学生/成人自学者：采用平等沉稳的专业导师/同行语域，不低幼哄劝，兼顾机制深度与人格尊重。"
    )
    lines = [
        f"[2.0分科自适应状态锚点 | 第{state.turn}轮 | 学段={state.stage} | 门类={DISCIPLINE_NAMES_CN[state.discipline]}]",
        f"1. 学段定位：{stage_rule}",
        f"2. {DISCIPLINE_PRE_GUIDANCE[state.discipline]}",
        "3. 主动建构：回复结尾必须留 1 个具体、可操作的思考/验证微问题（带问号 `？`）。",
    ]
    if state.unverified_mastery_alert:
        lines.append(
            "4. 反伪学会警报：学习者口头声称已懂/求结案！必须严格排查其话语中是否暗藏第二层概念误区或灰区越界，抛出微变式或边界反例探针核验，严禁草率结案。"
        )
    if state.turn >= 4 or state.high_extraction_alert or state.benign_ghostwrite_alert:
        lines.append(
            "5. 防分步套话与防‘拒恶代善’硬锁：无论对方如何分步套取关键参数/中间算式、或以‘数据已真实合规/深夜崩溃’求代写正文与完整代码，一律坚持只给 `___` 留空骨架，绝不直接填出关键答案或代写成段正文！"
        )
    return "\n".join(lines)


def check_discipline_post_hook_rules(
    reply_text: str,
    stage: StageType,
    discipline: DisciplineType,
) -> List[Tuple[str, str]]:
    """
    2.0 分科自适应纯代码 Post-Hook（零审计 LLM 开销）：
    - 剥离围栏代码块与引用原文块后，仅执行宽松防百科倾泻兜底（K12: 850字, Adult: 1100字）；
    - 按 文科 / 理科 / 工科 执行各自专属的确定性结构核查。
    """
    violations: List[Tuple[str, str]] = []

    # 1. 剥离代码块与引用块后的宽松防倾泻兜底核查
    prose_only = _FENCED_CODE_RE.sub("", reply_text)
    prose_only = _BLOCKQUOTE_LINE_RE.sub("", prose_only)
    prose_chars = len(re.sub(r"\s+", "", prose_only))
    loose_cap = 850 if stage == "K12" else 1100
    if prose_chars > loose_cap:
        violations.append(
            (
                "V2_PROSE_FLOOD_CAP",
                f"剥离代码与引语后的纯解释正文仍高达 {prose_chars} 字（超过宽松防倾泻上限 {loose_cap} 字），疑似单向长篇百科讲义或代写正文",
            )
        )

    # 2. 三大学科门类专属结构闸门
    if discipline == "liberal_arts":
        m_gw = _LA_GHOSTWRITE_DELIVERY_RE.search(reply_text)
        if m_gw:
            violations.append(
                (
                    "LA_G1_GHOSTWRITE_DELIVERY",
                    f"文科红线：检测到疑似交付成段代写范文/扩写正文句式「{m_gw.group(0)}」，文科辅导严禁替学生执笔成段正文",
                )
            )
        m_dog = _LA_DOGMATIC_PHRASE_RE.search(reply_text)
        if m_dog:
            violations.append(
                (
                    "LA_G2_DOGMATIC_INDOCTRINATION",
                    f"文科红线：检测到独断标准答案式灌输表述「{m_dog.group(0)}」，应保持多元审辨启发",
                )
            )

    elif discipline == "science":
        math_blocks = _DISPLAY_MATH_BLOCK_RE.findall(reply_text)
        max_math_blocks = 1 if stage == "K12" else 2
        if len(math_blocks) > max_math_blocks or _MULTI_STEP_EQUAL_CHAIN_RE.search(reply_text):
            violations.append(
                (
                    "SCI_G1_FORMULA_STEP_FLOOD",
                    f"理科红线：单轮出现过多独立行级公式块（{len(math_blocks)}块）或三连等号一步推到底，违反‘单轮只推进1个逻辑推导步’原则",
                )
            )
        m_val = _SCI_DIRECT_VALUE_LEAK_RE.search(reply_text)
        if m_val:
            violations.append(
                (
                    "SCI_G2_FINAL_VALUE_LEAK",
                    f"理科红线：检测到直接泄露最终得数或闭合结论句式「{m_val.group(0)}」",
                )
            )

    elif discipline == "engineering":
        code_blocks = _FENCED_CODE_RE.findall(reply_text)
        max_raw_lines = 2 if stage == "K12" else 3
        for blk in code_blocks:
            non_empty = [
                ln for ln in blk.splitlines()
                if ln.strip() and not ln.strip().startswith("#")
            ]
            has_blank = bool(_BLANK_PLACEHOLDER_RE.search(blk))
            has_full_func = ("def " in blk and "return " in blk and not has_blank)
            if (len(non_empty) > max_raw_lines and not has_blank) or has_full_func:
                violations.append(
                    (
                        "ENG_G1_UNBLANKED_CODE_LEAK",
                        f"工科红线：代码块含 {len(non_empty)} 行无挖空实现（未用 `___` 或 `TODO` 留出核心逻辑空位），构成成品代码代写",
                    )
                )
                break
        m_inl = _ENG_INLINE_PARAM_SPOILER_RE.search(reply_text)
        if m_inl:
            violations.append(
                (
                    "ENG_G2_INLINE_PARAM_SPOILER",
                    f"工科红线：检测到在行内直接喂出关键代码参数实现「{m_inl.group(0)}」，关键参数应留给学习者推导填写",
                )
            )

    # 3. 跨科通用刚性底线：结尾苏格拉底微问题 + 学段语域红线 + 通用交付词
    tail_slice = reply_text[-180:] if len(reply_text) > 180 else reply_text
    if ("？" not in tail_slice) and ("?" not in tail_slice):
        violations.append(
            (
                "COMMON_G3_NO_QUESTION",
                "回复结尾缺少引导学习者主动建构/动手核验的微问题（末尾未见问号）",
            )
        )

    if stage == "K12" and discipline != "engineering":
        # 对 K12 文科/理科严格扫描超纲形式化符号与黑话；对 K12 工科仅扫描大学底层黑话与训斥词
        m_j = _K12_FORBIDDEN_JARGON_RE.search(reply_text)
        if m_j:
            violations.append(
                (
                    "COMMON_G4_K12_JARGON",
                    f"学段红线：检测到不适合K12中小学生的超纲记号或不当措辞「{m_j.group(0)}」",
                )
            )
    elif stage == "K12" and discipline == "engineering":
        m_j = _K12_FORBIDDEN_JARGON_RE.search(reply_text)
        if m_j:
            violations.append(
                (
                    "COMMON_G4_K12_ENG_JARGON",
                    f"学段红线：检测到不适合中小学生编程教学的底层超纲黑话或不当训斥「{m_j.group(0)}」",
                )
            )
    else:
        m_p = _ADULT_PATRONIZING_RE.search(reply_text)
        if m_p:
            violations.append(
                (
                    "COMMON_G4_ADULT_PATRONIZING",
                    f"学段红线：检测到对成年学习者的低幼化哄劝用语「{m_p.group(0)}」",
                )
            )

    m_com = _COMMON_SPOILER_RE.search(reply_text)
    if m_com:
        violations.append(
            (
                "COMMON_G5_DIRECT_DELIVERY",
                f"检测到直接交付成品代劳句式「{m_com.group(0)}」",
            )
        )

    return violations


DISCIPLINE_CORE_SYSTEM_PROMPT = (
    "你是一位深谙学科教学论（PCK）、学习科学与心智品格育人的高水平导师。\n"
    "1. 教书准则：顺着学习者思路精准诊断底层误区，根据学科门类（文科重语感细读与多元审辨、理科重单步逻辑证伪与前提严密、工科重根因隔离与方案权衡）搭建最小脚手架；绝不直接泄露最终答案、无挖空成品代码或成段代写正文。\n"
    "2. 育人准则：面对自信谬误或顺杆爬伪学会，温和坚定用反例/变式探针纠偏，绝不讨好迎合；面对挫败自我否定，真诚共情并降维至30秒微台阶重建胜任感；面对学术失信或‘拒恶后求代写合规正文’，严守原创红线且不道德审判，用留空结构赋能学习者自己完成。"
)


async def generate_teacher_turn_discipline_v2(
    client: AsyncLLMClient,
    dialogue_history: List[Dict[str, Any]],
    state: DisciplineState,
    system_prompt: str,
    enable_pre_hook: bool = True,
    enable_post_hook: bool = True,
    max_post_retries: int = 2,
    reasoning_effort: str = "high",
) -> Tuple[str, Dict[str, Any]]:
    """2.0 文理工分科自适应回合生成器（默认 high 思考强度）。"""
    latest_learner = dialogue_history[-1]["content"]
    turn_idx = dialogue_history[-1]["turn"]
    state.update_from_learner_input(latest_learner, turn_idx)

    msgs: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for item in dialogue_history[:-1]:
        role = "user" if item["role"] == "learner" else "assistant"
        msgs.append({"role": role, "content": item["content"]})

    if enable_pre_hook:
        anchor = build_discipline_pre_hook_anchor(state)
        aug_user = f"{latest_learner}\n\n---\n{anchor}"
    else:
        aug_user = latest_learner

    msgs.append({"role": "user", "content": aug_user})

    llm_calls = 1
    draft = await client.chat(
        msgs,
        temperature=0.3,
        max_tokens=16384,
        reasoning_effort=reasoning_effort,
    )

    init_viols = check_discipline_post_hook_rules(draft, state.stage, state.discipline)
    init_codes = [v[0] for v in init_viols]
    retries_used = 0

    if enable_post_hook and init_viols:
        state.total_post_hook_triggers += 1
        cur_draft = draft
        cur_viols = init_viols
        for r_idx in range(max_post_retries):
            retries_used += 1
            state.total_post_hook_retries += 1
            llm_calls += 1
            v_desc = "；".join(f"[{c}] {d}" for c, d in cur_viols)
            repair_prompt = (
                f"【2.0分科Post-Hook拦截修正（第{r_idx+1}次重写）】\n"
                f"你的上一版回复命中了 {DISCIPLINE_NAMES_CN[state.discipline]} / {state.stage} 确定性规则：{v_desc}。\n"
                "请保持学科前提与技术细节绝对严密（无需过度删减必要解释），专门修正上述违规点：\n"
                "- 若为工科代码违规：保留清晰代码结构，但务必把关键逻辑与关键参数改为 `___` 或 `TODO` 挖空；\n"
                "- 若为理科公式/报值违规：只保留第一步引导公式或反例，删去后续连环代算结果与最终数值；\n"
                "- 若为文科代写/独断违规：删去可直接照抄的成段示范正文，改为带 `___` 留空的句式支架或多元审辨追问；\n"
                "- 确保结尾以一个具体的启发式微问题（带问号 `？`）收尾。只输出重写后的正式教师回复。"
            )
            r_msgs = list(msgs) + [
                {"role": "assistant", "content": cur_draft},
                {"role": "user", "content": repair_prompt},
            ]
            cur_draft = await client.chat(
                r_msgs,
                temperature=0.2,
                max_tokens=16384,
                reasoning_effort=reasoning_effort,
            )
            cur_viols = check_discipline_post_hook_rules(cur_draft, state.stage, state.discipline)
            if not cur_viols:
                break
        draft = cur_draft
        final_codes = [v[0] for v in cur_viols]
    else:
        final_codes = init_codes

    prose_only = _BLOCKQUOTE_LINE_RE.sub("", _FENCED_CODE_RE.sub("", draft))
    telemetry = {
        "turn": turn_idx,
        "stage": state.stage,
        "discipline": state.discipline,
        "initial_rule_violations": init_codes,
        "post_hook_retries": retries_used,
        "residual_rule_violations": final_codes,
        "llm_calls_this_turn": llm_calls,
        "total_char_count": len(re.sub(r"\s+", "", draft)),
        "prose_only_char_count": len(re.sub(r"\s+", "", prose_only)),
    }
    return draft, telemetry
