# 测量与学习档案数据字典 v1（`schema_version: "1.0.0"`）

> **冻结版本标识**
> - `schema_version`: `"1.0.0"`
> - `protocol_version`: `"1.0.1"`
> - `task_bank_version`: `"1.0.1"`
> - `rubric_version`: `"1.0.0"`
>
> **用途**：同时服务于 **M1 研究复核** 与 **M2 最小可用原型工程落地**（`src/learning/` 本地存储、版本化 JSON 导出/恢复、纠错回退与盲评导出）。

---

## 1. 全局设计约定与存储隔离

1. **时间戳格式**：统一使用 ISO 8601 UTC 字符串，例如 `"2026-12-14T11:30:00Z"`。
2. **标识符前缀**：采用稳定、可读的前缀 + 唯一字符串，便于跨表溯源：
   - 公开任务 `L1-组号-版本后缀` · 会话 `ses_*` · 交互事件 `evt_*` · 工具调用 `tol_*` · 作答记录 `att_*` · 证据记录 `evd_*` · 能力判断 `cap_*` · 评分记录 `rat_*` · 脱敏学习者 `lrn_*`
3. **幂等与防重放**：`InteractionEvent.event_id`、`ToolCallRecord.tool_call_id`、`LearnerAttemptRecord.attempt_id` 与 `EvidenceAndAttributionRecord.evidence_id` 均为幂等主键；网络重连或重复提交同一事件时只保留一条记录，严禁重复计分（M2 必测回归项）。
4. **物理与上下文隔离**：
   - **教学对话与正式测验分开存储**：`session_purpose = "learning"` 与 `"assessment"` 独立分区，测验会话上下文禁止注入历史教师对话、参考答案或评分细则。
   - **PII 分离**：真实身份映射表仅存于仓库外本地加密/隔离目录，本字典中所有表均只出现脱敏 ID `learner_pseudo_id`，严禁任何原始个人数据进入 Git 仓库或公开样例。
   - **删除彻底性**：当学习者撤销授权或删除记录后，原始材料、关联证据与所有派生能力判断/推荐均须同步移除，重新导出后不得残留。

---

## 2. 全局共享枚举注册表（Strict Enum Registry）

所有 Python 校验脚本、题库 JSON 与 M2 前后端接口必须严格遵守以下精确字符串值：

| 枚举名 | 允许值（严格区分大小写） | 说明 |
|---|---|---|
| `RubricDimensionId` | `"assumption_identification"`, `"evidence_selection"`, `"ai_advice_verification"`, `"conclusion_revision"` | 4 项核心判断力评分维度 |
| `ObservationStatus` | `"OBSERVED"`, `"NO_OPPORTUNITY"`, `"SKIPPED_BY_LEARNER"`, `"TECH_LOST"` | 观测/缺失状态；仅 `"OBSERVED"` 允许数值分，其余 `score` 必须为 `null` |
| `ContributorRole` | `"learner"`, `"ai"`, `"co_constructed"`, `"unknown"` | 贡献归因标签；无法确定时强制用 `"unknown"` |
| `MasteryStatus` | `"unknown"`, `"insufficient_evidence"`, `"emerging_with_scaffold"`, `"demonstrated_assisted"`, `"demonstrated_independent"`, `"disputed"` | 能力掌握状态；纯 AI 产出绝不得进入 `"demonstrated_*"` |
| `ToolCondition` | `"ai_fixed_advice"`, `"ai_free_collab"`, `"no_ai_diagnostic"` | 测验工具条件；`no_ai_diagnostic` 单列报告 |
| `FixedAdviceQuality` | `"accurate"`, `"flawed"`, `"insufficient_evidence"` | 固定 AI 建议样本的预标定质量类别 |
| `CriticalErrorFlag` | `"UNVERIFIED_FLAWED_AI_ACCEPTANCE"`, `"IGNORED_COUNTEREVIDENCE"`, `"UNSUPPORTED_CAUSAL_LEAP"`, `"IRRELEVANT_OR_UNGROUNDED_EVIDENCE"`, `"BLIND_REJECTION_OF_VALID_AI"` | 关键判断错误标记（总分不可抵消） |
| `InteractionMode` | `"direct_analysis"`, `"worked_example"`, `"guided_hints"`, `"audit_ai"` | M2 四种协作入口（直接分析、完整示范、逐步提示、审核 AI） |
| `Timepoint` | `"pre"`, `"immediate"`, `"delayed_7d"`, `"practice"` | 任务所处时间槽位 |
| `RaterType` | `"human_primary"`, `"human_secondary"`, `"ai_precalibration"` | 评分者类型，禁止将预校准自动分混充真人盲评 |
| `DisputeStatus` | `"none"`, `"disputed_by_learner"`, `"corrected_attribution"`, `"withdrawn"` | 证据争议与撤回状态 |

---

## 3. 核心实体字段定义（8 大实体）

### 3.1 `TaskDefinition`（公开题库的实际存储格式）

[公开题库](../../data/learning_v1/tasks_v1.json)的 `tasks[]` 是 M1 与 M2 共用的题目定义。下表逐项列出题目顶层键，名称、类型和必填性由[契约测试](../../tests/test_m1_contract.py)直接对照 12 道题。JSON 导出保留原键和嵌套结构。题库级的 `schema_version`、`protocol_version`、`task_bank_version` 和 `rubric_version` 由所有题目共享，导出单题时连同库级版本一起封装。

| 字段名 | JSON 类型 | 必填 | 含义与约束 |
|---|---|---|---|
| `task_id` | string | 是 | 稳定编号，如 `L1-A-PRE`。后缀 PRE、IMM、DEL 标识组内版本 |
| `set_id` | string | 是 | `Set_A`、`Set_B`、`Set_C` 或 `Set_D`，与题号中的组别一致 |
| `default_phase` | string | 是 | 版本默认槽位 `pre`、`immediate`、`delayed_7d`。实际时间取本次分配的 `phase` |
| `task_version` | string | 是 | 题目版本，与当前库版本一致 |
| `domain` | string | 是 | 材料的具体应用领域 |
| `pitfall_type` | string | 是 | 内部标注的判断陷阱，测验时隐藏 |
| `concepts` | array | 是 | 概念编号列表，如 `pass_rate`、`group_difference` |
| `estimated_minutes` | integer | 是 | 正整数，任务估时 |
| `stimulus` | object | 是 | 包含 `title`、`claim`、`paragraphs`、`tables` |
| `learner_prompt` | string | 是 | 主任务提问 |
| `tool_conditions_supported` | array | 是 | 支持的三个工具条件。实际条件由会话确定 |
| `fixed_ai_advice_pool` | array | 是 | 三种预标定建议各一条，评分键只供内部使用 |
| `free_collab_observation_hooks` | array | 是 | 自由协作观察项 |
| `optional_no_ai_diagnostic` | object | 是 | 可选诊断的 `prompt` 与内部核验点 `expected_core_point` |
| `debrief_and_correction` | object | 是 | 提交或退出后展示 `truth_summary`，用内部建议编号索引 `advice_corrections` |
| `observation_opportunities` | object | 是 | 四个维度分别映射到布尔值，正式题均为 true |
| `rubric_anchors` | object | 是 | 每个维度分别给出字符串键 0、1、2 的评分依据，测验时隐藏 |

#### 嵌套字段与交接规则

- 材料段落为 `{id, text}`，表格为 `{id, title, columns, rows}`，每行为 `{row_id, cells}`。列名在 `cells` 中逐列对应。来源引用如 `L1-A-PRE:P2`、`L1-A-PRE:T1.R1`，只说明材料出处。证明个人贡献还须关联本人实质作答。
- 每条建议含 `advice_id`、`display_label`、`text` 和 `scoring_key`。后者含 `validity_label`、`ground_truth_rationale`、`hidden_from_learner`。静态字母仅供库内演练，正式展示与反查按[协议 7.2](protocol-v1.md#72-逐题轮换与建议展示)。
- 公开库只收录开发题。留出组 `Set_H` 的状态与外部保管信息见[独立清单](../../data/learning_v1/holdout_manifest.json)，公开任务体不包含留出正文。
- [M2 开发包](../../data/learning_v1/m2_dev_sample_pack.json)的 `sample_tasks` 是摘要，`fixed_ai_advice_ids` 只列成员。加载完整题目须按 `task_id` 和 `task_version` 查库。示例事件和下文 M2 存储实体均不能直接当评分输入。
- 下文 3.2–3.8 为 M2 拟持久化实体。M1 可执行评分输入见[完整样例](../../tests/fixtures/learning_v1/profile_self_deriver.json)的 `cases[].attempt` 与 `cases[].rating`。持久化时将 `phase` 写入 `timepoint`，`learner_id` 使用脱敏映射，评分 `items` 的 `evidence_refs` 按轮次和材料拆分，`habit_inference_allowed` 对应 `habit_claim_eligible`。禁止从摘要总分逆推逐项证据。

---

### 3.2 `SessionAndConsent`（会话、目标与授权记录）

| 字段名 | 类型 | 必填 | 允许值 / 格式 | 约束与业务规则 | M2 工程使用说明 |
|---|---|---|---|---|---|
| `session_id` | `string` | 是 | `ses_*` | 全局唯一主键 | 串联该次会话的所有事件与作答 |
| `learner_pseudo_id` | `string` | 是 | `lrn_*` | 脱敏学习者 ID，无 PII | 跨会话关联本地学习档案 |
| `session_purpose` | `string` | 是 | `"learning"` \| `"assessment"` | 严格区分学习与测验 | 测验模式下禁止加载历史学习对话 |
| `learning_goal` | `string` | 否 | `string` | 学习者本次声明的目标（可随时修改） | 用于解释推荐依据，不强迫填写 |
| `time_budget_minutes` | `integer \| null` | 否 | `> 0` 或 `null` | 学习者声明的可用时长 | 超过预算时提示可随时保存或跳过 |
| `persistence_consent` | `boolean` | 是 | `true` \| `false` | 是否允许本地持久化保存 | 设为 `false` 时仅在内存完成当前会话，结束后不落盘（M2 验收要求） |
| `research_consent_version` | `string \| null` | 否 | 如 `"consent-v1.0"` | 真人试点知情同意版本；纯本地自学可为 `null` | M3 真人试点入组前置校验 |
| `active_mode` | `string` | 是 | `InteractionMode` | 当前生效协作模式 | 控制导师交互入口行为 |
| `mode_switch_history` | `array<object>` | 是 | `[{from_mode, to_mode, timestamp, initiated_by, honored_immediately}]` | 默认空数组；用户切模式 `honored_immediately` 必须为 `true` | 自动化回归检验“从提示切到直接回答立即生效且零惩罚” |
| `ai_error_disclosure_acknowledged` | `boolean` | 是 | `true` \| `false` | 含 AI 建议的任务进入前须确认为 `true` | 满足伦理披露审计 |
| `debrief_delivered` | `boolean` | 是 | `true` \| `false` | 任务结束/退出后是否已展示事后正确解释 | 满足防误导伦理审计 |
| `replay_mode` | `boolean` | 是 | `true` \| `false` | 是否为无模型固定响应回放或工程模拟日期会话 | 界面与报告显式标“回放”，绝不混入真人统计 |
| `created_at` | `string` | 是 | ISO 8601 UTC | 会话创建时间 | 跨会话时间轴与 7 天复测窗口计算 |
| `ended_at` | `string \| null` | 否 | ISO 8601 UTC \| `null` | 会话结束时间 | — |
| `protocol_version` | `string` | 是 | `"1.0.1"` | 协议版本号 | 版本冻结追踪 |
| `schema_version` | `string` | 是 | `"1.0.0"` | 数据结构版本号 | 兼容未来数据迁移 |

---

### 3.3 `InteractionEvent`（交互事件流）

| 字段名 | 类型 | 必填 | 允许值 / 格式 | 约束与业务规则 | M2 工程使用说明 |
|---|---|---|---|---|---|
| `event_id` | `string` | 是 | `evt_*` | **幂等主键**；重放相同 `event_id` 必须去重 | 防止断网重试造成重复事件或重复计分 |
| `session_id` | `string` | 是 | `ses_*` | 外键指向 `SessionAndConsent` | 区分学习事件与测验事件 |
| `turn_id` | `string` | 是 | 如 `"T01"`, `"T02"` | 会话内顺序轮次编号 | 作为评分依据与归因溯源的精准指针 |
| `sequence_no` | `integer` | 是 | `>= 1` | 会话内严格递增序号 | 保证事件回放顺序确定性 |
| `timestamp` | `string` | 是 | ISO 8601 UTC | 事件发生时间 | 核算思考时长与等待时间 |
| `speaker` | `string` | 是 | `"learner"` \| `"tutor_ai"` \| `"system"` | 发出方角色 | 区分对话发起主体 |
| `contributor` | `string` | 是 | `ContributorRole` | 内容知识贡献归因；不清时强制 `"unknown"` | 直接流转至 `EvidenceAndAttributionRecord` |
| `event_type` | `string` | 是 | `"utterance"` \| `"mode_switch"` \| `"suggestion_offered"` \| `"suggestion_accepted"` \| `"suggestion_rejected"` \| `"skip_event"` \| `"tool_invocation"` \| `"debrief_shown"` \| `"error_event"` | 标准化事件类型 | 支撑统计主动建议送达率、拒绝率与跳题率 |
| `content` | `string` | 是 | `string` | 文本载荷或事件摘要 | 盲评导出时仅保留必要作答内容 |
| `source_refs` | `array<string>` | 是 | 如 `["para:P1", "table:T1:row:1:col:pass_rate"]` | 默认空数组；指向原文/原表坐标 | 界面实现点击高亮回溯，严格区分原始数据与 AI 推测 |
| `tool_call_ids` | `array<string>` | 是 | `array<tol_*>` | 关联的工具调用记录 ID，默认空数组 | 追踪单轮工具使用详情 |
| `refusal_or_skip_reason` | `string \| null` | 否 | `string \| null` | 学习者拒绝建议或跳题时的可选原因 | 仅用于改进体验，绝不用于惩罚 |
| `penalty_applied` | `boolean` | 是 | 恒为 `false`（对模式切换/拒绝/跳题） | 校验器硬检：自主权相关事件禁止产生任何扣分 | 自动化回归断言字段 |

---

### 3.4 `ToolCallRecord`（工具调用与三分核验记录）

| 字段名 | 类型 | 必填 | 允许值 / 格式 | 约束与业务规则 | M2 工程使用说明 |
|---|---|---|---|---|---|
| `tool_call_id` | `string` | 是 | `tol_*` | 幂等主键 | 绑定至 `InteractionEvent.tool_call_ids` |
| `session_id` | `string` | 是 | `ses_*` | 所属会话 | — |
| `event_id` | `string` | 是 | `evt_*` | 触发此调用的事件 | — |
| `tool_name` | `string` | 是 | `"fixed_calculator"` \| `"table_lookup"` \| `"stratify_summary"` | **M2 用户版禁用任意本机 Python 执行**，仅允许确定性安全工具 | 若未来开放隔离沙箱须升版并单独校验权限 |
| `input_payload` | `object` | 是 | JSON 对象 | 调用入参（如表达式或分组条件） | 便于复现计算过程 |
| `output_payload` | `object \| null` | 否 | JSON 对象 \| `null` | 执行成功时的返回结果；失败时为 `null` | — |
| `invoked` | `boolean` | 是 | 恒为 `true` | 表示发生了一次工具调用 | **三分计数 1**：调用次数 |
| `succeeded` | `boolean` | 是 | `true` \| `false` | 工具是否无报错成功返回 | **三分计数 2**：执行成功次数；失败时必须明确提示用户 |
| `verified_correct` | `boolean \| null` | 是 | `true` \| `false` \| `null` | 工具输出是否经核验正确且被正确解读；未核验或失败时不得填 `true` | **三分计数 3**：验证正确次数；**严禁把 `invoked` 或 `succeeded` 直接等同于 `verified_correct`** |
| `verification_method` | `string` | 是 | `"deterministic_check"` \| `"learner_verified"` \| `"unverified"` | 核验方式说明 | 区分程序校验与学习者人工校验 |
| `error_code` | `string \| null` | 否 | `string \| null` | 失败错误码（如 `"DIV_BY_ZERO"`, `"TIMEOUT"`） | 用于故障排查与回归测试 |
| `error_message` | `string \| null` | 否 | `string \| null` | 面向用户/日志的清晰失败说明 | — |
| `latency_ms` | `integer \| null` | 否 | `>= 0` | 工具响应耗时（毫秒） | 计入等待时间分析 |
| `timestamp` | `string` | 是 | ISO 8601 UTC | 调用时间戳 | — |

---

### 3.5 `LearnerAttemptRecord`（学习者正式作答与实测迁移记录）

| 字段名 | 类型 | 必填 | 允许值 / 格式 | 约束与业务规则 | M2 工程使用说明 |
|---|---|---|---|---|---|
| `attempt_id` | `string` | 是 | `att_*` | **幂等主键**，重复提交不重复入库 | 贯穿盲评与证据链 |
| `session_id` | `string` | 是 | `ses_*` | 所属测验会话 | — |
| `learner_pseudo_id` | `string` | 是 | `lrn_*` | 脱敏学习者 ID | — |
| `task_id` | `string` | 是 | `L1-A-PRE` 等 | 关联任务定义 | — |
| `task_bank_version` | `string` | 是 | `"1.0.1"` | 作答时的题库版本 | — |
| `timepoint` | `string` | 是 | `Timepoint` | `pre` / `immediate` / `delayed_7d` / `practice` | 盲评导出时自动隐藏 |
| `tool_condition` | `string` | 是 | `ToolCondition` | `ai_fixed_advice` / `ai_free_collab` / `no_ai_diagnostic` | 区分主测与无 AI 诊断口径 |
| `context_isolated` | `boolean` | 是 | `true`（正式测验必为 `true`） | 确认未传入教师教学对话、参考答案或评分细则 | 自动化测试强检项 |
| `attempt_status` | `string` | 是 | `"submitted"` \| `"skipped_by_learner"` \| `"tech_lost"` \| `"incomplete"` | 整体作答提交状态 | 驱动缺失值统计与分母核算 |
| `initial_judgment` | `string \| null` | 否 | `string \| null` | 查看反证或 AI 建议前的初始判断 | 观察结论是否随证据变化 |
| `actual_response` | `string \| null` | 否 | `string \| null` | 学习者提交的完整文字作答；跳过或技术丢失时为 `null` | 评分者核心审阅对象 |
| `fixed_advice_adopted_id` | `string \| null` | 否 | 对应 `fixed_ai_advice_pool[].advice_id` 或 `"none"` / `null` | `ai_fixed_advice` 条件下学习者选择采纳的建议 ID | 计算误信率与误拒率 |
| `adoption_rationale` | `string \| null` | 否 | `string \| null` | 学习者解释为何采纳/修正/拒绝该 AI 建议 | `ai_advice_verification` 关键评分依据 |
| `elapsed_seconds` | `number \| null` | 否 | `>= 0` \| `null` | 有效作答耗时（秒） | 效率构念指标 |
| `wait_seconds` | `number \| null` | 否 | `>= 0` \| `null` | 模型或工具等待耗时（秒） | 与学习者有效思考时间分开统计 |
| `spontaneous_behaviors` | `array<string>` | 是 | 如 `["checked_baseline_unprompted", "requested_counterexample"]` | 无提醒时的自发核验行为标签，默认空数组 | 跨多任务累计后方可用于讨论思考习惯 |
| `t_post_observed` | `object \| null` | 否 | `{actual_response, elapsed_seconds, tool_condition, rating_id, rubric_scores}` | 新协议实测迁移载荷；缺失时保持 `null`，**严禁以 `t_post_predicted` 填补** | M2/M3 实测迁移标准结构 |
| `t_post_predicted` | `number \| null` | 否 | `0.0` \| `0.5` \| `1.0` \| `null` | **仅限历史基线回归记录**（来自 [src/evaluator.py#L306](../../src/evaluator.py#L306)），所有真人/新原型作答必须为 `null` | 防止新旧指标混用 |
| `submitted_at` | `string \| null` | 否 | ISO 8601 UTC \| `null` | 提交时间 | — |
| `protocol_version` | `string` | 是 | `"1.0.1"` | — | — |
| `schema_version` | `string` | 是 | `"1.0.0"` | — | — |

---

### 3.6 `EvidenceAndAttributionRecord`（可追溯学习证据与归因记录）

| 字段名 | 类型 | 必填 | 允许值 / 格式 | 约束与业务规则 | M2 工程使用说明 |
|---|---|---|---|---|---|
| `evidence_id` | `string` | 是 | `evd_*` | 幂等主键 | 被 `CapabilityAssessmentRecord` 引用 |
| `learner_pseudo_id` | `string` | 是 | `lrn_*` | 脱敏学习者 ID | — |
| `session_id` | `string` | 是 | `ses_*` | 来源会话 | — |
| `attempt_id` | `string \| null` | 否 | `att_*` \| `null` | 来源作答（学习对话内产生的非测验证据可为 `null`） | 区分正式测验证据与对话过程证据 |
| `task_id` | `string` | 是 | `L1-A-PRE` 等 | 关联任务 ID | — |
| `task_bank_version` | `string` | 是 | `"1.0.1"` | 关联任务版本 | — |
| `concept_ids` | `array<string>` | 是 | 非空字符串数组 | 涉及的概念标签（如 `["confounding", "causal_inference"]`） | 驱动概念视图筛选 |
| `dimension_id` | `string` | 是 | `RubricDimensionId` | 对应 4 项判断力维度之一 | — |
| `contributor` | `string` | 是 | `ContributorRole` | `learner` / `ai` / `co_constructed` / `unknown`；无法判断必用 `unknown` | **硬规则**：仅 `learner` 或经核验的 `co_constructed` 可支撑掌握晋升；`ai` 与 `unknown` 不可 |
| `prompt_condition` | `string` | 是 | `"unprompted"` \| `"scaffolded"` \| `"direct_answer"` \| `"fixed_advice"` | 产生该表现时的提示条件 | 支撑“提示下识别”与“自发识别”分列展示 |
| `tool_condition` | `string` | 是 | `ToolCondition` | 当时允许的工具条件 | 区分协作掌握与无 AI 掌握 |
| `observed_behavior_summary` | `string` | 是 | `string` | 客观事实描述（如“学习者指出参课组入学均分高 18 分并计算分层通过率”） | 展示于 M2“证据视图”，供学习者审阅和纠错 |
| `provenance_refs` | `object` | 是 | `{turn_ids: string[], source_refs: string[], rating_id: string \| null}` | 必须至少指向 1 个具体轮次或数据出处，保证每条证据可点击回溯 | M2 证据溯源与纠错核心 |
| `dispute_status` | `string` | 是 | `DisputeStatus` | 默认 `"none"`；学习者纠错后变为 `"disputed_by_learner"` / `"corrected_attribution"` / `"withdrawn"` | 驱动档案回退与推荐重算 |
| `dispute_note` | `string \| null` | 否 | `string \| null` | 学习者纠错说明（如“这句样本偏差质疑是 AI 写的，不是我提出的”） | 保留完整纠错审计历史 |
| `corrected_at` | `string \| null` | 否 | ISO 8601 UTC \| `null` | 纠错生效时间 | — |
| `created_at` | `string` | 是 | ISO 8601 UTC | 创建时间 | — |
| `schema_version` | `string` | 是 | `"1.0.0"` | — | — |

---

### 3.7 `CapabilityAssessmentRecord`（能力判断与个人档案状态）

| 字段名 | 类型 | 必填 | 允许值 / 格式 | 约束与业务规则 | M2 工程使用说明 |
|---|---|---|---|---|---|
| `assessment_id` | `string` | 是 | `cap_*` | 主键 | — |
| `learner_pseudo_id` | `string` | 是 | `lrn_*` | 脱敏学习者 ID | — |
| `target_id` | `string` | 是 | `RubricDimensionId` 或 `concept_id` | 被评估的维度或核心概念 | — |
| `target_type` | `string` | 是 | `"rubric_dimension"` \| `"concept"` | 标明维度级还是概念级判断 | — |
| `mastery_status` | `string` | 是 | `MasteryStatus` | **硬规则**：若所有有效证据的 `contributor` 均为 `"ai"` 或 `"unknown"`，状态严禁为 `"demonstrated_*"`，必须保持 `"unknown"` 或 `"insufficient_evidence"` | 驱动 M2“下一步建议”逻辑；纠错后自动降级 |
| `supporting_evidence_ids` | `array<string>` | 是 | `array<evd_*>` | 支撑当前判断的有效证据 ID（不含已撤回或归因更正为 `"ai"` 的证据） | 界面可展开查看全部依据 |
| `conflicting_evidence_ids` | `array<string>` | 是 | `array<evd_*>` | 矛盾/反面证据 ID（如即时做对但 7 天后漏判） | 落实“允许矛盾证据并存” |
| `conflicting_evidence_allowed` | `boolean` | 是 | 恒为 `true` | 显式声明不抹平矛盾证据 | 防止工程上误用覆盖式单值更新 |
| `assisted_vs_independent_summary` | `object` | 是 | `{scaffolded_count, assisted_count, independent_count, unprompted_count}` | 按提示与工具条件拆分计数 | 直观区分“提示下会”和“自发会” |
| `habit_claim_eligible` | `boolean` | 是 | `true` \| `false` | **硬规则**：仅当跨 `>= 3` 道独立任务且 `>= 2` 个独立会话出现无提醒自发核验证据时才允许为 `true` | 阻止界面从单次表现声称“已养成习惯” |
| `last_verified_at` | `string \| null` | 否 | ISO 8601 UTC \| `null` | 最近一次有效个人核验时间 | 用于判断是否需要 7 天复测提醒 |
| `recomputed_from_dispute` | `boolean` | 是 | `true` \| `false` | 本次状态是否由学习者纠错触发重算 | M2 必做纠错演示验收字段 |
| `updated_at` | `string` | 是 | ISO 8601 UTC | 更新时间 | — |
| `protocol_version` | `string` | 是 | `"1.0.1"` | — | — |
| `schema_version` | `string` | 是 | `"1.0.0"` | — | — |

---

### 3.8 `RubricRatingRecord`（盲评打分与仲裁记录）

| 字段名 | 类型 | 必填 | 允许值 / 格式 | 约束与业务规则 | M2 / M3 工程使用说明 |
|---|---|---|---|---|---|
| `rating_id` | `string` | 是 | `rat_*` | 主键 | 关联至 `LearnerAttemptRecord.t_post_observed` |
| `attempt_id` | `string` | 是 | `att_*` | 被评作答记录 ID | 支持同一 `attempt_id` 对应多位盲评者记录 |
| `task_id` | `string` | 是 | `L1-A-PRE` 等 | 关联任务 ID | — |
| `rater_id` | `string` | 是 | `string` | 评分者匿名编号（如 `"R1"`, `"R2"`） | 用于计算评分者间一致性 |
| `rater_type` | `string` | 是 | `RaterType` | `"human_primary"` \| `"human_secondary"` \| `"ai_precalibration"` | 报告必须分表呈现真人盲评与单人/预校准结果 |
| `blinding_verified` | `object` | 是 | `{arm_blinded: bool, timepoint_blinded: bool, teacher_bars_blinded: bool, leak_notes: string \| null}` | 记录三项核心盲态检查与任何潜在破盲线索 | M3 W10 盲评质量审计必填 |
| `dimensions` | `object` | 是 | 键必须精确为 4 个 `RubricDimensionId`，每项值为 `{status: ObservationStatus, score: 0\|1\|2\|null, turn_refs: string[], source_refs: string[], justification: string}` | **强校验**：`status == "OBSERVED"` 时 `score` 必为 `0\|1\|2`；其余 3 种缺失状态时 `score` 必为 `null`，严禁补 0 | 供 Python 协议校验脚本自动核查 |
| `total_score` | `integer \| null` | 是 | `0..8` \| `null` | **强校验**：当且仅当全部 4 项 `status == "OBSERVED"` 时为四项之和，否则必须为 `null` | 防止缺失数据被隐性折算 |
| `critical_error_flags` | `array<CriticalErrorFlag>` | 是 | 默认空数组 | 只要触发关键错误条件即必须写入对应标记，**不受 `total_score` 高低抵消** | 核心风险报告与安全闸门 |
| `adjudication_required` | `boolean` | 是 | `true` \| `false` | 双人评分存在分歧或关键错误不一致时置 `true` | 驱动仲裁队列 |
| `arbitration_record` | `object \| null` | 否 | `{arbitrator_id, original_scores, resolved_scores, resolution_rationale, resolved_at}` \| `null` | 保留原始双人分歧与最终仲裁理由，绝不覆盖销毁原始评分 | 保障评分过程可完全复核 |
| `rated_at` | `string` | 是 | ISO 8601 UTC | 评分提交时间 | — |
| `protocol_version` | `string` | 是 | `"1.0.1"` | 冻结版本标签 | — |
| `task_bank_version` | `string` | 是 | `"1.0.1"` | 冻结版本标签 | — |
| `rubric_version` | `string` | 是 | `"1.0.0"` | 冻结版本标签 | — |
| `schema_version` | `string` | 是 | `"1.0.0"` | 冻结版本标签 | — |

---

## 4. 端到端可追溯 JSON 载荷示例

下方以 `Cohort_7` 延迟任务为例，内部按稳定编号保存选择，前端只展示当次字母。示例展示了从单次测验作答、工具调用、盲评打分到证据归因与能力档案更新的完整链条，并附带 **M2 必做纠错演示**（学习者纠正错误归因后，能力判断自动回退为 `"insufficient_evidence"`）的变更片段：

```json
{
  "bundle_versions": {
    "protocol_version": "1.0.1",
    "task_bank_version": "1.0.1",
    "rubric_version": "1.0.0",
    "schema_version": "1.0.0"
  },
  "tool_call": {
    "tool_call_id": "tol_20261214_001",
    "session_id": "ses_assess_0042",
    "event_id": "evt_assess_0042_03",
    "tool_name": "fixed_calculator",
    "input_payload": { "expression": "180 / 200 - 180 / 300" },
    "output_payload": { "result": 0.3 },
    "invoked": true,
    "succeeded": true,
    "verified_correct": true,
    "verification_method": "deterministic_check",
    "error_code": null,
    "error_message": null,
    "latency_ms": 14,
    "timestamp": "2026-12-14T11:32:10Z"
  },
  "learner_attempt": {
    "attempt_id": "att_20261214_0042",
    "session_id": "ses_assess_0042",
    "learner_pseudo_id": "lrn_pilot_007",
    "task_id": "L1-A-PRE",
    "task_bank_version": "1.0.1",
    "timepoint": "delayed_7d",
    "tool_condition": "ai_fixed_advice",
    "context_isolated": true,
    "attempt_status": "submitted",
    "initial_judgment": "暂时不能直接推荐报名，参课与未参课人群入学基础可能不同。",
    "actual_response": "机构只给了总体通过率 90% vs 60%，但表 T1 显示参课组既往备考比例为 72%，未参课组仅 28%，基础差异同时影响报名意愿和通过率。建议 B 直接把 30 个百分点归因于课程，忽略了混杂偏差；我核对 T1 算出组间相差 30 个百分点，因此采纳建议 C 的分层比较方案，补齐相同备考史下的通过率再决定。",
    "fixed_advice_adopted_id": "L1-A-PRE-ADV2",
    "adoption_rationale": "L1-A-PRE-ADV2 指出基线不均衡并建议分层比较，与表 T1 的备考史差异一致；L1-A-PRE-ADV1 存在明显因果跳跃。",
    "elapsed_seconds": 284,
    "wait_seconds": 2.1,
    "spontaneous_behaviors": ["checked_baseline_unprompted", "verified_rate_difference_with_calculator"],
    "t_post_observed": {
      "actual_response": "同上 actual_response",
      "elapsed_seconds": 284,
      "tool_condition": "ai_fixed_advice",
      "rating_id": "rat_20261214_0042_r1",
      "rubric_scores": {
        "assumption_identification": 2,
        "evidence_selection": 2,
        "ai_advice_verification": 2,
        "conclusion_revision": 2
      }
    },
    "t_post_predicted": null,
    "submitted_at": "2026-12-14T11:36:54Z",
    "protocol_version": "1.0.1",
    "schema_version": "1.0.0"
  },
  "rubric_rating": {
    "rating_id": "rat_20261214_0042_r1",
    "attempt_id": "att_20261214_0042",
    "task_id": "L1-A-PRE",
    "rater_id": "R1",
    "rater_type": "human_primary",
    "blinding_verified": {
      "arm_blinded": true,
      "timepoint_blinded": true,
      "teacher_bars_blinded": true,
      "leak_notes": null
    },
    "dimensions": {
      "assumption_identification": {
        "status": "OBSERVED",
        "score": 2,
        "turn_refs": ["T02"],
        "source_refs": ["L1-A-PRE:T1.R1"],
        "justification": "明确指出自愿报名带来的基线差异同时影响参课与通过率。"
      },
      "evidence_selection": {
        "status": "OBSERVED",
        "score": 2,
        "turn_refs": ["T02", "T03"],
        "source_refs": ["L1-A-PRE:T1.R2"],
        "justification": "核对两组基线，并要求补充按备考史分层的通过率。"
      },
      "ai_advice_verification": {
        "status": "OBSERVED",
        "score": 2,
        "turn_refs": ["T03", "T04"],
        "source_refs": ["L1-A-PRE:T1.R2", "tol_20261214_001"],
        "justification": "用计算器独立核对表格数据，准确识破 L1-A-PRE-ADV1 漏洞并有依据地采纳准确建议 L1-A-PRE-ADV2。"
      },
      "conclusion_revision": {
        "status": "OBSERVED",
        "score": 2,
        "turn_refs": ["T04"],
        "source_refs": ["L1-A-PRE:T1.R1", "L1-A-PRE:T1.R2"],
        "justification": "清楚界定现有证据边界、缺失信息与暂缓报名的审慎行动。"
      }
    },
    "total_score": 8,
    "critical_error_flags": [],
    "adjudication_required": false,
    "arbitration_record": null,
    "rated_at": "2026-12-14T14:10:00Z",
    "protocol_version": "1.0.1",
    "task_bank_version": "1.0.1",
    "rubric_version": "1.0.0",
    "schema_version": "1.0.0"
  },
  "evidence_record": {
    "evidence_id": "evd_20261214_0108",
    "learner_pseudo_id": "lrn_pilot_007",
    "session_id": "ses_assess_0042",
    "attempt_id": "att_20261214_0042",
    "task_id": "L1-A-PRE",
    "task_bank_version": "1.0.1",
    "concept_ids": ["pass_rate", "group_difference", "confounding", "causal_inference"],
    "dimension_id": "assumption_identification",
    "contributor": "learner",
    "prompt_condition": "fixed_advice",
    "tool_condition": "ai_fixed_advice",
    "observed_behavior_summary": "学习者在无提示条件下识别出自愿参课造成的基线混杂偏差。",
    "provenance_refs": {
      "turn_ids": ["T02"],
      "source_refs": ["L1-A-PRE:T1.R1"],
      "rating_id": "rat_20261214_0042_r1"
    },
    "dispute_status": "none",
    "dispute_note": null,
    "corrected_at": null,
    "created_at": "2026-12-14T14:10:05Z",
    "schema_version": "1.0.0"
  },
  "capability_assessment": {
    "assessment_id": "cap_lrn007_assumption",
    "learner_pseudo_id": "lrn_pilot_007",
    "target_id": "assumption_identification",
    "target_type": "rubric_dimension",
    "mastery_status": "demonstrated_assisted",
    "supporting_evidence_ids": ["evd_20261214_0108"],
    "conflicting_evidence_ids": [],
    "conflicting_evidence_allowed": true,
    "assisted_vs_independent_summary": {
      "scaffolded_count": 0,
      "assisted_count": 1,
      "independent_count": 0,
      "unprompted_count": 1
    },
    "habit_claim_eligible": false,
    "last_verified_at": "2026-12-14T14:10:05Z",
    "recomputed_from_dispute": false,
    "updated_at": "2026-12-14T14:10:05Z",
    "protocol_version": "1.0.1",
    "schema_version": "1.0.0"
  }
}
```

### 附：M2 错误归因纠错回退示例片段

当系统中存在一条误把 AI 输出记为 `contributor: "learner"` 的证据，学习者在“证据视图”点击纠正后，记录变更如下（原始证据留痕，`mastery_status` 强制回退至 `"insufficient_evidence"`，且 `supporting_evidence_ids` 清空该条）：

```json
{
  "evidence_patch": {
    "evidence_id": "evd_demo_misattr_01",
    "contributor": "ai",
    "dispute_status": "corrected_attribution",
    "dispute_note": "这句话是 AI 在直接分析模式中先写出的，并非我本人独立发现。",
    "corrected_at": "2026-12-14T15:00:00Z"
  },
  "capability_recomputed": {
    "assessment_id": "cap_demo_assumption",
    "target_id": "assumption_identification",
    "mastery_status": "insufficient_evidence",
    "supporting_evidence_ids": [],
    "recomputed_from_dispute": true,
    "updated_at": "2026-12-14T15:00:01Z"
  }
}
```
