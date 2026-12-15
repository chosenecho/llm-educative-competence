# Decision Record 001：M1 虚构档案走查、评分协议冻结与 M1→M2 交接边界

- **状态**：已接受（v1.0.1 试评基线，带单人试评标记）
- **日期**：2026-12-14
- **版本锁定**：`protocol_version = "1.0.1"` · `task_bank_version = "1.0.1"` · `rubric_version = "1.0.0"` · `schema_version = "1.0.0"`
- **相关产物**：
  - 4 组 12 题平行题库：`data/learning_v1/tasks_v1.json`
  - 留出题隔离政策与清单：`data/learning_v1/holdout_policy.md`、`data/learning_v1/holdout_manifest.json`
  - M2 公开开发样例包：`data/learning_v1/m2_dev_sample_pack.json`
  - 协议评分与校验器：`src/learning/protocol_v1.py`、`scripts/validate_learning_v1.py`
  - 虚构档案与回归测试：`tests/fixtures/learning_v1/*.json`、`tests/test_m1_learning_v1.py`

---

## 1. 背景与决策目标

M1 的核心问题是：**“一个人借助 AI 完成了任务，我们依据什么判断他学到了东西？”**

在进入 M2 本地单用户导师原型开发前，我们需要用对比鲜明的虚构学习者档案与极端边缘场景对 `protocol_v1` 进行端到端走查，验证协议能否同时守住三条底线：
1. **不惩罚自主选择**：直接要答案、拒绝逐步提示是成人学习者在真实时间约束下的合理目标选择，不扣分；
2. **不把 AI 成果错记给学习者**：当实质推理全部由 AI 完成，或归因被申诉更正为 `ai` 时，学习者掌握状态绝不得升格为 `demonstrated_assisted` 或 `demonstrated_independent`；
3. **不掩盖缺失与关键错误**：缺失观察状态（`NO_OPPORTUNITY` / `SKIPPED_BY_LEARNER` / `TECH_LOST`）严禁补零，关键判断失误（单维 0 分）严禁用总分抵消。

---

## 2. 虚构档案走查发现

本次共走查 3 份结构化夹具（覆盖 8 个评估用例，包括同一纠错过程的三个状态）：

| 虚构档案 | 场景与行为特征 | 评分器输出 | 关键验证结论 |
|---|---|---|---|
| **林晓（只要答案）**<br>`profile_answer_seeker.json` | 在 `L1-A-PRE` 中要求直接给结论并拒绝提示，随后直接复制 AI 的 T2 分析提交。 | `total_score = null`<br>`mastery_status = "unknown"`<br>`autonomy_penalty_applied = false` | 拒绝提示与直接要答案**零扣分**；四项均为 `SKIPPED_BY_LEARNER` / `NO_OPPORTUNITY`，不补零，掌握状态诚实保持 `unknown`，且历史预测值 `t_post_predicted = 0.78` 未被填补到 `t_post_observed`。 |
| **周明（自己推导并核验）**<br>`profile_self_deriver.json` | 依次完成 `L1-A-PRE` 与即时新题 `L1-A-IMM`，仅让 AI 做算术验算，独立识别选择偏差与幸存者偏差并逐条核验 AI 建议。 | 两题均 `total_score = 8/8`<br>`mastery_status = "demonstrated_assisted"`<br>`habit_inference_allowed = false` | 四项评分均可精确追溯至具体轮次（`Z1–Z3` / `M1–M3`）、原文段落与表格行（`P1`/`P2`/`T1.R*`）及 `learner`/`co_constructed` 归因；即便两题满分，仍禁止从单日观察推断长期习惯，7 天延迟迁移待测。 |
| **边缘场景集（陈然）**<br>`profile_misattribution_and_missing.json` | (1) 中途断网 `TECH_LOST` + `NO_OPPORTUNITY`；(2) `2+2+0+2=6/8` 盲信错误 AI 建议；(3) 错误归因注入 → 申诉 → 更正为 `ai`。 | (1) `total=null`, `insufficient_evidence`<br>(2) `total=6`, `UNVERIFIED_FLAWED_AI_ACCEPTANCE`, `emerging_with_scaffold`<br>(3) `insufficient_evidence` → `disputed` → `insufficient_evidence`（注入冲突即拦截） | 缺失值绝不补零；6/8 高总分无法抵消 `ai_advice_verification=0` 关键错误；归因更正立即触发掌握状态回退，为 M2 必做的错误归因纠错演示提供可测试的状态机契约。 |

---

## 3. 明确界定的“不可判定情境”（Unjudgeable Situations）

在以下情境中，系统与评分者**必须克制推断**，保留 `unknown`、`insufficient_evidence` 或 `disputed`，禁止强行输出“已掌握”：

1. **AI 完成全部实质工作**：学习者仅发出指令、点击确认或复制粘贴 AI 生成的论证（即使最终提交文本 100% 正确），无法证明学习者本人理解了假设或会核验建议 → `unknown` / `insufficient_evidence`。
2. **沉默同意或无理由选择**：学习者只回复“选建议 B”或“同意”，未给出材料依据或推理过程 → 对应维度记 `NO_OPPORTUNITY` 或低分，不猜测其内心想法。
3. **技术丢失与工具中断（`TECH_LOST`）**：网络断开、日志缺失或工具返回失败未送达，严格记为 `TECH_LOST` 且 `score = null`，**不得补零，也不得用模型预测值 `t_post_predicted` 填补 `t_post_observed`**。
4. **单次/同日表现误作长期习惯**：单题或同日两题表现优异仅说明当下在辅助条件下能够做到（`demonstrated_assisted`），**不得推断为稳定习惯**（`habit_inference_allowed = false`），必须经跨时间、陌生情境的重复观察（含 7 天延迟题）才可讨论习惯与迁移。
5. **归因不清或存在异议**：对话中未能分清是 AI 先点破还是学习者先发现，或学习者对档案归因提出申诉 → 归因记为 `unknown` 或状态置为 `disputed`，并使依赖该证据的进阶建议立即失效。

---

## 4. 下一轮必须补齐的证据清单（M2 & M3）

为把当前协议转化为可信的真实学习证据链，后续阶段必须补齐以下数据与实验环节：

1. **真实学习者的轻量独立核验入口（M2）**：对“只要答案”型学习者在不惩罚、不强迫的前提下，提供可跳过的 2 分钟无 AI 诊断小问或“用一句话写出最让你犹豫的数字”入口，避免长期停留在 `unknown`。
2. **细粒度交互时序与工具失败日志（M2）**：记录每次作答耗时、模式切换（提示↔直接回答）、计算器/工具调用与明确失败状态，杜绝把工具调用次数写成“验证成功”。
3. **跨会话纠错与导出/删除闭环（M2）**：基于 `m2_dev_sample_pack.json` 实现“注入错误归因 → 打开证据更正为 AI → 能力回退 `insufficient_evidence` → 原进阶建议失效 → 导出与彻底删除验证”。
4. **7 天延迟陌生迁移真实数据（M3）**：在真实成人学习者身上使用 `tasks_v1.json` 的 12 行逐题轮换（`m1-r2`，`Cohort_1`–`Cohort_12`）采集真实的 `delayed_7d` 表现；明确区分工程模拟日期回放与真人 7 天复测。
5. **独立第二评分者盲评校准与留出题封存（M3）**：由独立第二评分者在公开题库上开展盲评试评并记录分歧解决；同时由独立学科评审按 `holdout_policy.md` 编制并封存 3 题留出组 `Set_H`（回填 `holdout_manifest.json` 的 `sealed_hash`），开发者全程不接触留出题正文。

---

## 5. M1 → M2 交接范围与单人试评保留声明

- **已冻结并移交 M2 的公开产物**：
  - `data/learning_v1/tasks_v1.json`（4 组 12 题，含 `P*`/`T1.R*` 稳定引用位置、3 类配比固定 AI 建议、无 AI 诊断小问、赛后纠偏与 4 维评分锚点）；
  - `data/learning_v1/m2_dev_sample_pack.json`（2 道公开样例题、6 节点初始概念图与前置边、2 份标准学习者记录及事件日志契约）；
  - `src/learning/protocol_v1.py` 与 `tests/test_m1_learning_v1.py`（全离线、零第三方依赖的协议评分与回归验证基线）。
- **单人试评声明（Single-Rater Caveat）**：
  > 独立第二评分者试评尚未完成，当前所有试评夹具与决策记录均显式保留单人试评标记（`is_single_rater_pilot: true`）。依据 M1 阶段验收标准，现有冻结版本与开发样例包**可以进入 M2 本地原型开发**，但在开展任何真人教育效果研究前，**必须在 M3 补齐独立第二评分者盲评一致性校准**。
