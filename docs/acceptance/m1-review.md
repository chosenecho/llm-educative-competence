# M1 教育研究基础 · 验收记录

> 本文保留首次验收结论和原始反例。修订后的结果见 [M1 复验记录](m1-retest.md)。

2026-12-14 · [验收依据](../stages/m1-education-research.md) · Windows / Python 3.12.10 · HEAD 为 `d6db04d`，验收对象包含尚未提交的本地 M1 文件。

**结论为暂不通过，修正后复验。** 历史结果可复现，研究和开发材料齐备。评分程序会把无学习者证据的作答判成已展现能力，暂不能作为 M2 个人档案自动更新的依据。资料导入、协作方式切换、原始证据展示可以并行开发。

## 按原清单核验

| M1 交付项 | 结果 | 实测依据 |
|---|---|---|
| 历史复算与差异说明 | 通过 | 48 条记录无重复，单条重算差异为 0。两处汇总舍入差异均不超过 0.0001。主集裸模型与 v2 为 0.6857 / 0.9946，留出集为 0.5646 / 0.9972。共同 3 题子代理盲审为 0.3265 / 0.9604。历史实测迁移保持为空 |
| 研究材料与评分协议 | 需修订 | 6 对案例的 12 个 ECI_hard 值与原记录一致，28 个映射编号无重复，4 组 12 题均在。下文列出题目、文献和字典差异 |
| 评分可追溯，AI 成果不归给学习者 | **未通过** | 3 份档案的 8 个已有用例通过。新增相互矛盾或缺证据的输入后，校验器未报错，评分器仍晋升能力 |
| M2 开发包 | 部分通过 | 两道样题、六个概念、两份学习者记录和单人试评标记均在。按字典直接对接题库仍有歧义 |

在仓库根目录运行以下命令，三项退出码均为 0。测试集共 20 项通过。

```powershell
$env:PYTHONUTF8 = "1"
python scripts/replay_baseline.py
python scripts/validate_learning_v1.py
python -m pytest -q
```

## 需要优先修正的评分行为

### 1. 核实证据属于谁、属于哪次作答

[评分入口](../../src/learning/protocol_v1.py#L544)检查引用非空，[样例校验](../../src/learning/protocol_v1.py#L824)检查引用是否存在。[掌握判定](../../src/learning/protocol_v1.py#L497)直接使用评分条目里的贡献者。只要对话其他地方有学习者发言，就可能把仅有 AI 引用的维度归给学习者。没有任何对话、仅引用题干也能通过。

**复验要求**　作答和评分的任务、作答编号必须匹配。逐项对照被引用轮次或实际作答的贡献者，区分题干出处和个人推理证据。若申诉已改判为 AI，旧评分必须失效或被拒绝。保留故意注入错误的演示场景，但不能把已知冲突作为有效掌握证据写入档案。

### 2. 区分协作表现与无 AI 诊断

[协议第 9.2 节](../measurement/protocol-v1.md#L203)规定无 AI 独立展现必须来自无 AI 诊断且归因给本人。[代码](../../src/learning/protocol_v1.py#L528)可将允许固定 AI 建议的延迟任务判成独立展现，也允许含共同贡献的无 AI 诊断获得该标签。

**复验要求**　AI 条件下的优秀表现可以正常计入协作能力。无 AI 标签与实际工具记录或贡献者发生冲突时，拒绝该判定或标记待核查。增加真正无 AI 且由本人完成的阳性对照。

### 3. 不用单次作答里的计数推断习惯

[协议第 3.3 节](../measurement/protocol-v1.md#L61)和[字典](../measurement/data-dictionary-v1.md#L202)要求至少 3 道独立任务、2 个独立会话并有无提醒自发核验证据。[代码](../../src/learning/protocol_v1.py#L623)仅凭计数达到 2、延迟阶段和能力标签就放行。

**复验要求**　按任务、会话和自发事件核验并去重，缺少历史证据时保持关闭。补测同题重放、同日单会话、仅提示后行为和满足条件的跨会话样例。

## 复现脚本

以下为内存变体，测试输入不一致时能否拒绝或保守处理。不会更改原档案。每行第二列为空列表表示校验器没有报告错误。

```python
from copy import deepcopy
from src.learning.protocol_v1 import load_json, score_attempt, validate_fixture

bank = load_json("data/learning_v1/tasks_v1.json")
base = load_json("tests/fixtures/learning_v1/profile_self_deriver.json")
for mode in ("ai_refs", "source_only", "wrong_id", "correction", "delayed", "mixed"):
    f = deepcopy(base)
    f["cases"] = f["cases"][:1]
    c = f["cases"][0]
    c.pop("expected", None)  # 只审查输入与计算结果，不使用原用例预填的预期值
    a, r = c["attempt"], c["rating"]
    items = r["items"].values()
    if mode in ("ai_refs", "source_only"):
        for item in items:
            item.update(contributor="learner", evidence_refs=["Z2" if mode == "ai_refs" else "L1-A-PRE:P1"])
        if mode == "source_only":
            a["turns"] = []
    elif mode == "wrong_id":
        r["attempt_id"] = "ATT-OTHER"
    elif mode == "correction":
        a["dispute_state"] = dict(has_open_dispute=False,
            disputed_dimension="assumption_identification", resolved_to_contributor="ai")
    elif mode == "delayed":
        a.update(phase="delayed_7d", repeated_observations_count=2, spontaneous_behaviors=[])
        for item in items:
            item["contributor"] = "learner"
        r["scaffold_level"] = "none"
    elif mode == "mixed":
        a["tool_condition"] = "no_ai_diagnostic"
    result = score_attempt(r, a)
    print(mode, validate_fixture(f, bank), result["mastery_status"], result["habit_inference_allowed"])
```

本次实测输出如下。

```text
ai_refs [] demonstrated_assisted False
source_only [] demonstrated_assisted False
wrong_id [] demonstrated_assisted False
correction [] demonstrated_assisted False
delayed [] demonstrated_independent True
mixed [] demonstrated_independent False
```

## 研究与交接材料的修订项

- **题库与字典**。[字典 3.1](../measurement/data-dictionary-v1.md#L48)与[实际题库](../../data/learning_v1/tasks_v1.json)使用不同结构。逐题按字典读取时，每题有 12 个必填键没有同名顶层字段。例如标题在 `stimulus.title`，题干是 `learner_prompt`，版本部分在库级。任务编号与组名的格式也不同。统一规范或提供显式转换及全量往返测试，避免 M2 猜测字段。
- **建议位置**。12 题的 A 全为错误，B 全为正确，C 全为证据不足。重复参加时可以利用位置猜测。正式发题前应平衡顺序，记录展示位置与原建议编号的对应关系，验证打乱后评分不变。
- **任务轮换**。[计划表](../../data/learning_v1/tasks_v1.json#L41)平衡了组别，但每道具体题均只出现在一个时间点，与[协议 7.2](../measurement/protocol-v1.md#L147)的逐题均衡表述不符。补充跨参与者的版本轮换并验证每题覆盖三个时间点，避免题目难度与时间混淆。
- **文献抽查**。[证据表 1.8](../research/evidence.md#L130)及文末条目 19 将 Kestin 等的文章号写为 97652，课堂学习时间写为 75 分钟。[原文](https://www.nature.com/articles/s41598-025-97652-6)的文章号为 17458。75 分钟包含 15 分钟测验，作者估算课堂学习约 60 分钟，AI 组中位数为 49 分钟。要区分估算值与实测中位数。此次只抽查关键来源，未逐篇复核整个证据库。

## 复验范围

将上述反例加入回归测试，保留已有正常样例和缺失值规则，修订协议、题库与字典后重跑三项命令并记录新版本。实际第二评分者校准、独立保留题封存和真人随访仍待进行。[交接决策](../decisions/001-pilot.md)已将这些工作安排到后续阶段，本次未据此拒绝 M1。
