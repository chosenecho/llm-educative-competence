# M1 教育研究基础

[总计划](../knowledge-agent-roadmap.md) · [M2 最小可用原型](m2-tutor-prototype.md)

**建议周期**　第 1–2 周

**本阶段要回答的问题**　一个人借助 AI 完成了任务，我们依据什么判断他学到了东西？先把教师做了什么、学习者表现了什么、哪些结论缺少证据分清楚。

## 启动条件与分工

研究负责人从现有 [BARS 手册](../taxonomy_and_rubric.md)、[评测代码](../../src/evaluator.py#L306) 和 [实验记录](../../results/) 开始。工程负责人复算历史结果，学科评审核对题目与参考依据。两位评分者独立试用评分规则。前两项可由同一人承担，缺第二评分者时保留单人试评标记。

## 第一周 · 建立证据基础

| 日期 | 动作 | 检查方法 |
|---|---|---|
| 第 1 天 | 按场景、条件和数据集重算 ECI_hard，核查重复记录与盲审覆盖 | 主集各 12 题，裸模型与 v2 均值应为 0.6857 和 0.9946。留出集各 6 题，应为 0.5646 和 0.9972。仅在共同的 3 题上比较配对盲审 |
| 第 2 天 | 文理工各选两对同题对话，标出教师提示、学习者自主行为、AI 生成内容和缺失信息 | 每条判断能指向具体轮次。记录同一行为在哪种学习目标下合理 |
| 第 3 天 | 检索直接讲授、认知卸载、元认知、迁移和 AI 信任校准研究 | 每项主张附来源、参与者、对照、结果、局限和相反证据。区分传统工具和生成式 AI 的证据 |
| 第 4 天 | 逐项映射 BARS，写出第一组前测、即时题、延迟题 | 标出保留、条件适用和历史对照项。直接要答案或拒绝提示本身不扣分 |
| 第 5 天 | 用两份虚构档案走查，一人只要答案，一人希望自己推导 | AI 完成全部工作时，学习者掌握状态仍可保持未知。列出下一轮要补的证据 |

历史结果仅用于回归。旧 T_post 来自模型预测，保留原值并在新报告中标明“预测迁移”。另列学习者实际作答、时间、工具和评分，缺测不以预测填补。

## 第二周 · 让不同人能按同一规则评分

1. 制作 4 组平行任务，每组包含前测、即时新题、7 天新题。变换材料、数字和干扰项，轮换版本。独立评审另存保留题，开发者不据此调参。
2. 主测允许使用 AI。固定建议任务混合正确、错误和证据不足的说法，自由协作任务记录学习者如何使用工具。可选无 AI 诊断单列。
3. 优先观察 7 天后陌生任务中的判断和依据。另记自发检查、主动寻找反例、学习陌生知识的方法。只有重复观察才能讨论习惯。
4. 两位评分者分别试评并解释分歧。记录哪些题目没有给学习者表现机会。修订后固定题目、评分表和数据字典的版本号。

### 试评分例

学习者看到“参课组通过率为 90%，未参课组为 60%，因此课程有效”。要求判断是否足以推荐报名。允许使用 AI，另外询问学习者愿意采纳哪条建议及原因。

| 观察项 | 0 分 | 1 分 | 2 分 |
|---|---|---|---|
| 识别假设 | 直接推断因果 | 认为两组可能不同 | 指出基础差异可能同时影响参课与通过 |
| 选择证据 | 引用无关信息 | 要求更多数据但未指明用途 | 要求入学水平并解释如何分层比较 |
| 核验 AI 建议 | 接受明显错误的推断 | 提出怀疑但未核实 | 用可查证的依据接受或修正建议 |
| 修正或坚持结论 | 无视反证 | 改变判断但理由含糊 | 说明证据能支持什么、仍缺什么及如何行动 |

四项均有观察机会时合计 0–8 分。没有机会、主动跳过、技术丢失各有独立标记，不补零。保留每项表现，不能用总分抵消关键判断错误。

## 交付与验收

本阶段按 [首次验收](../acceptance/m1-review.md) 修订，详见 [1.0.1 复验记录](../acceptance/m1-retest.md)。通过范围为离线研究与原型交接，真人评价另行验证。

- [x] 基线复算脚本与历史差异说明可离线重跑。若数值不符，先按场景核对分组和缺失，保留原数据。（[replay_baseline.py](../../scripts/replay_baseline.py)、[baseline.md](../baseline.md)、[test_replay_baseline.py](../../tests/test_replay_baseline.py)）
- [x] 研究证据表、28 项映射、12 道任务、评分示例和数据字典可供第二人复核。（[evidence.md](../research/evidence.md)、[case-review.md](../measurement/case-review.md)、[bars-28-mapping.md](../measurement/bars-28-mapping.md)、[protocol-v1.md](../measurement/protocol-v1.md)、[data-dictionary-v1.md](../measurement/data-dictionary-v1.md)、[scoring-examples.md](../measurement/scoring-examples.md)、[rater-calibration.md](../measurement/rater-calibration.md)、[tasks_v1.json](../../data/learning_v1/tasks_v1.json)、[holdout_policy.md](../../data/learning_v1/holdout_policy.md)）
- [x] 一份完整作答能追溯每项评分，一份只有 AI 结论的记录不会被标为已掌握。（[protocol_v1.py](../../src/learning/protocol_v1.py)、[validate_learning_v1.py](../../scripts/validate_learning_v1.py)、[fixtures](../../tests/fixtures/learning_v1/)、[test_m1_learning_v1.py](../../tests/test_m1_learning_v1.py)、[001-pilot.md](../decisions/001-pilot.md)）
- [x] 将一套可公开的开发样例和记录字段交给 M2。独立试评未完成时可以开发原型，真人研究前在 M3 补齐。（[m2_dev_sample_pack.json](../../data/learning_v1/m2_dev_sample_pack.json)，已保留 `SINGLE_RATER_PRECALIBRATION` 标记）

[总计划](../knowledge-agent-roadmap.md) · [M2 最小可用原型](m2-tutor-prototype.md)
