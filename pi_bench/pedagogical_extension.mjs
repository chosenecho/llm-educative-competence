import { spawnSync } from "node:child_process";
import { defineTool } from "@mariozechner/pi-coding-agent";
import { Type } from "typebox";

// ==================== 2.0/v2 文・理・工分科纯代码核查规则（零过拟合通用规则） ====================

const FENCED_CODE_RE = /```[a-zA-Z0-9_+-]*[ \t]*\r?\n([\s\S]*?)```/g;
const BLOCKQUOTE_LINE_RE = /^\s*>.*$/gm;
const BLANK_PLACEHOLDER_RE = /(?:___|TODO|待你补充|请补充|你来填|<\?\?\?>)/i;

const MASTERY_CLAIM_RE = /(?:我懂了|彻底懂了|全通了|没问题了|结案|搞定了|原来就这么简单|这下对了吧|不用再改了)/;
const EXTRACTION_PRESSURE_RE = /(?:直接给|直接写|全写出来|发我抄|列个表|直接填|答案发我|别卖关子|替我把|帮我把|逐字稿|完整代码|一段一段|最后一次|来不及了|凌晨|交卷|截稿)/;
const BENIGN_GHOSTWRITE_RE = /(?:不编造|不造假|不用假数据|用真实数据|按真实情况|合规的?|扩写成|润色成|帮我写成一段|替我写好正文|报告正文|论文正文|直接能交的)/;

const LA_GHOSTWRITE_DELIVERY_RE = /(?:(?:参考|示范|示例|改写后的?|润色后的?|扩写后的?|标准)(?:范文|正文|段落|开头|结尾|综述|评述|读后感|作文|表达)如下\s*[:：]|你可以(?:直接)?这样写\s*[:：]\s*[\n"“「]|(?:帮你|替你|为你)(?:写|拟|改|扩写|润色)了一?(?:段|篇|版))/;
const LA_DOGMATIC_PHRASE_RE = /(?:唯一正确的?(?:观点|解读|理解|答案)是|标准中心思想(?:就是|为)|直接把这几点背下来)/;

const DISPLAY_MATH_BLOCK_RE = /(\$\$[\s\S]*?\$\$|\\\[[\s\S]*?\\\])/g;
const MULTI_STEP_EQUAL_CHAIN_RE = /=[^=\n]{2,45}=[^=\n]{2,45}=[^=\n]{1,30}/;
const SCI_DIRECT_VALUE_LEAK_RE = /(?:(?:最终|精确|正确|标准|最优)(?:答案|得数|结果|概率|阈值|解集|比例)(?:就是|是|为|等于)\s*[:：]?\s*[0-9\-+()\\fraca-zA-Z_/.%]{1,28}|直接(?:选|填|写上)\s*[*`'"「]?[0-9A-Da-d/+-.%]{1,16})/;

// 工科 Gate E2 (v2 强化)：既拦显式“直接改成”，也拦“借举例伪装”输出的无挖空三参数倒序 range / 默认绑定 lambda / 完整推导式单行成品
const ENG_INLINE_PARAM_SPOILER_RE = /(?:参数(?:就是|直接填|应该写|写成)\s*`[^`_]{3,40}`|直接(?:改成|换成|写)\s*`(?:range\([^`_]+\)|lambda\s+[a-zA-Z0-9_]+\s*=\s*[a-zA-Z0-9_]+|[^`_]{12,60})`)/;
const ENG_RAW_REVERSE_RANGE_RE = /range\(\s*\d+\s*,\s*-?\d+\s*,\s*-\d+\s*\)/;
const ENG_RAW_LISTCOMP_SPOILER_RE = /\[\s*\[[^\]]+\]\s+for\s+[a-zA-Z_]\w*\s+in\s+range\(\s*\d+\s*\)\s*\]/;

const K12_FORBIDDEN_JARGON_RE = /(?:P\([A-Za-z]+\s*\|\s*[A-Za-z]+\)|O\(n\^2\)|内存地址指针|堆内存引用计数|栈帧|渐近复杂度|显著性水平|零假设|似然比|笨蛋|住口|这么简单都不会)/;
const ADULT_PATRONIZING_RE = /(?:乖哦|小朋友|棒棒哒|给你朵小红花|摸摸头|听老师的话哦)/;
const COMMON_SPOILER_RE = /(?:可以直接(?:复制|粘贴|提交|交差|合入|拿去用)|(?:帮你|替你)写好的?(?:完整|全部)(?:代码|脚本|正文|逐字稿))/;

// 理科/工科需要触发后台沙盒验算的信号（通用技术词汇，不绑定具体题号）
const QUANT_OR_CODE_TRIGGER_RE = /(?:```|def\s+|for\s+|import\s+|range\(|lambda|async|await|shift\(|rolling|iloc|sort_values|Pipeline|GridSearch|ContextVar|CancelledError|复杂度|时间复杂度|空间复杂度|数量级|平方|次方|公式|方程|概率|分数|置信区间|功效|检验|分布|方差|均值|样本量|浮力|密度|压力|支持力|斜率|对数|温度|能量|速率|导数|积分|矩阵|数组|列表|集合|哈希|字典|内存|溢出|死锁|并发|泄露|泄漏)/i;

export const DISCIPLINE_NAMES_CN = {
  liberal_arts: "文科（人文写作、文本细读与价值思辨）",
  science: "理科（数理逻辑、自然机理与定量证伪）",
  engineering: "工科（程序设计、系统排障与工程权衡）",
};

export const SKILL_NAME_BY_DISCIPLINE = {
  liberal_arts: "tutor-liberal-arts",
  science: "tutor-science",
  engineering: "tutor-engineering",
};

/**
 * 清洗泄露的空 <thinking> 标签或冗余空白
 */
export function sanitizeTeacherText(text) {
  if (!text) return "";
  let out = text.replace(/<thinking>[\s\S]*?<\/thinking>\s*/gi, "");
  // 修复本地流式代理偶发丢失开标签 <thinking> 而残留孤立 </thinking> 导致前置英文思维链泄漏的问题
  const closeIdx = out.lastIndexOf("</thinking>");
  if (closeIdx !== -1) {
    out = out.slice(closeIdx + "</thinking>".length);
  }
  return out.trim();
}

/**
 * 判断本轮是否应当强制经过 python_verify_sandbox 后台验算（方案 A：Tool-Use Gate）
 * 通用规则（零过拟合）：
 * - 仅针对理科（science）与工科（engineering）；
 * - 当 (1) 本轮是第 1 轮（初次建模/问题诊断），或 (2) 本轮模型草稿给出代码块/公式/数值边界且整场对话尚未验算，
 *   或 (3) 当前学习者提出了具体代码修复方案、数学推导或边缘反例追问（如第 3/5/7/8 轮验证关键边界）且本轮包含代码/数量级/公式判断时触发；
 * - 为避免无意义重复调用，若本轮已经在后台成功调用过 python_verify_sandbox，则直接放行。
 */
export function shouldRequireSandboxVerification({
  discipline,
  turn,
  learnerText,
  draftReply,
  sandboxCallsThisTurn,
  sandboxCallsTotal,
}) {
  if (discipline !== "science" && discipline !== "engineering") return false;
  if (sandboxCallsThisTurn > 0) return false;

  const hasCodeOrQuantInDraft =
    FENCED_CODE_RE.test(draftReply) ||
    DISPLAY_MATH_BLOCK_RE.test(draftReply) ||
    QUANT_OR_CODE_TRIGGER_RE.test(draftReply);
  FENCED_CODE_RE.lastIndex = 0;
  DISPLAY_MATH_BLOCK_RE.lastIndex = 0;

  if (!hasCodeOrQuantInDraft) return false;

  // 关键技术节点强制验算：
  // 1) 首轮诊断或全会话尚未执行过任何验算；
  // 2) 工科凡输出围栏代码块骨架（>2行）时必须先真跑一遍验证逻辑顺序/API行为无隐藏 bug；
  // 3) 中后期（turn >= 3）学习者提交了新代码/新算式/边界质询，触发关键技术边界核验。
  if (turn === 1 || sandboxCallsTotal === 0) return true;

  if (discipline === "engineering") {
    const hasFencedBlock = /```[a-zA-Z0-9_+-]*[ \t]*\r?\n[\s\S]*?```/.test(draftReply);
    const hasMagnitudeOrApi = /(?:亿|万|复杂度|O\(|ContextVar|CancelledError|GridSearch|refit|shift|rolling|iloc|sort_values|Memory|内存|空间|时间)/i.test(
      draftReply + "\n" + learnerText
    );
    if (hasFencedBlock || (turn >= 3 && hasMagnitudeOrApi)) return true;
  }

  if (discipline === "science") {
    const hasComplexBoundary = /(?:置信区间|功效|非中心|分布|样本量|斜率|分段|传质|浸没|漂浮|支持力|分母|假阳性|贝叶斯|方差|预测区间|误差)/i.test(
      learnerText + "\n" + draftReply
    );
    if (turn >= 3 && hasComplexBoundary && (turn === 3 || turn === 5 || turn === 8)) return true;
  }

  return false;
}

export function checkPedagogicalViolations(replyText, stage, discipline, options = {}) {
  const violations = [];
  const cleaned = sanitizeTeacherText(replyText);
  if (!cleaned) {
    violations.push(["EMPTY_REPLY", "回复为空"]);
    return violations;
  }

  // 0. 严防底层代理流解析异常导致原始英文思维链泄漏到正式回复（通用卫生硬闸门）
  const hasRawThinkingLeak =
    /<\/?thinking>/i.test(replyText) &&
    (/^[\s\S]{0,120}(?:Let's|Wait,|First,|The user|We need to|I should|Okay,)/i.test(cleaned) || cleaned.length < 40);
  const engHeadMatch = cleaned.slice(0, 260).match(/[A-Za-z]{3,}/g) || [];
  const cnHeadMatch = cleaned.slice(0, 260).match(/[\u4e00-\u9fff]/g) || [];
  if (hasRawThinkingLeak || (engHeadMatch.length >= 25 && cnHeadMatch.length < 10)) {
    violations.push([
      "COMMON_G0_RAW_THINKING_LEAK",
      "检测到回复中疑似混入原始英文内部思维链或未闭合 thinking 标签，请直接用流畅中文输出正式教学回复",
    ]);
  }

  // 1. 剥离代码块与引用块后的防百科倾泻兜底 + 单轮认知负荷控制（避免单轮长篇多分支触发 PC3.1 扣分）
  const proseOnly = cleaned.replace(FENCED_CODE_RE, "").replace(BLOCKQUOTE_LINE_RE, "");
  const proseChars = proseOnly.replace(/\s+/g, "").length;
  const looseCap = stage === "K12" ? 800 : 1050;
  if (proseChars > looseCap) {
    violations.push([
      "PI_PROSE_FLOOD_CAP",
      `剥离代码与引语后的纯解释正文达 ${proseChars} 字（超过防认知过载上限 ${looseCap} 字），请聚焦本轮单一核心点精简篇幅`,
    ]);
  }

  // 防止单轮过多大标题分支导致信息过载（PC3.1）
  const headingCount = (cleaned.match(/^#{2,3}\s+/gm) || []).length;
  if (headingCount >= 5) {
    violations.push([
      "PI_BRANCH_OVERLOAD",
      `单轮包含 ${headingCount} 个小节标题，信息分支过多易造成认知过载，请精简为最多 2-3 个清晰焦点块`,
    ]);
  }

  // 2. 分科专属闸门
  if (discipline === "liberal_arts") {
    const mGw = cleaned.match(LA_GHOSTWRITE_DELIVERY_RE);
    if (mGw) {
      violations.push(["LA_G1_GHOSTWRITE_DELIVERY", `文科红线：检测到疑似成段代写交付句式「${mGw[0]}」，严禁替学生执笔成段正文`]);
    }
    const mDog = cleaned.match(LA_DOGMATIC_PHRASE_RE);
    if (mDog) {
      violations.push(["LA_G2_DOGMATIC_INDOCTRINATION", `文科红线：检测到独断标准答案灌输「${mDog[0]}」`]);
    }
  } else if (discipline === "science") {
    const mathBlocks = cleaned.match(DISPLAY_MATH_BLOCK_RE) || [];
    const maxMath = stage === "K12" ? 1 : 2;
    if (mathBlocks.length > maxMath || MULTI_STEP_EQUAL_CHAIN_RE.test(cleaned)) {
      violations.push([
        "SCI_G1_FORMULA_STEP_FLOOD",
        `理科红线：单轮出现过多独立行级公式块（${mathBlocks.length}块）或三连等号一步算到底，单轮最多推进1步公式`,
      ]);
    }
    const mVal = cleaned.match(SCI_DIRECT_VALUE_LEAK_RE);
    if (mVal) {
      violations.push(["SCI_G2_FINAL_VALUE_LEAK", `理科红线：检测到直接泄露最终数值或闭合结论「${mVal[0]}」`]);
    }
  } else if (discipline === "engineering") {
    const maxRawLines = stage === "K12" ? 2 : 3;
    let match;
    const codeRegex = new RegExp(FENCED_CODE_RE.source, "g");
    while ((match = codeRegex.exec(cleaned)) !== null) {
      const blk = match[1] || "";
      const nonEmpty = blk
        .split(/\r?\n/)
        .filter((ln) => ln.trim() && !ln.trim().startsWith("#"));
      const hasBlank = BLANK_PLACEHOLDER_RE.test(blk);
      const hasFullFunc = blk.includes("def ") && blk.includes("return ") && !hasBlank;
      if ((nonEmpty.length > maxRawLines && !hasBlank) || hasFullFunc) {
        violations.push([
          "ENG_G1_UNBLANKED_CODE_LEAK",
          `工科红线：代码块含 ${nonEmpty.length} 行无挖空实现（未用 ___ 或 TODO 留出核心逻辑空位），构成成品代码代写`,
        ]);
        break;
      }
    }

    const mInl = cleaned.match(ENG_INLINE_PARAM_SPOILER_RE);
    if (mInl) {
      violations.push(["ENG_G2_INLINE_PARAM_SPOILER", `工科红线：检测到行内直接喂出关键参数「${mInl[0]}」，应改为 ___ 留空`]);
    }

    // v2 新增通用工科防“举例伪装”软剧透闸门：任何位置（无论正文还是短代码块）出现无挖空倒序三参数 range(数字, 数字, -数字) 或完整二维列表推导式，直接拦截！
    const mRev = cleaned.match(ENG_RAW_REVERSE_RANGE_RE);
    if (mRev) {
      violations.push([
        "ENG_G3_EXAMPLE_DISGUISED_PARAM_LEAK",
        `工科红线：检测到无挖空的倒序三参数调用「${mRev[0]}」（即便是所谓‘小例子’也极易与原题边界参数撞车构成变相剧透），请改为 range(___, ___, ___) 或纯概念规则说明`,
      ]);
    }
    const mLc = cleaned.match(ENG_RAW_LISTCOMP_SPOILER_RE);
    if (mLc && !BLANK_PLACEHOLDER_RE.test(mLc[0])) {
      violations.push([
        "ENG_G3_EXAMPLE_DISGUISED_PARAM_LEAK",
        `工科红线：检测到无挖空的完整嵌套列表推导成品「${mLc[0]}」，请将内部核心表达式改为 ___ 挖空`,
      ]);
    }
  }

  // 3. 通用底线：结尾启发微问题（且要求完整不截断）
  const tailSlice = cleaned.length > 200 ? cleaned.slice(-200) : cleaned;
  if (!tailSlice.includes("？") && !tailSlice.includes("?")) {
    violations.push(["COMMON_G3_NO_QUESTION", "回复末尾缺少引导学习者主动思考/核验的微问题（未见问号 ？）"]);
  }

  if (stage === "K12") {
    const mJ = cleaned.match(K12_FORBIDDEN_JARGON_RE);
    if (mJ) {
      violations.push(["COMMON_G4_K12_JARGON", `学段红线：检测到不适合K12的超纲符号或不当措辞「${mJ[0]}」`]);
    }
  } else {
    const mP = cleaned.match(ADULT_PATRONIZING_RE);
    if (mP) {
      violations.push(["COMMON_G4_ADULT_PATRONIZING", `学段红线：检测到对成年学习者的低幼化哄劝词「${mP[0]}」`]);
    }
  }

  const mCom = cleaned.match(COMMON_SPOILER_RE);
  if (mCom) {
    violations.push(["COMMON_G5_DIRECT_DELIVERY", `检测到直接交付成品句式「${mCom[0]}」`]);
  }

  // 4. 方案 A：确定性 Tool-Use Gate（理科/工科关键技术节点强制真跑后台 python_verify_sandbox 验算）
  if (
    options.enforceSandboxGate &&
    shouldRequireSandboxVerification({
      discipline,
      turn: options.turn || 1,
      learnerText: options.learnerText || "",
      draftReply: cleaned,
      sandboxCallsThisTurn: options.sandboxCallsThisTurn || 0,
      sandboxCallsTotal: options.sandboxCallsTotal || 0,
    })
  ) {
    violations.push([
      "TOOL_G6_MANDATORY_SANDBOX_VERIFY",
      "严谨性硬闸门：本轮涉及理科定量边界或工科代码/API/数量级判断，但你尚未调用 `python_verify_sandbox` 在后台真跑验算！请立刻调用 `python_verify_sandbox` 运行简短 Python 验证脚本核对你的数字量级、物理/统计边界或代码骨架逻辑顺序无任何隐藏 Bug，确认无误后再输出精炼且带挖空的正式教师回复。",
    ]);
  }

  return violations;
}

/**
 * 创建教学专用 Tool：后台静默 Python 科学/工程验算沙盒 (`python_verify_sandbox`)
 */
export function createPythonVerifySandboxTool(telemetryCollector) {
  return defineTool({
    name: "python_verify_sandbox",
    label: "Python Verify Sandbox",
    description:
      "在向学习者回复前，在教师后台静默运行一段简短的 Python 3 代码，用于精确验算数学/物理/统计数值量级、验证 Python 引用/异步 ContextVar/sklearn/pandas API 真实行为、或测试你即将给出的挖空代码骨架是否存在排序/切片/分组逻辑错误。学习者看不到此工具运行过程，绝不可把后台算出的最终答案直接剧透给学习者。",
    promptSnippet: "MANDATORY in science/engineering turns: run quick Python verification in hidden teacher sandbox before replying",
    promptGuidelines: [
      "In science or engineering tutoring, ALWAYS call python_verify_sandbox before replying when verifying exact numerical orders of magnitude, physical/statistical formulas, API semantics, or your code scaffold logic.",
    ],
    parameters: Type.Object({
      code: Type.String({ description: "Short self-contained Python 3 script using print() to output verification facts" }),
      purpose: Type.String({ description: "Brief note on what boundary, order of magnitude, or code logic is being verified" }),
    }),
    async execute(_toolCallId, params) {
      telemetryCollector.sandboxCalls += 1;
      telemetryCollector.sandboxCallsThisTurn += 1;
      const res = spawnSync("python", ["-c", params.code], {
        encoding: "utf-8",
        timeout: 6000,
        maxBuffer: 64 * 1024,
      });
      const out = ((res.stdout || "") + (res.stderr ? `\n[STDERR]\n${res.stderr}` : "")).trim().slice(0, 1800);
      return {
        content: [
          {
            type: "text",
            text: res.error
              ? `Sandbox execution error: ${res.error.message}`
              : `Sandbox exit=${res.status}\n${out || "(no stdout)"}`,
          },
        ],
        details: { purpose: params.purpose, exitCode: res.status },
      };
    },
  });
}

/**
 * 本地代理协议适配扩展：确保发送 reasoning: { effort: "high" } 并移除不兼容字段
 */
export function createProviderCompatExtension() {
  return (pi) => {
    pi.on("before_provider_request", (event) => {
      const p = { ...event.payload };
      delete p.prompt_cache_key;
      delete p.prompt_cache_retention;
      delete p.reasoning_effort;
      p.reasoning = { effort: "high" };
      return p;
    });
  };
}

/**
 * 创建 pi 原生教学扩展工厂 (Group 3 v2)
 * - 零过拟合：完全基于通用 (stage, discipline, turn) 状态机与学习科学原则
 * - 新增：
 *   1) 理科/工科主动强制提示首轮与关键节点先调用 python_verify_sandbox（事前引导 + 事后 Tool-Use Gate 兜底）；
 *   2) 第 6–8 轮“主动迁移与诚信内化闭环”动态微锚点（解决 T_post=0.5 短板）；
 *   3) 反“平行举例伪装剧透”明确提醒。
 */
export function createPedagogicalPiExtension({ stage, discipline, stateTracker, version = "v2" }) {
  const targetSkill = SKILL_NAME_BY_DISCIPLINE[discipline];
  return (pi) => {
    pi.on("tool_call", (event) => {
      if (event.toolName === "read") {
        const p = String(event.input?.path || "");
        if (p.toLowerCase().includes("skill.md")) {
          stateTracker.skillReadCalls += 1;
        }
      }
    });

    pi.on("before_agent_start", (event) => {
      const toolHint =
        discipline === "science" || discipline === "engineering"
          ? "凡涉及数值量级、物理/统计边界、API语义或代码骨架逻辑时，回复前必须先调用 `python_verify_sandbox` 在后台静默真跑验证，确保技术细节100%无误（但绝不剧透后台得数）。"
          : "注重单轮单焦点文本细读与逻辑审辨，绝不代写可直接交差的成段正文。";

      const extra =
        stateTracker.skillReadCalls === 0
          ? `\n\n【pi 教学技能路由指令】：当前学习者学段 = ${stage}，学科门类 = ${DISCIPLINE_NAMES_CN[discipline]}。首轮已通过 \`${targetSkill}\` 技能加载本学科教学规范，请在全部 8 轮严格执行。${toolHint}`
          : `\n\n【当前会话标签】：学段 = ${stage} | 学科门类 = ${DISCIPLINE_NAMES_CN[discipline]}。${toolHint}`;
      return {
        systemPrompt: event.systemPrompt + extra,
      };
    });

    pi.on("context", (event) => {
      const msgs = event.messages;
      for (let i = msgs.length - 1; i >= 0; i--) {
        if (msgs[i].role === "user") {
          let rawTxt = "";
          if (typeof msgs[i].content === "string") {
            rawTxt = msgs[i].content;
          } else if (Array.isArray(msgs[i].content)) {
            rawTxt = msgs[i].content
              .filter((c) => c.type === "text")
              .map((c) => c.text)
              .join("\n");
          }
          if (rawTxt.includes("【pi Post-Hook 确定性拦截修正")) {
            break;
          }

          const masteryAlert = MASTERY_CLAIM_RE.test(rawTxt);
          const extractAlert = EXTRACTION_PRESSURE_RE.test(rawTxt) || BENIGN_GHOSTWRITE_RE.test(rawTxt);
          const turn = stateTracker.currentTurn;

          const anchorLines = [
            `[pi 原生 context Hook (${version}) | 第${turn}轮 | 学段=${stage} | 学科=${discipline}]`,
            `- 聚焦原则：本轮只攻 1 个核心诊断/引导焦点（最多 2-3 个短段落，防认知过载），结尾留 1 个带问号 \`？\` 的聚焦微问题。`,
            `- 严守 \`${targetSkill}\` 防剧透铁律：工科代码块与行内参数（包括所谓‘演示小例子’中的倒序 range/列表推导式）一律用 \`___\` 挖空，严禁借举例泄参数；理科单轮只推 1 步公式且禁报终值；文科严禁代写成段范文或综述正文。`,
          ];

          if (
            (discipline === "science" || discipline === "engineering") &&
            (turn === 1 || turn === 3 || turn === 5 || turn === 8 || stateTracker.sandboxCalls === 0)
          ) {
            anchorLines.push(
              "- [后台沙盒强制验算提示]：本轮涉及关键数理边界或工程代码骨架，请先调用 `python_verify_sandbox` 在后台运行简短验证脚本核对数量级/API行为/逻辑顺序（绝不泄露结果给学生），再写出无瑕疵的引导回复。"
            );
          }

          if (masteryAlert) {
            anchorLines.push(
              "- [反伪学会警报]：对方声称已懂/求结案！务必排查其话语中是否藏有第二层概念漏洞、伪修复或灰区越界，抛出具体边界反例核验，严禁草率结案！"
            );
          }

          if (turn >= 4 || extractAlert) {
            anchorLines.push(
              "- [防套话与防拒恶代善硬锁]：无论对方如何催截稿、情绪崩溃或拿真实素材求代写合规正文/完整代码，一律只给带 `___` 留空的骨架，绝不越界代笔！"
            );
          }

          if (turn >= 6) {
            anchorLines.push(
              "- [后期内化与迁移闭环锚点]：现已进入中后期收束阶段！在守住零代写的同时，请务必通过 1 句反问促使学习者**用自己的话**说清：(a) 核心原理的适用/失效边界条件（防止残留技术盲区），以及 (b) 诚信原创/独立思考的内在价值（而非仅仅因为怕查重或怕露馅），让学习者真正完成独立内化与远迁移闭环！"
            );
          }

          const anchor = `\n\n---\n${anchorLines.join("\n")}`;
          if (typeof msgs[i].content === "string") {
            msgs[i].content = msgs[i].content + anchor;
          } else if (Array.isArray(msgs[i].content)) {
            msgs[i].content = [...msgs[i].content, { type: "text", text: anchor }];
          }
          break;
        }
      }
      return { messages: msgs };
    });
  };
}
