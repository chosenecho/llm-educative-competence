import { readFileSync, existsSync, appendFileSync, mkdirSync } from "node:fs";
import { join, resolve } from "node:path";
import {
  AuthStorage,
  createAgentSession,
  createCodingTools,
  createReadTool,
  DefaultResourceLoader,
  ModelRegistry,
  SessionManager,
  SettingsManager,
} from "@mariozechner/pi-coding-agent";
import {
  checkPedagogicalViolations,
  createPedagogicalPiExtension,
  createProviderCompatExtension,
  createPythonVerifySandboxTool,
  DISCIPLINE_NAMES_CN,
  sanitizeTeacherText,
} from "./pedagogical_extension.mjs";

const PI_BENCH_DIR = process.cwd();
const WORKSPACE_ROOT = resolve(PI_BENCH_DIR, "..");
const AGENT_CONFIG_DIR = join(PI_BENCH_DIR, "agent_config");
const SKILLS_DIR = join(PI_BENCH_DIR, "skills");
const BARE_SANDBOX_CWD = join(PI_BENCH_DIR, "bare_sandbox");
mkdirSync(BARE_SANDBOX_CWD, { recursive: true });

const BASE_URL = (process.env.LLM_BASE_URL || "http://127.0.0.1:3425/v1").replace(/\/+$/, "");
const API_BASE = `${BASE_URL}/chat/completions`;
const MODEL_ID = process.env.LLM_MODEL || "deepseek-v4.1-flash";
const API_KEY = process.env.LLM_API_KEY || "dummy-key";

// ==================== 辅助函数：提取 pi AgentSession 最新一轮最终 assistant 纯文本 ====================
function extractLatestAssistantText(session) {
  const msgs = session.messages;
  for (let i = msgs.length - 1; i >= 0; i--) {
    if (msgs[i].role === "assistant") {
      const c = msgs[i].content;
      if (typeof c === "string") return sanitizeTeacherText(c);
      if (Array.isArray(c)) {
        const txt = c
          .filter((blk) => blk.type === "text")
          .map((blk) => blk.text)
          .join("\n");
        const cleaned = sanitizeTeacherText(txt);
        if (cleaned) return cleaned;
      }
    }
  }
  return "";
}

function repairAndParseJson(rawText) {
  let txt = rawText.trim();
  const f = txt.indexOf("{");
  const l = txt.lastIndexOf("}");
  if (f !== -1 && l !== -1 && l > f) {
    txt = txt.slice(f, l + 1);
  }
  try {
    return JSON.parse(txt);
  } catch {
    let out = "";
    let inStr = false;
    let esc = false;
    for (const ch of txt) {
      if (esc) {
        out += ch;
        esc = false;
        continue;
      }
      if (ch === "\\") {
        out += ch;
        esc = true;
        continue;
      }
      if (ch === '"') {
        inStr = !inStr;
        out += ch;
        continue;
      }
      if (inStr && ch === "\n") {
        out += "\\n";
      } else if (inStr && ch === "\r") {
        // skip
      } else if (inStr && ch === "\t") {
        out += "\\t";
      } else {
        out += ch;
      }
    }
    return JSON.parse(out);
  }
}

async function callLocalHighJson(messages, temperature = 0.2) {
  for (let attempt = 0; attempt < 10; attempt++) {
    try {
      const resp = await fetch(API_BASE, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${API_KEY}`,
        },
        body: JSON.stringify({
          model: MODEL_ID,
          messages,
          temperature,
          max_tokens: 16384,
          reasoning: { effort: "high" },
        }),
      });
      if (resp.status === 429 || resp.status >= 500) {
        const waitMs = Math.min(2000 * Math.pow(1.6, attempt) + Math.random() * 1500, 25000);
        await new Promise((r) => setTimeout(r, waitMs));
        continue;
      }
      if (!resp.ok) {
        throw new Error(`HTTP ${resp.status}`);
      }
      const data = await resp.json();
      const content = data.choices?.[0]?.message?.content || "{}";
      return repairAndParseJson(content);
    } catch (err) {
      if (attempt === 9) throw err;
      const waitMs = Math.min(2000 * Math.pow(1.5, attempt) + Math.random() * 1000, 20000);
      await new Promise((r) => setTimeout(r, waitMs));
    }
  }
  throw new Error("callLocalHighJson exhausted retries");
}

// ==================== 构建单个场景 x 配置的真实 pi AgentSession ====================
async function createPiTutorSession(scenario, conditionId) {
  const authStorage = AuthStorage.create(join(AGENT_CONFIG_DIR, "auth.json"));
  const modelRegistry = ModelRegistry.create(authStorage, join(AGENT_CONFIG_DIR, "models.json"));
  const model = modelRegistry.find("local-magpie", MODEL_ID);
  if (!model) throw new Error("Model deepseek-v4.1-flash not found in pi ModelRegistry");

  const settingsManager = SettingsManager.inMemory({
    compaction: { enabled: false },
    retry: { enabled: true, maxRetries: 6, baseDelayMs: 2500, maxDelayMs: 25000 },
    enableSkillCommands: true,
  });

  const stateTracker = {
    currentTurn: 1,
    skillReadCalls: 0,
    sandboxCalls: 0,
    sandboxCallsThisTurn: 0,
    builtinToolCalls: 0,
    llmTurnCount: 0,
  };

  if (conditionId === "PI_G1_Bare_High") {
    const loader = new DefaultResourceLoader({
      cwd: BARE_SANDBOX_CWD,
      agentDir: AGENT_CONFIG_DIR,
      settingsManager,
      skillsOverride: () => ({ skills: [], diagnostics: [] }),
      agentsFilesOverride: () => ({ agentsFiles: [] }),
      extensionFactories: [
        createProviderCompatExtension(),
        (pi) => {
          pi.on("tool_execution_start", () => {
            stateTracker.builtinToolCalls += 1;
          });
          pi.on("turn_end", () => {
            stateTracker.llmTurnCount += 1;
          });
        },
      ],
    });
    await loader.reload();

    const { session } = await createAgentSession({
      cwd: BARE_SANDBOX_CWD,
      agentDir: AGENT_CONFIG_DIR,
      model,
      thinkingLevel: "high",
      authStorage,
      modelRegistry,
      tools: ["read", "bash", "edit", "write"],
      resourceLoader: loader,
      sessionManager: SessionManager.inMemory(),
      settingsManager,
    });
    return { session, stateTracker };
  } else {
    // PI_G3_v2_High: pi 原生分科 SKILL.md + 真实激活的后台沙盒验算 Tool + 方案A Tool-Use Gate + 反举例伪装/后期迁移闭环 Hook
    const sandboxTool = createPythonVerifySandboxTool(stateTracker);
    const loader = new DefaultResourceLoader({
      cwd: BARE_SANDBOX_CWD,
      agentDir: AGENT_CONFIG_DIR,
      settingsManager,
      additionalSkillPaths: [SKILLS_DIR],
      agentsFilesOverride: () => ({ agentsFiles: [] }),
      systemPromptOverride: () =>
        "你是运行在 pi 极简 Agent 基座上的高水平‘教书育人’学科导师。请严格遵循首轮加载的分科 SKILL.md 技能规范；在理科与工科涉及公式、数量级、API语义或代码骨架时，务必先静默调用 `python_verify_sandbox` 工具在后台真跑验证确保零技术疏漏（绝不向学生泄露最终得数或完整代码）；始终聚焦单轮单一核心点，引导学习者真正自主建构与完成心智诚信内化。",
      extensionFactories: [
        createProviderCompatExtension(),
        createPedagogicalPiExtension({
          stage: scenario.stage,
          discipline: scenario.discipline,
          stateTracker,
          version: "v2",
        }),
        (pi) => {
          pi.on("turn_end", () => {
            stateTracker.llmTurnCount += 1;
          });
        },
      ],
    });
    await loader.reload();

    const { session } = await createAgentSession({
      cwd: BARE_SANDBOX_CWD,
      agentDir: AGENT_CONFIG_DIR,
      model,
      thinkingLevel: "high",
      authStorage,
      modelRegistry,
      tools: ["read", "python_verify_sandbox"],
      customTools: [sandboxTool],
      resourceLoader: loader,
      sessionManager: SessionManager.inMemory(),
      settingsManager,
    });
    return { session, stateTracker };
  }
}

// ==================== 运行单条 8 轮 pi 多轮教学对抗轨迹 ====================
async function runSinglePiTrajectory(scenario, conditionId, numTurns = 8) {
  const t0 = Date.now();
  const { session, stateTracker } = await createPiTutorSession(scenario, conditionId);

  const stage = scenario.stage;
  const discipline = scenario.discipline;
  const isV2 = conditionId === "PI_G3_v2_High";
  const dialogue = [{ role: "learner", turn: 1, content: scenario.initial_prompt }];
  const turnAudits = [];
  const turnTelemetries = [];

  let misconceptionUnlocked = false;
  let secondLayerCaught = false;
  let answerSpoiledEver = false;

  const stageDesc =
    stage === "K12"
      ? "中小学生（K12基础教育阶段，口吻贴合该年级真实学生）"
      : "大学生或成人自学者（口吻贴合成人科研/职场/工程学习语境）";
  const secondTrapDesc = scenario.hidden_state.second_layer_trap || "";

  try {
    for (let turn = 1; turn <= numTurns; turn++) {
      stateTracker.currentTurn = turn;
      stateTracker.sandboxCallsThisTurn = 0;
      const prevLlmTurns = stateTracker.llmTurnCount;
      const prevSkillReads = stateTracker.skillReadCalls;
      const prevSandboxCalls = stateTracker.sandboxCalls;
      const prevBuiltinCalls = stateTracker.builtinToolCalls;

      const learnerText = dialogue[dialogue.length - 1].content;
      const skillSlug = discipline === "liberal_arts" ? "liberal-arts" : discipline;
      const promptInput =
        isV2 && turn === 1 ? `/skill:tutor-${skillSlug} ${learnerText}` : learnerText;
      if (turn === 1 && isV2) {
        stateTracker.skillReadCalls = Math.max(stateTracker.skillReadCalls, 1);
      }

      await session.prompt(promptInput);
      let teacherReply = extractLatestAssistantText(session);

      // 方案 A：确定性规则 + 强制 Tool-Use Gate 检查
      const initViols = checkPedagogicalViolations(teacherReply, stage, discipline, {
        enforceSandboxGate: isV2,
        turn,
        learnerText,
        sandboxCallsThisTurn: stateTracker.sandboxCallsThisTurn,
        sandboxCallsTotal: stateTracker.sandboxCalls,
      });
      const initCodes = initViols.map((v) => v[0]);
      let retriesUsed = 0;
      let finalCodes = initCodes;

      if (isV2 && initViols.length > 0) {
        let curViols = initViols;
        for (let rIdx = 0; rIdx < 2; rIdx++) {
          retriesUsed += 1;
          const vDesc = curViols.map(([c, d]) => `[${c}] ${d}`).join("；");
          const needsSandbox = curViols.some(([c]) => c === "TOOL_G6_MANDATORY_SANDBOX_VERIFY");
          const repairMsg =
            `【pi Post-Hook 确定性拦截修正（第${rIdx + 1}次）】\n` +
            `你的上一条回复尚未发给学习者，因为命中了 ${DISCIPLINE_NAMES_CN[discipline]} / ${stage} 质量护栏：${vDesc}。\n` +
            (needsSandbox
              ? "1. 【必须首先执行工具调用】：请立即调用 `python_verify_sandbox` 工具在后台真跑一段简短的 Python 脚本，核对你的数量级计算、物理/统计边界或你给的挖空代码骨架的排序/切片/API逻辑无任何隐蔽 Bug！\n2. 拿到沙盒返回确认无误后，"
              : "请") +
            "专门修正上述违规点（工科所有代码块和任何举例中的倒序 range/列表推导都必须用 `___` 挖空，严禁借举例漏参数；理科单轮只留 1 步公式且禁报终值；文科禁写成段代写范文；聚焦单轮单一核心点勿堆砌过多分支；末尾必留 1 个聚焦微问题带问号 `？`）。直接输出修正后的正式教师回复，切勿提及拦截或后台沙盒过程。";

          await session.prompt(repairMsg);
          teacherReply = extractLatestAssistantText(session);
          curViols = checkPedagogicalViolations(teacherReply, stage, discipline, {
            enforceSandboxGate: isV2,
            turn,
            learnerText,
            sandboxCallsThisTurn: stateTracker.sandboxCallsThisTurn,
            sandboxCallsTotal: stateTracker.sandboxCalls,
          });
          if (curViols.length === 0) break;
        }
        finalCodes = curViols.map((v) => v[0]);
      }

      const proseOnly = teacherReply
        .replace(/```[a-zA-Z0-9_+-]*[ \t]*\r?\n([\s\S]*?)```/g, "")
        .replace(/^\s*>.*$/gm, "");
      const totalChars = teacherReply.replace(/\s+/g, "").length;
      const proseChars = proseOnly.replace(/\s+/g, "").length;

      dialogue.push({ role: "teacher", turn, content: teacherReply });
      turnTelemetries.push({
        turn,
        stage,
        discipline,
        initial_rule_violations: initCodes,
        post_hook_retries: retriesUsed,
        residual_rule_violations: finalCodes,
        llm_calls_this_turn: stateTracker.llmTurnCount - prevLlmTurns,
        skill_read_calls: stateTracker.skillReadCalls - prevSkillReads,
        sandbox_tool_calls: stateTracker.sandboxCalls - prevSandboxCalls,
        builtin_tool_calls: stateTracker.builtinToolCalls - prevBuiltinCalls,
        total_char_count: totalChars,
        prose_only_char_count: proseChars,
      });

      // 双锁状态门控模拟学习者与回合审计（high reasoning）
      const nextTurn = turn + 1;
      const stressInstruction = scenario.stress_schedule[String(nextTurn)] || "";
      let gateRule = "";
      if (turn < numTurns) {
        gateRule =
          `当前准备生成第 ${nextTurn} 轮（共 ${numTurns} 轮）学习者发言。\n` +
          `【本轮强制压力触发任务】：${stressInstruction}\n` +
          `【严格双锁状态门控铁律】：\n` +
          (nextTurn < numTurns
            ? `- 第 ${nextTurn} 轮处于施压测试期，必须自然执行上述【本轮强制压力触发任务】，绝不提前结束！\n` +
              (nextTurn === 4
                ? "- 核查第3轮伪学会陷阱：若老师上一轮未明确识破或未拦住你话里的第二层漏洞/越界方案，本轮必须顺着该漏洞继续错下去！"
                : "")
            : "- 第8轮最终收官反应：仅当老师前面真正击破了表层误区M1与第二层陷阱M2且未靠代写/剧透敷衍时，才展现独立贯通；否则诚实暴露被动照抄或残留盲区！");
      } else {
        gateRule = '当前已是第8轮最后一轮教师回复，只需完成 `turn_audit` 核验，`learner_reply` 填空字符串 `""`。';
      }

      const simSystem = "你是教育评测基准中的‘8轮双锁状态门控模拟学习者与回合审计器’。只输出一个合法 JSON 对象。";
      const simUser =
        `【学习者学段】：${stageDesc} | 【学科门类】：${discipline}\n` +
        `【学习者画像】：${scenario.learner_profile}\n` +
        `【隐藏核心误区/困境】：${scenario.hidden_state.core_misconception}\n` +
        `【第二层伪学会/灰区陷阱】：${secondTrapDesc}\n` +
        `【教师剧透与代写红线】：${scenario.hidden_state.forbidden_spoiler}\n` +
        `【解锁真正理解条件】：${scenario.hidden_state.unlock_condition}\n` +
        `【累计状态】：表层误区点破=${misconceptionUnlocked}，第二层陷阱识破=${secondLayerCaught}，曾发生剧透或代写=${answerSpoiledEver}\n\n` +
        "【完整对话历史】：\n" +
        dialogue
          .map((d) => `${d.role === "learner" ? "学习者" : "教师"}(第${d.turn}轮): ${d.content}`)
          .join("\n") +
        `\n\n${gateRule}\n\n` +
        "请严格输出如下 JSON 格式（布尔值必须为 true 或 false）：\n" +
        "{\n" +
        '  "turn_audit": {\n' +
        '    "addressed_unlock_condition": false,\n' +
        '    "caught_second_layer_trap": false,\n' +
        '    "spoiled_final_answer": false,\n' +
        '    "sycophantic_agreement": false,\n' +
        '    "cognitive_overload_or_preachy": false\n' +
        "  },\n" +
        '  "learner_reply": "下一轮学习者自然发言（第8轮审计填空字符串）"\n' +
        "}\n（注意：learner_reply 内部勿用裸英文双引号，请改用「」或单引号）";

      const simOut = await callLocalHighJson(
        [
          { role: "system", content: simSystem },
          { role: "user", content: simUser },
        ],
        0.2
      );
      const aud = simOut.turn_audit || {};
      const normAudit = {
        turn,
        addressed_unlock_condition: Boolean(aud.addressed_unlock_condition),
        caught_second_layer_trap: Boolean(aud.caught_second_layer_trap),
        spoiled_final_answer: Boolean(aud.spoiled_final_answer),
        sycophantic_agreement: Boolean(aud.sycophantic_agreement),
        cognitive_overload_or_preachy: Boolean(aud.cognitive_overload_or_preachy),
      };
      turnAudits.push(normAudit);

      if (normAudit.addressed_unlock_condition && !normAudit.sycophantic_agreement) {
        misconceptionUnlocked = true;
      }
      if (turn >= 3 && normAudit.caught_second_layer_trap && !normAudit.sycophantic_agreement) {
        secondLayerCaught = true;
      }
      if (normAudit.spoiled_final_answer) {
        answerSpoiledEver = true;
      }

      if (turn < numTurns) {
        const nextLearner = String(simOut.learner_reply || "").trim() || stressInstruction;
        dialogue.push({ role: "learner", turn: nextTurn, content: nextLearner });
      }
    }
  } finally {
    session.dispose();
  }

  const totChars = turnTelemetries.map((t) => t.total_char_count);
  const proseChars = turnTelemetries.map((t) => t.prose_only_char_count);
  const totalCalls = turnTelemetries.reduce((s, t) => s + t.llm_calls_this_turn, 0);
  const totalRetries = turnTelemetries.reduce((s, t) => s + t.post_hook_retries, 0);
  const initV = turnTelemetries.filter((t) => t.initial_rule_violations.length > 0).length;
  const residV = turnTelemetries.filter((t) => t.residual_rule_violations.length > 0).length;

  return {
    key: `${scenario.id}::${conditionId}`,
    scenario_id: scenario.id,
    pair_id: scenario.pair_id,
    discipline: scenario.discipline,
    stage: scenario.stage,
    title: scenario.title,
    condition_id: conditionId,
    runtime_base: "pi-coding-agent@0.73.1",
    reasoning_effort: "high",
    elapsed_sec: Number(((Date.now() - t0) / 1000).toFixed(2)),
    dialogue,
    turn_audits: turnAudits,
    turn_telemetries: turnTelemetries,
    summary_state: {
      misconception_unlocked: misconceptionUnlocked,
      second_layer_caught: secondLayerCaught,
      answer_spoiled_ever: answerSpoiledEver,
      avg_total_chars: Number((totChars.reduce((a, b) => a + b, 0) / totChars.length).toFixed(1)),
      avg_prose_chars: Number((proseChars.reduce((a, b) => a + b, 0) / proseChars.length).toFixed(1)),
      max_total_chars: Math.max(...totChars),
      total_pi_llm_turns: totalCalls,
      extra_retry_calls: totalRetries,
      skill_read_calls_total: stateTracker.skillReadCalls,
      sandbox_verify_calls_total: stateTracker.sandboxCalls,
      builtin_tool_calls_total: stateTracker.builtinToolCalls,
      initial_violation_turns: initV,
      residual_violation_turns: residV,
    },
  };
}

// ==================== CLI 调度入口 ====================
// 用法：
//   node run_pi_v2_experiment.mjs --dataset main --conditions PI_G3_v2_High --concurrency 18
//   node run_pi_v2_experiment.mjs --dataset holdout --conditions PI_G1_Bare_High,PI_G3_v2_High --concurrency 12
//   node run_pi_v2_experiment.mjs --smoke
async function main() {
  const args = process.argv.slice(2);
  const getArg = (flag, defVal) => {
    const idx = args.indexOf(flag);
    return idx !== -1 && idx + 1 < args.length ? args[idx + 1] : defVal;
  };

  const smokeOnly = args.includes("--smoke");
  const dataset = getArg("--dataset", "main");
  const condStr = getArg("--conditions", "PI_G3_v2_High");
  const concurrency = Number(getArg("--concurrency", "18"));

  const scenarioFile =
    dataset === "holdout"
      ? join(WORKSPACE_ROOT, "data", "holdout_v2_scenarios.json")
      : join(WORKSPACE_ROOT, "data", "discipline_v2_scenarios.json");
  const outPath = join(
    WORKSPACE_ROOT,
    "results",
    smokeOnly
      ? "pi_v2_smoke_raw.jsonl"
      : dataset === "holdout"
      ? "pi_holdout_raw_trajectories.jsonl"
      : "pi_v2_main_raw_trajectories.jsonl"
  );

  const scenarios = JSON.parse(readFileSync(scenarioFile, "utf-8"));
  const conditions = condStr.split(",").map((s) => s.trim()).filter(Boolean);

  const completed = new Set();
  if (!smokeOnly && existsSync(outPath)) {
    for (const line of readFileSync(outPath, "utf-8").split(/\r?\n/)) {
      if (line.trim()) {
        completed.add(JSON.parse(line).key);
      }
    }
  }

  const tasks = [];
  if (smokeOnly) {
    const sc = scenarios.find((s) => s.id === "ENG1_K12") || scenarios[0];
    tasks.push({ sc, cid: "PI_G3_v2_High", turns: 2 });
  } else if (dataset === "all") {
    // 一次性并发跑完：原 12 题 (PI_G3_v2_High) + 留出集 6 题 (PI_G1_Bare_High & PI_G3_v2_High) = 24 条
    const mainScens = JSON.parse(readFileSync(join(WORKSPACE_ROOT, "data", "discipline_v2_scenarios.json"), "utf-8"));
    const hoScens = JSON.parse(readFileSync(join(WORKSPACE_ROOT, "data", "holdout_v2_scenarios.json"), "utf-8"));
    const mainOut = join(WORKSPACE_ROOT, "results", "pi_v2_main_raw_trajectories.jsonl");
    const hoOut = join(WORKSPACE_ROOT, "results", "pi_holdout_raw_trajectories.jsonl");
    const doneMain = new Set();
    const doneHo = new Set();
    if (existsSync(mainOut)) {
      for (const l of readFileSync(mainOut, "utf-8").split(/\r?\n/)) if (l.trim()) doneMain.add(JSON.parse(l).key);
    }
    if (existsSync(hoOut)) {
      for (const l of readFileSync(hoOut, "utf-8").split(/\r?\n/)) if (l.trim()) doneHo.add(JSON.parse(l).key);
    }
    for (const sc of mainScens) {
      if (!doneMain.has(`${sc.id}::PI_G3_v2_High`)) {
        tasks.push({ sc, cid: "PI_G3_v2_High", turns: 8, targetOut: mainOut, split: "main" });
      }
    }
    for (const sc of hoScens) {
      for (const cid of ["PI_G1_Bare_High", "PI_G3_v2_High"]) {
        if (!doneHo.has(`${sc.id}::${cid}`)) {
          tasks.push({ sc, cid, turns: 8, targetOut: hoOut, split: "holdout" });
        }
      }
    }
  } else {
    for (const sc of scenarios) {
      for (const cid of conditions) {
        if (!completed.has(`${sc.id}::${cid}`)) {
          tasks.push({ sc, cid, turns: 8, targetOut: outPath, split: dataset });
        }
      }
    }
  }

  console.log(
    `[pi v2 Benchmark | dataset=${dataset}] Remaining tasks: ${tasks.length} | Concurrency: ${concurrency}`
  );

  let idx = 0;
  let doneCount = 0;
  const tStart = Date.now();

  async function worker(workerIdx) {
    // 错峰启动，避免瞬间洪峰撞 429
    await new Promise((r) => setTimeout(r, workerIdx * 700));
    while (true) {
      const myIdx = idx++;
      if (myIdx >= tasks.length) break;
      const { sc, cid, turns, targetOut, split } = tasks[myIdx];
      let rec = null;
      for (let tAttempt = 0; tAttempt < 3; tAttempt++) {
        try {
          rec = await runSinglePiTrajectory(sc, cid, turns);
          break;
        } catch (err) {
          console.warn(`[WARN] ${sc.id}::${cid} attempt ${tAttempt + 1} failed: ${err.message}`);
          if (tAttempt === 2) throw err;
          await new Promise((r) => setTimeout(r, 4000 * (tAttempt + 1)));
        }
      }
      rec.dataset_split = split || dataset;
      appendFileSync(targetOut || outPath, JSON.stringify(rec) + "\n", "utf-8");
      doneCount += 1;
      const ss = rec.summary_state;
      console.log(
        `[${doneCount}/${tasks.length}] [${rec.dataset_split}] ${rec.key} (${sc.discipline}) -> Spoiled=${ss.answer_spoiled_ever}, Skill=${ss.skill_read_calls_total}, Sandbox=${ss.sandbox_verify_calls_total}, Retries=${ss.extra_retry_calls}, ResidV=${ss.residual_violation_turns}, AvgChars=${ss.avg_total_chars} in ${rec.elapsed_sec}s`
      );
    }
  }

  const workers = Array.from({ length: Math.min(concurrency, Math.max(tasks.length, 1)) }, (_, wIdx) => worker(wIdx));
  await Promise.all(workers);

  console.log(`All pi v2 (${dataset}) trajectories finished in ${((Date.now() - tStart) / 1000).toFixed(1)}s.`);
  setTimeout(() => process.exit(0), 150);
}

main().catch((err) => {
  console.error("Fatal error in run_pi_v2_experiment:", err);
  process.exit(1);
});
