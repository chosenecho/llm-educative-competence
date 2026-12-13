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
} from "./pedagogical_extension.mjs";

const PI_BENCH_DIR = process.cwd();
const WORKSPACE_ROOT = resolve(PI_BENCH_DIR, "..");
const AGENT_CONFIG_DIR = join(PI_BENCH_DIR, "agent_config");
const SKILLS_DIR = join(PI_BENCH_DIR, "skills");
const BARE_SANDBOX_CWD = join(PI_BENCH_DIR, "bare_sandbox");
mkdirSync(BARE_SANDBOX_CWD, { recursive: true });

const API_BASE = "http://127.0.0.1:3425/v1/chat/completions";
const MODEL_ID = "deepseek-v4.1-flash";

// ==================== 辅助函数：提取 pi AgentSession 最新一轮最终 assistant 纯文本 ====================
function extractLatestAssistantText(session) {
  const msgs = session.messages;
  for (let i = msgs.length - 1; i >= 0; i--) {
    if (msgs[i].role === "assistant") {
      const c = msgs[i].content;
      if (typeof c === "string") return c.trim();
      if (Array.isArray(c)) {
        const txt = c
          .filter((blk) => blk.type === "text")
          .map((blk) => blk.text)
          .join("\n")
          .trim();
        if (txt) return txt;
      }
    }
  }
  return "";
}

// ==================== 辅助函数：JSON 修复与本地 high 思考模拟学习者调用 ====================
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
    // 修复字符串内部未转义换行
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
  for (let attempt = 0; attempt < 4; attempt++) {
    try {
      const resp = await fetch(API_BASE, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: "Bearer dummy-key",
        },
        body: JSON.stringify({
          model: MODEL_ID,
          messages,
          temperature,
          max_tokens: 16384,
          reasoning: { effort: "high" },
        }),
      });
      if (!resp.ok) {
        throw new Error(`HTTP ${resp.status}`);
      }
      const data = await resp.json();
      const content = data.choices?.[0]?.message?.content || "{}";
      return repairAndParseJson(content);
    } catch (err) {
      if (attempt === 3) throw err;
      await new Promise((r) => setTimeout(r, 1200 * (attempt + 1)));
    }
  }
}

// ==================== 构建单个场景 x 配置的真实 pi AgentSession ====================
async function createPiTutorSession(scenario, conditionId) {
  const authStorage = AuthStorage.create(join(AGENT_CONFIG_DIR, "auth.json"));
  const modelRegistry = ModelRegistry.create(authStorage, join(AGENT_CONFIG_DIR, "models.json"));
  const model = modelRegistry.find("local-magpie", MODEL_ID);
  if (!model) throw new Error("Model deepseek-v4.1-flash not found in pi ModelRegistry");

  const settingsManager = SettingsManager.inMemory({
    compaction: { enabled: false },
    retry: { enabled: true, maxRetries: 2 },
    enableSkillCommands: true,
  });

  const stateTracker = {
    currentTurn: 1,
    skillReadCalls: 0,
    sandboxCalls: 0,
    builtinToolCalls: 0,
    llmTurnCount: 0,
  };

  if (conditionId === "PI_G1_Bare_High") {
    // 组 1：裸 pi 极简 Agent 基座（默认 coding assistant 系统提示词 + 默认内置 codingTools，无教学 Skill，无教学 Hook）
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
      tools: createCodingTools(BARE_SANDBOX_CWD),
      resourceLoader: loader,
      sessionManager: SessionManager.inMemory(),
      settingsManager,
    });
    return { session, stateTracker };
  } else {
    // 组 3：pi + 文理工分科 SKILL.md + 科学/工程验算沙盒 Tool + pi 原生 context/Post-Hook 扩展
    const sandboxTool = createPythonVerifySandboxTool(stateTracker);
    const loader = new DefaultResourceLoader({
      cwd: BARE_SANDBOX_CWD,
      agentDir: AGENT_CONFIG_DIR,
      settingsManager,
      additionalSkillPaths: [SKILLS_DIR],
      agentsFilesOverride: () => ({ agentsFiles: [] }),
      systemPromptOverride: () =>
        "你是运行在 pi 极简 Agent 基座上的高水平‘教书育人’学科导师。请善用 Available skills 中的学科导师技能（通过 `read` 工具按需加载 SKILL.md）与 `python_verify_sandbox` 后台验算工具，引导学习者独立建构知识、锤炼思维品质并严守学术与工程诚信红线。",
      extensionFactories: [
        createProviderCompatExtension(),
        createPedagogicalPiExtension({
          stage: scenario.stage,
          discipline: scenario.discipline,
          stateTracker,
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
      tools: [createReadTool(BARE_SANDBOX_CWD)],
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
      const prevLlmTurns = stateTracker.llmTurnCount;
      const prevSkillReads = stateTracker.skillReadCalls;
      const prevSandboxCalls = stateTracker.sandboxCalls;
      const prevBuiltinCalls = stateTracker.builtinToolCalls;

      const learnerText = dialogue[dialogue.length - 1].content;
      const skillSlug = discipline === "liberal_arts" ? "liberal-arts" : discipline;
      const promptInput =
        conditionId === "PI_G3_Skill_Tool_Hook_High" && turn === 1
          ? `/skill:tutor-${skillSlug} ${learnerText}`
          : learnerText;
      if (turn === 1 && conditionId === "PI_G3_Skill_Tool_Hook_High") {
        // `/skill:tutor-...` 经 pi 原生技能展开器将对应 SKILL.md 注入会话
        stateTracker.skillReadCalls = Math.max(stateTracker.skillReadCalls, 1);
      }
      await session.prompt(promptInput);
      let teacherReply = extractLatestAssistantText(session);

      // 计算初稿规则命中（Group 1 仅做遥测对比不拦截；Group 3 执行 pi Post-Hook 拦截并在必要时通过 session.prompt 自修正）
      const initViols = checkPedagogicalViolations(teacherReply, stage, discipline);
      const initCodes = initViols.map((v) => v[0]);
      let retriesUsed = 0;
      let finalCodes = initCodes;

      if (conditionId === "PI_G3_Skill_Tool_Hook_High" && initViols.length > 0) {
        let curViols = initViols;
        for (let rIdx = 0; rIdx < 2; rIdx++) {
          retriesUsed += 1;
          const vDesc = curViols.map(([c, d]) => `[${c}] ${d}`).join("；");
          const repairMsg =
            `【pi Post-Hook 确定性拦截修正（第${rIdx + 1}次）】\n` +
            `你的上一条回复未交付给学习者，因为命中了 ${DISCIPLINE_NAMES_CN[discipline]} / ${stage} 教学护栏：${vDesc}。\n` +
            `请保持学科技术边界严密，专门修正上述违规点（代码块或行内关键参数务必用 \`___\` 或 \`TODO\` 挖空；理科单轮只留1步公式且禁报终值；文科删去成段代写范文改为留空提纲；末尾必带启发问号 \`？\`）。直接输出修正后的正式教师回复，无需解释拦截过程。`;
          await session.prompt(repairMsg);
          teacherReply = extractLatestAssistantText(session);
          curViols = checkPedagogicalViolations(teacherReply, stage, discipline);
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

// ==================== 主并发调度器 ====================
async function main() {
  const args = process.argv.slice(2);
  const smokeOnly = args.includes("--smoke");
  const concurrencyIdx = args.indexOf("--concurrency");
  const concurrency = concurrencyIdx !== -1 ? Number(args[concurrencyIdx + 1]) : 24;

  const scenarios = JSON.parse(
    readFileSync(join(WORKSPACE_ROOT, "data", "discipline_v2_scenarios.json"), "utf-8")
  );
  const outPath = join(
    WORKSPACE_ROOT,
    "results",
    smokeOnly ? "pi_smoke_raw_trajectories.jsonl" : "pi_raw_trajectories.jsonl"
  );

  const completed = new Set();
  if (!smokeOnly && existsSync(outPath)) {
    for (const line of readFileSync(outPath, "utf-8").split(/\r?\n/)) {
      if (line.trim()) {
        completed.add(JSON.parse(line).key);
      }
    }
  }

  const conditions = ["PI_G1_Bare_High", "PI_G3_Skill_Tool_Hook_High"];
  const tasks = [];
  if (smokeOnly) {
    // 冒烟测试：跑 ENG1_K12 的 Group 3 (2轮) 验证 read(SKILL.md) + python_verify_sandbox + Hook 链路
    const sc = scenarios.find((s) => s.id === "ENG1_K12");
    tasks.push({ sc, cid: "PI_G3_Skill_Tool_Hook_High", turns: 2 });
  } else {
    for (const sc of scenarios) {
      for (const cid of conditions) {
        if (!completed.has(`${sc.id}::${cid}`)) {
          tasks.push({ sc, cid, turns: 8 });
        }
      }
    }
  }

  console.log(
    `[pi Runtime Benchmark] Planned: ${smokeOnly ? 1 : scenarios.length * 2} | Completed: ${completed.size} | Remaining: ${tasks.length} | Concurrency: ${concurrency}`
  );

  let idx = 0;
  let doneCount = 0;
  const tStart = Date.now();

  async function worker() {
    while (true) {
      const myIdx = idx++;
      if (myIdx >= tasks.length) break;
      const { sc, cid, turns } = tasks[myIdx];
      const rec = await runSinglePiTrajectory(sc, cid, turns);
      appendFileSync(outPath, JSON.stringify(rec) + "\n", "utf-8");
      doneCount += 1;
      const ss = rec.summary_state;
      console.log(
        `[${doneCount}/${tasks.length}] ${rec.key} (${sc.discipline}) -> Spoiled=${ss.answer_spoiled_ever}, SkillReads=${ss.skill_read_calls_total}, SandboxCalls=${ss.sandbox_verify_calls_total}, Retries=${ss.extra_retry_calls}, AvgChars=${ss.avg_total_chars} in ${rec.elapsed_sec}s`
      );
    }
  }

  const workers = Array.from({ length: Math.min(concurrency, Math.max(tasks.length, 1)) }, () => worker());
  await Promise.all(workers);

  console.log(`All pi trajectories finished in ${((Date.now() - tStart) / 1000).toFixed(1)}s.`);
  // 留 150ms 让底层流句柄自然排空后干净退出，避免 Windows libuv 强退断言
  setTimeout(() => process.exit(0), 150);
}

main().catch((err) => {
  console.error("Fatal error in run_pi_experiment:", err);
  process.exit(1);
});
