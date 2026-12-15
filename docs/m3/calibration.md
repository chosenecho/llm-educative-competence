# W5 构造作答校准

**真人双评待核验。** 本工具只处理固定的 20 份构造样例。模拟结果不能证明评分者一致、通过真人启动门槛或说明学习效果。正式试点 W10 的作答不要放入此目录。

## 离线演练

在仓库根目录运行以下命令。脚本只依赖 Python 标准库，报告为 UTF-8 JSON。重定向时请选新文件名，以免覆盖旧报告。

```powershell
python scripts/m3_calibrate.py > "$env:TEMP/w5-simulation.json"
python -m pytest -q tests/test_m3_calibration.py
```

[构造样例](../../data/m3_calibration/cases.json)来自四道 M1 公开题，每题五份不同作答。每份用四条记录依次展示初判、取证、核验和终判。每条依次存原文、参考分或缺失状态、理由。存在分歧时末尾另附另一种判定和理由。模拟 R1 采用参考判定，模拟 R2 只替换这些预设分歧，其余沿用参考。两列均标为 `ai_precalibration`，时间固定为 2000 年元旦 UTC，编号和时间只用于演练。参考判定未经过独立学科评审。

| 维度 | 完全一致 | 状态一致 | 双方可评分 | 二次加权 κ（95% 区间） |
| --- | ---: | ---: | ---: | ---: |
| 识别假设 | 19/20 | 20/20 | 19 | 0.954（0.819–1.000） |
| 选择证据 | 19/20 | 20/20 | 18 | 0.954（0.819–1.000） |
| 核验 AI 建议 | 17/20 | 19/20 | 16 | 0.913（0.747–1.000） |
| 修正或坚持结论 | 18/20 | 19/20 | 16 | 0.959（0.842–1.000） |

演练产生 6 份待仲裁记录。未经核验接受有缺陷建议的标记一致 19/20，Cohen’s κ 为 0.773，另四类均为 20/20。单看一致率会掩盖具体分歧，例如第 12 份作答提到两万单，有人把它当作部分查证。仲裁时需检查是否真正检验了统计口径变化。

## 两位评分者如何独立填写

1. 负责人先按 [M1 校准手册](../measurement/rater-calibration.md)组织共读。校准前请勿向评分者发放本页、构造样例源文件、模拟报告或对方评分。若已看过参考答案，换用全新样例。
2. 在仓库外选一个受限且尚不存在的本地目录。只把对应的 R1 或 R2 子目录分别交给各自评分者，保留原始包和 private.json。两包顺序和随机编号不同，均仅含主张、原文与表格行、实际展示的一条建议、作答和空白评分表。未展示的建议不出包。负责人另行检查自由文本中有无身份、分组、时间点、教师分数或预设建议质量线索。
3. 每人独立编辑自己的 ratings.json，按 blind_packet_id 对照 packets.json。保留编号和角色，填写 UTC 时间（如 `2026-12-14T09:00:00Z`）。三项盲法检查逐一填 true 或 false，任何疑似泄露在 leak_notes 填去标识说明，无异常保留 null。
4. 依照[量表和关键错误规则](../measurement/protocol-v1.md#5-四维--02-分评分量表rubric_version-100)填写四项。OBSERVED 配整数 0、1、2，其他三种状态 NO_OPPORTUNITY、SKIPPED_BY_LEARNER、TECH_LOST 配 null。每项写明 justification 及 turn_refs（如 `["U3"]`）。可评分项还需 source_refs（如 `["AI","T1.R2"]`），引用只能来自本包。按实际判断填写 critical_error_flags，注意区分误信与误拒。系统核对标记与零分的对应关系，是否真的忽略反证等仍须人工复核。
5. 负责人保留双方原件，将返回表单放入各自子目录。脚本按私有映射配对，检查是否缺评、重复、错包、改动题面或引用不存在。导入结果标为 HUMAN_FORMS_UNVERIFIED，脚本无法确认填写者身份和独立性。负责人核对签收记录、独立填写过程、破盲说明与仲裁结论后另行签核。

```powershell
$batch = Join-Path $env:LOCALAPPDATA "W5-calibration-01"
python scripts/m3_calibrate.py --export $batch
# 收齐两份评分表后再运行
python scripts/m3_calibrate.py --import-ratings $batch > "$batch/report.json"
```

## 复核与仲裁

- records 保留逐份双评，任何一项缺失时总分为空。disagreements 列出维度、关键错误差异与原始评分编号，哪怕只有关键错误不同也要仲裁。另存一份[仲裁记录](../measurement/data-dictionary-v1.md)填写 arbitration_record 的 arbitrator_id、original_scores、resolved_scores、resolution_rationale 和 resolved_at，勿改写原始评分。编号只在单批内唯一，批次分开归档。
- 完全一致要求状态相同且可观测时同分，分母为全部配对作答。混淆矩阵的行是 R1、列是 R2，顺序为 0、1、2。κ 仅使用双方均可评分的作答，按成对样例有放回重抽 2,000 次，固定种子 305，报告有效估计的 2.5% 与 97.5% 分位及有效次数。无配对或期望分歧为零时 κ 不可估，记 null。构造样例的区间仅演示算法。
- distribution 分别列出两人各档计数和占比，critical_errors 按每种标记的有无计算一致率与 Cohen’s κ。leak_review 列出异常记录，excluding_leaks 剔除任一方有异常的整对后重算。有异常且全部剔除时该项为空。
- 按 M1 建议，逐项完全一致低于 80%、状态一致低于 95%、关键错误一致低于 90%、单档超过 85% 或加权 κ 低于参考值 0.70、不可估计时查看 warnings。先查缺失分类、分数集中和具体分歧。修订锚点须升版并用新样例复核。此工具不会自动批准真人试点。
