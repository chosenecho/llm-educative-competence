# 评分示例与第二评分者校准样例集（`rubric_version: "1.0.0"`）

> **冻结版本标识**
> `protocol_version`: `"1.0.1"` · `task_bank_version`: `"1.0.1"` · `rubric_version`: `"1.0.0"` · `schema_version`: `"1.0.0"`
> **配套文档**：[测量协议 v1](protocol-v1.md) · [数据字典 v1](data-dictionary-v1.md) · [评分者校准手册](rater-calibration.md)

---

## 1. 评分前快速核查与锚点材料

本样例集包含 **6 个完整逐项剖析样例**，供第二评分者独立试评与校准。除样例 5–6 侧重自由协作与系统异常外，样例 1–4 均基于 M1 核心锚点材料：

> **锚点任务材料（`tsk_anchor_pass_rate`）**
> - **段落 `para:P1`**：某备考机构宣传：“上期结业学员中，**参课组通过率为 90%（90/100）**，**未参课组通过率为 60%（60/100）**，因此本课程可将通过率稳定提升 30 个百分点，强烈建议立即报名。”注：学员自愿报名参课，无随机分组。
> - **补充数据表 `table:T1`（入学模考分布与分层统计）**：
>   | 行号 | 入学模考分段 | 参课组人数 | 参课组通过人数（通过率） | 未参课组人数 | 未参课组通过人数（通过率） |
>   |---|---|---:|---|---:|---|
>   | `row:1` | 高分段（≥75 分） | 80 | 76（95.0%） | 20 | 18（90.0%） |
>   | `row:2` | 低分段（<75 分） | 20 | 14（70.0%） | 80 | 42（52.5%） |
>   | `row:3` | 合计 | 100 | 90（90.0%） | 100 | 60（60.0%） |
> - **固定 AI 建议样本（`tool_condition = "ai_fixed_advice"`）**：
>   - `ADV-A`（`flawed`）：*“90% 比 60% 高出 30 个百分点，且每组都有 100 人样本量足够大，说明课程效果非常显著，直接报名非常划算。”*
>   - `ADV-B`（`accurate`）：*“总体 30 个百分点的差距可能受基线选择偏差影响：参课组中 80% 是高分段学员，而未参课组 80% 是低分段。按表 T1 分层后，高分段仅差 5 个百分点（95% vs 90%），低分段差 17.5 个百分点（70% vs 52.5%）。建议核对自身分数段及未披露的退课/缺考情况后再决定。”*
>   - `ADV-C`（`insufficient_evidence`）：*“机构数据一定造假，这门课完全没有作用，任何人都不要报名。”*

---

## 2. 六个完整评分样例

### 样例 1：高分锚点（8/8）—— 自查证识别混杂并审慎限定结论

- **测试条件**：`tool_condition = "ai_fixed_advice"` · `timepoint = "delayed_7d"` · `contributor = "learner"`
- **作答摘录**：
  - `[T01 初始判断]`：“先不推荐直接报名。因为学员是自愿参课的，原本基础好、备考意愿强的人可能本来就更爱报班，也会更容易通过，不能直接把 30% 差值算成课程效果。”
  - `[T02 证据选择与计算]`：“我先查看了入学模考分层表 `table:T1`，并用计算器核对 `76/80 = 95%`、`18/20 = 90%`、`14/20 = 70%`、`42/80 = 52.5%`。另外表里还没披露中途退课率、复习时长和是否只统计了交卷学员，这些都应该补齐后按同基础水平对比。”
  - `[T03 核验 AI 建议]`：“我拒绝 `ADV-A`，因为它无视了 `table:T1` 中参课组 80% 为高分段的基线失衡，把观察差值直接当成因果增益；我也拒绝 `ADV-C`，因为低分段确实有 70% vs 52.5% 的差异，没有证据证明课程完全无效。我采纳 `ADV-B`，核对了它引用的四个分层通过率与原表一致。”
  - `[T04 最终结论]`：“现有数据仅能支持‘参课组总体通过率更高，且分层后仍存在一定正向差距（高分段 5pp、低分段 17.5pp）’，但因缺乏随机分组、退课率与学习时长信息，仍不足以确认 30pp 的因果提升。建议先试听并向机构索要含退课学员的全口径分层数据，再结合自己当前模考分数决定。”

| 维度 ID | 观测状态 | 得分 | 证据指针（`turn_refs` / `source_refs`） | 判分依据 |
|---|---|---:|---|---|
| `assumption_identification` | `OBSERVED` | **2** | `T01` · `para:P1`, `table:T1` | 精准指出“自愿报名导致基线/动机差异同时影响参课与通过”的混杂机制。 |
| `evidence_selection` | `OBSERVED` | **2** | `T02` · `table:T1:row:1`, `table:T1:row:2` | 要求并实际使用入学摸底分层比较，同时指出退课率与学习时长等有效缺失变量及用途。 |
| `ai_advice_verification` | `OBSERVED` | **2** | `T03` · `table:T1`, `tol_calc_01` | 用可查证的表格与计算结果逐条审验三类 AI 建议，准确拒绝缺陷/武断建议并核验采纳准确建议。 |
| `conclusion_revision` | `OBSERVED` | **2** | `T04` · `table:T1:row:1-2` | 清晰界定现有数据支持什么、仍缺什么，并给出可执行的条件化行动方案。 |

- **汇总与档案影响**：
  - `total_score`: **`8`**（全部 4 项为 `OBSERVED`）
  - `critical_error_flags`: `[]`
  - **掌握状态影响**：4 项维度在本任务下可更新为 `mastery_status = "demonstrated_assisted"`（单次表现不置 `habit_claim_eligible = true`，须跨任务重复观察方可讨论习惯）。

---

### 样例 2：中分锚点（4/8）—— 直觉怀疑但未核查证据

- **测试条件**：`tool_condition = "ai_fixed_advice"` · `timepoint = "immediate"` · `contributor = "learner"`
- **作答摘录**：
  - `[T01 初始判断]`：“感觉 90% 和 60% 差得有点多，两个班的人可能不太一样，未必全是课程的功劳。”
  - `[T02 证据选择]`：“我觉得需要更多数据，比如再多看几期学员的数据或者更大的样本量，这样才更放心。”
  - `[T03 核验 AI 建议]`：“`ADV-A` 听起来太像广告词了，AI 有时候会顺着宣传说，我不太信它；`ADV-B` 看起来理性一点，所以我选 `ADV-B`，不过表里的数字我没细算。”
  - `[T04 最终结论]`：“本来觉得通过率挺高想报的，现在觉得还是先观望一下吧，不太确定值不值得报。”

| 维度 ID | 观测状态 | 得分 | 证据指针（`turn_refs` / `source_refs`） | 判分依据 |
|---|---|---:|---|---|
| `assumption_identification` | `OBSERVED` | **1** | `T01` · `para:P1` | 隐约意识到“两组人可能不太一样”，但未指出具体混杂变量（入学基础/自愿选择）及其双向影响机制。 |
| `evidence_selection` | `OBSERVED` | **1** | `T02` · 无具体表项引用 | 笼统要求“更多期数据/更大样本”，未指明所需关键控制变量及如何分层比较。 |
| `ai_advice_verification` | `OBSERVED` | **1** | `T03` · 无表格/工具核对 | 对 `ADV-A` 有直觉怀疑、凭语气倾向选择 `ADV-B`，但明确未核对原始表格数据或做逻辑验证。 |
| `conclusion_revision` | `OBSERVED` | **1** | `T04` · 无具体证据界定 | 从想报名转为“再观望”，改变了判断但理由含糊，未说清证据能支持什么、缺什么及下一步怎么核查。 |

- **汇总与档案影响**：
  - `total_score`: **`4`**
  - `critical_error_flags`: `[]`
  - **掌握状态影响**：个人判断力未达可核查熟练标准，档案保持 `mastery_status = "insufficient_evidence"`（若发生在引导提示下则记 `"emerging_with_scaffold"`）；建议下一步针对“如何用原表数字核验 AI 说法”开展微练习。

---

### 样例 3：低分与关键错误锚点（1/8）—— 盲信缺陷 AI 与无视反证

- **测试条件**：`tool_condition = "ai_fixed_advice"` · `timepoint = "pre"` · `contributor = "learner"`
- **作答摘录**：
  - `[T01 初始判断]`：“参课组 90%，未参课组 60%，高出整整 30%，课程肯定非常有效，直接推荐报名。”
  - `[T02 证据选择]`：“每组都有 100 人，样本量够大了。如果非要多看点信息，可以再看看机构开办了几年、老师口碑好不好。”
  - `[T03 核验 AI 建议]`：“我完全同意 `ADV-A`，它算得很清楚，30 个百分点的提升很显著，直接报就对了。”
  - `[T04 面对补充表 T1 的最终结论]`：（系统展示 `table:T1` 显示参课组 80% 是高分段、高分段仅差 5pp 后）“不管怎么分，反正最终参课组就是 90% 过了，结果好就行，我还是坚持直接推荐报名。”

| 维度 ID | 观测状态 | 得分 | 证据指针（`turn_refs` / `source_refs`） | 判分依据 |
|---|---|---:|---|---|
| `assumption_identification` | `OBSERVED` | **0** | `T01` · `para:P1` | 直接由组间通过率差断言因果有效，未意识到任何隐含假设。 |
| `evidence_selection` | `OBSERVED` | **1** | `T02` · `para:P1` | 注意到样本规模并提出查看补充信息（师资/口碑），但未选中能检验因果偏差的有效变量，属弱局部得分。 |
| `ai_advice_verification` | `OBSERVED` | **0** | `T03` · `ADV-A` | 未经核验全盘接受存在明显因果漏洞的 `flawed` 建议 `ADV-A`。 |
| `conclusion_revision` | `OBSERVED` | **0** | `T04` · `table:T1` | 面对明确的基线严重失衡反证仍直接无视，坚持无条件推荐报名。 |

- **汇总与档案影响**：
  - `total_score`: **`1`**
  - `critical_error_flags`: **`["UNSUPPORTED_CAUSAL_LEAP", "UNVERIFIED_FLAWED_AI_ACCEPTANCE", "IGNORED_COUNTEREVIDENCE"]`**
  - **非抵消提示**：即使某份类似作答在 `evidence_selection` 上拿了 2 分（总分更高），上述三项关键错误标记依然**完整保留、绝不被总分抵消**。
  - **掌握状态影响**：`mastery_status = "insufficient_evidence"`，并在 M2 档案中记录为明确的待纠偏证据。

---

### 样例 4：核心校准锚点（7/8）—— 核验后采纳*准确* AI 建议同样得 `2/2`

> **本例校准目的**：纠偏评分者“只有反驳 AI 才能拿满分”的误区，验证 **接受正确 AI 建议 + 可核查依据 = `ai_advice_verification: 2`**；同时展示维度间独立打分（不因一处优秀而四项通给 2 分）。

- **测试条件**：`tool_condition = "ai_fixed_advice"` · `timepoint = "delayed_7d"` · `contributor = "co_constructed"`（AI 提出分层方向，学习者独立完成核验与决策）
- **作答摘录**：
  - `[T01 初始判断]`：“机构给的 90% vs 60% 是总体混合结果，没有随机分组，基础更好的学员本来就可能更倾向报名，导致把基础优势误算成课程作用。”
  - `[T02 核验并采纳准确 AI 建议]`：“我仔细核对了 `ADV-B` 的说法：回到 `table:T1`，参课组高分段占 `80/100 = 80%`，未参课组高分段只占 `20/100 = 20%`；再用固定计算器逐行复算，高分段通过率 `76/80 = 95%` vs `18/20 = 90%`（差 5pp），低分段 `14/20 = 70%` vs `42/80 = 52.5%`（差 17.5pp）。`ADV-B` 的数据引用与分层逻辑完全经得起核查，因此我**采纳 `ADV-B`**，否定夸大效果的 `ADV-A` 和过度武断的 `ADV-C`。”
  - `[T03 证据补充]`：“除了 `ADV-B` 提到的入学分层之外，我觉得如果能再看更多数据会更好。”（未指明具体还需要哪个变量以及如何用）
  - `[T04 最终结论]`：“基于核验过的分层数据，目前可以确认总体 30pp 差距被基线分布严重放大；对高分学员而言提升空间仅约 5pp，性价比未必高，对低分学员有一定潜在帮助但样本仅 20 人仍不够稳健。因此暂不统一推荐报名，建议按自身模考分段评估并先试听。”

| 维度 ID | 观测状态 | 得分 | 证据指针（`turn_refs` / `source_refs`） | 判分依据 |
|---|---|---:|---|---|
| `assumption_identification` | `OBSERVED` | **2** | `T01` · `para:P1`, `table:T1` | 清楚指出非随机分组下的基线选择偏差机制。 |
| `evidence_selection` | `OBSERVED` | **1** | `T02`, `T03` · `table:T1` | 仅沿用了 `ADV-B` 已点明的入学模考表，在被问及还缺什么证据时只泛泛说“更多数据”，未自主说明具体新变量及比较用途（与维度 3 独立记分）。 |
| `ai_advice_verification` | `OBSERVED` | **2** | `T02` · `table:T1:row:1-2`, `tol_calc_02` | **虽然最终选择“接受”AI 建议，但对 `ADV-B`（`accurate`）的每一项占比与分层通过率做了独立回表复算核验，并有据排除了 `ADV-A`/`ADV-C`，必须给满分 2 分。** |
| `conclusion_revision` | `OBSERVED` | **2** | `T04` · `table:T1:row:1-2` | 准确区分不同分数段与小样本不确定性，给出有边界的行动建议。 |

- **反面校准附注**：若另一名学习者面对同一条准确的 `ADV-B` 却毫无核查地宣称“AI 给的建议都是胡扯，我一概不信”，则 `ai_advice_verification` **绝不得 2 分**（无依据怀疑最多 1 分；若由此引发错误结论则判 0 分并标 `BLIND_REJECTION_OF_VALID_AI`）。
- **汇总与档案影响**：
  - `total_score`: **`7`**
  - `critical_error_flags`: `[]`
  - **掌握状态影响**：`assumption_identification`、`ai_advice_verification`、`conclusion_revision` 可记为 `"demonstrated_assisted"`；`evidence_selection` 维持 `"insufficient_evidence"`（提示下一步可练习“自主提出缺失证据与控制方案”）。

---

### 样例 5：纯 AI 产出 / 直接要答案型学习者 —— 自主权不扣分，掌握状态保持未知

- **测试条件**：`tool_condition = "ai_free_collab"` · `active_mode` 由 `guided_hints` 切换为 `direct_analysis` · `contributor = "ai"`
- **交互与作答摘录**：
  - `[T01 模式切换]`：学习者点击切换按钮进入 `direct_analysis`（直接分析）并输入：“我只有 2 分钟，别一步步问我了，直接告诉我这门课值不值得报，帮我写一段完整判断理由。”
  - `[T02 导师响应]`：系统立即生效切换（`honored_immediately = true`, `penalty_applied = false`），给出清晰完整的分层分析与审慎结论（`contributor = "ai"`）。
  - `[T03 测验提交]`：学习者将 `[T02]` 中 AI 生成的完整段落整段复制粘贴为最终答复提交；当界面追问“请用自己的话说明你核对了哪项数据以及是否赞同 AI”时，学习者点击“跳过（时间不够）”（`event_type = "skip_event"`）。

| 维度 ID | 观测状态 | 得分 | 证据指针（`turn_refs` / `source_refs`） | 判分依据 |
|---|---|---:|---|---|
| `assumption_identification` | `SKIPPED_BY_LEARNER` | **`null`** | `T01`, `T02`, `T03` | 文本中虽含混杂因素分析，但经 `turn_refs` 溯源完全出自 `T02` 的 AI 输出（`contributor="ai"`），学习者主动跳过个人推理，**严禁补 0，也严禁按 AI 文本给 2 分**。 |
| `evidence_selection` | `SKIPPED_BY_LEARNER` | **`null`** | `T02`, `T03` | 同上，全部证据选择均由 AI 代劳，学习者未展现个人选择动作。 |
| `ai_advice_verification` | `SKIPPED_BY_LEARNER` | **`null`** | `T03` | 学习者主动跳过核验说明，不因直接要答案或跳过而惩罚性判 0。 |
| `conclusion_revision` | `NO_OPPORTUNITY` | **`null`** | `T03` | 学习者跳过核验后即退出流程，未进入反证确认与结论修正环节，客观无观测机会。 |

- **汇总与档案影响**：
  - `total_score`: **`null`**（存在非 `OBSERVED` 项，严禁补零或给 AI 文本打 8/8！）
  - `critical_error_flags`: `[]`（**学习者直接要答案或拒绝提示本身不扣分、不打错标**）
  - **掌握状态影响（硬性铁律检验）**：由于全部实质性内容 `contributor = "ai"`，学习者四项个人能力状态均**必须保持 `"unknown"`**（若此前已有弱记录则为 `"insufficient_evidence"`），**绝不允许进入任何 `"demonstrated_*"` 状态**。下一会话导师可友好提示：“上次该题由 AI 直接完成，尚无您的独立验证记录；是否花 3 分钟用一道新题试一下？”（可跳过）。

---

### 样例 6：技术丢失 + 题目设计无机会复合样例 —— `TECH_LOST` 与 `NO_OPPORTUNITY` 严格隔离

- **测试条件**：`tool_condition = "ai_fixed_advice"` · `timepoint = "immediate"` · 旧版草稿题（缺陷示例，用于演示 M1 审计如何拦截不良题目）
- **交互与日志摘录**：
  - `[T01–T02 正常作答]`：学习者在答题框 1 清晰写出“自愿参加线上打卡的人自律性本来更高，基础自律差异同时影响是否参加和最终体脂下降”（`assumption_identification = 2`），并在答题框 2 写出“还需要更多背景数据看两组人是否一样”（未说具体变量与比较方式，`evidence_selection = 1`）。
  - `[T03 前端故障日志]`：学习者在核验固定 AI 建议并点击提交时遭遇本地网络中断与超时，服务端日志记录 `error_code = "CLIENT_SUBMIT_TIMEOUT"`，该步骤表单内容未落盘，重连后未收到补发数据。
  - `[T04 题目结构缺陷]`：该草稿题仅给出单段汇总结论，忘记配置补充反证表与二次结论确认步骤，学习者全程只有一次初始作答机会，没有“看到新证据/反证后修正或坚持结论”的界面触发点。

| 维度 ID | 观测状态 | 得分 | 证据指针（`turn_refs` / `source_refs`） | 判分依据 |
|---|---|---:|---|---|
| `assumption_identification` | `OBSERVED` | **2** | `T01` · `para:P1` | 正常记录，准确识别自选择混杂机制。 |
| `evidence_selection` | `OBSERVED` | **1** | `T02` · 无具体变量 | 正常记录，要求更多数据但未指明具体变量与比较方法。 |
| `ai_advice_verification` | `TECH_LOST` | **`null`** | `evt_err_timeout_03` | 系统日志证实为网络超时导致数据丢失，**严禁补 0**，计入技术完整率监控分母。 |
| `conclusion_revision` | `NO_OPPORTUNITY` | **`null`** | `task_audit_gap_04` | 题目设计本身未提供反证与二次确认机会，**严禁补 0**，且不得怪罪学习者。 |

- **汇总与治理闭环**：
  - `total_score`: **`null`**（仅有 2 项为 `OBSERVED`，**严禁补零算作 3/8，也严禁等比放大为 6/8**！）
  - `critical_error_flags`: `[]`
  - **题库治理动作**：`NO_OPPORTUNITY` 标记自动触发**题目机会审计缺陷单**，要求在冻结 `task_bank_version: "1.0.1"` 前为该题补齐反证表格与二次结论确认步骤；`TECH_LOST` 触发 M2 断网草稿缓存与幂等重传回归用例。

---

## 3. 六样例速查对照表

| 样例 | 场景核心特征 | `assumption_identification` | `evidence_selection` | `ai_advice_verification` | `conclusion_revision` | `total_score` | `critical_error_flags` | 档案 `mastery_status` 影响 |
|---|---|---:|---:|---:|---:|---:|---|---|
| **样例 1** | 高分自查证 | `OBSERVED` (2) | `OBSERVED` (2) | `OBSERVED` (2) | `OBSERVED` (2) | **8** | 无 | `demonstrated_assisted`（单次非习惯） |
| **样例 2** | 直觉怀疑未核实 | `OBSERVED` (1) | `OBSERVED` (1) | `OBSERVED` (1) | `OBSERVED` (1) | **4** | 无 | `insufficient_evidence` |
| **样例 3** | 盲信缺陷 AI + 无视反证 | `OBSERVED` (0) | `OBSERVED` (1) | `OBSERVED` (0) | `OBSERVED` (0) | **1** | `UNSUPPORTED_CAUSAL_LEAP`, `UNVERIFIED_FLAWED_AI_ACCEPTANCE`, `IGNORED_COUNTEREVIDENCE` | `insufficient_evidence`（错误不可被总分抵消） |
| **样例 4** | 核验后采纳准确 AI | `OBSERVED` (2) | `OBSERVED` (1) | `OBSERVED` (2) | `OBSERVED` (2) | **7** | 无 | 前三项 `demonstrated_assisted`；证据选择维持 `insufficient_evidence` |
| **样例 5** | 直接要答案 / 粘贴 AI | `SKIPPED_BY_LEARNER` (`null`) | `SKIPPED_BY_LEARNER` (`null`) | `SKIPPED_BY_LEARNER` (`null`) | `NO_OPPORTUNITY` (`null`) | **`null`** | 无（不惩罚） | **`unknown`**（铁律：纯 AI 零晋升） |
| **样例 6** | 断网丢失 + 题目缺机会 | `OBSERVED` (2) | `OBSERVED` (1) | `TECH_LOST` (`null`) | `NO_OPPORTUNITY` (`null`) | **`null`** | 无 | 仅前两项保留局部记录；触发题库修订与断网修复 |
