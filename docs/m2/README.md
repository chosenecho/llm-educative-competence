# 知序 · Knowledge Agent 本地原型 m2.1

用一份冲刺课简报试试这位导师。两组各有 180 人通过，人数分别是 200 和 300。通过率相差 30 个百分点，据此能不能建议所有人报名？可以先请 AI 分析，再核对哪些判断有材料支持。

## 启动

在仓库根目录或解压后的原型根目录运行。默认回放只需 Python 3.11 或更新版本。

```powershell
python scripts/run_tutor.py
```

打开 [本机学习空间](http://127.0.0.1:8765/)。在启动窗口按 Ctrl+C 退出。端口占用时追加 `--port 8766` 并打开对应地址。若要独立试用恢复功能，可另开一个进程使用不同目录和端口。

```powershell
python scripts/run_tutor.py --port 8766 --data-dir "$HOME/.knowledge-agent/m2-trial"
```

本机单用户版本仅监听 IPv4 回环地址。一个档案目录只运行一个服务进程，目录应在项目外。没有账号、跨设备同步或磁盘加密。请在自己控制的电脑使用有权使用的材料。

## 走两条学习路径

1. **判断是否值得报名。** 在「学习空间」编辑目标与可用时间，点表格行 `T1.R1`，选「给我一个提示」。切到「直接分析」后再点「直接给出分析」。从回复点引用可跳回原行。用计算器输入 `180/200-180/300` 得到 0.3，输入 `1/0` 可看到失败记录。也可以从「学习记录」加载「直接索答」示例。
2. **审核证据并修正导师。** 在「学习记录」选择「归因纠错」。合成档案故意把 AI 指出的样本偏差记在你名下。打开「下一步」的建议依据，在该条证据选择「更正归属 → AI 导师 → 确认更正」。观察个人证据变为不足，刷新后建议转为核对两组起点。可回到材料、换题、拒绝或跳过。示例会加入当前空间，建议在临时空间试用，或在结束后删除示例。
3. **用新题验证。** 点「换题验证」，阅读本题材料和三条固定 AI 建议。建议可能出错，可选择其一或都不采纳。写下理由并提交，或直接跳过，结束后查看逐条纠正。练习独立于教学对话，允许多次练习，不计为正式后测。

「＋ 新学习」可改用自己的文本、小表格。正文每行一段，表格第一行给出不重复的列名，用制表符或 Markdown 竖线分列。上限为标题 150 字、正文 20,000 字、合计 200 段或行、16 列，展开列名后的文本上限为 50,000 字。例子如下。

```text
两组自行选择是否参加复习，尚未收集上学期成绩。

| 分组 | 人数 | 通过 |
| --- | --- | --- |
| 参加 | 40 | 32 |
| 未参加 | 50 | 35 |
```

四种协作方式可随时切换。回放对内置题提供固定分析、完整示范、分步提示或审核示例，对自带材料只摘录和提供核对方法。目标和时间用于记录计划，时间不强制倒计时。固定计算器支持数字、括号、百分数和四则运算，最长 160 字。用户版没有执行任意 Python 的入口。

## 保存、撤回与恢复

- 初始页面展示示例，打开页面不会创建档案。默认首个操作开始保存在 `~/.knowledge-agent/m2/lessons.json`。若不希望写盘，请先点「学习记录 → 切换到临时学习」，或新学习时取消「保存到本机档案」。
- 临时空间只在服务内存存放学习内容，标签页通过 sessionStorage 中的随机标识访问。闲置满一小时后在后续请求时清理，服务停止也会丢失。要立即清理，请在临时空间点「清空当前空间」。切换空间不会复制、迁移或删除另一空间的内容。
- 在本机空间用「学习记录 → 导出 JSON」备份，备份是明文，包含材料、对话、练习和建议决定。只恢复可信的同版本备份。请在空档案中点「恢复档案」，系统校验编号、材料版本、引用和练习映射后重新生成观察与建议。建议优先在上面的独立目录验证，避免误清旧记录。
- 删除单次学习会一起清理材料、对话、练习和关联决定。清空后只保留存储版本与请求控制信息。已下载的备份和模型服务方可能保留的副本需另行管理。单空间文件上限为 8 MiB。
- 在响应丢失时用「重新连接」重试原请求。服务按请求号去重，保留最近 256 次成功记录，过期版本不能覆盖新的档案。未确认写入前若服务崩溃，无法保证外部模型从未接收请求。

## 可选模型接入

默认不会请求模型。启用前确认材料允许发送给所选服务并了解其费用。使用 Node.js 24 及锁定依赖，在 PowerShell 中运行以下命令。需要鉴权时在进程环境中提供 `LLM_API_KEY`，不要写入仓库。

```powershell
npm ci --prefix pi_bench
$env:LLM_BASE_URL = "http://127.0.0.1:3425/v1"
$env:LLM_MODEL = "deepseek-v4.1-flash"
python scripts/run_tutor.py --live
```

[产品适配器](../../pi_bench/product_tutor.mjs)调用兼容的 `/chat/completions`，复用原教学插件的输出清理及三科策略片段。每次提交发送本课目标、时间、模式、材料、选中引用、最近最多八条消息或计算记录及本次问题。临时学习也遵循这个发送范围。不会加入练习记录、评分细则或其他课程，不注册实验的 Python 工具。连接失败明确报错，服务不自动重试或改用回放。真实答复质量、引用是否支持结论、延迟和成本需单独评估。

## 给 M3 的数据约定

[固定清单](m2.1.json)覆盖 29 个运行、数据和回归文件，以 UTF-8 文本统一换行为 LF 后计算 SHA-256。在根目录运行以下命令，输出空差异列表即匹配。清单不包含本机档案、缓存、模型权重或远端服务。

```powershell
python -c "import json, pathlib, hashlib, sys; P=pathlib.Path; files=json.loads(P('docs/m2/m2.1.json').read_text()); bad=[p for p,h in files.items() if not P(p).is_file() or hashlib.sha256(P(p).read_text(encoding='utf8').encode()).hexdigest()!=h]; print(len(files), 'files, changed or missing', bad); sys.exit(bool(bad))"
```

| 对象 | 关键字段与解释 |
|---|---|
| 导出根对象 | `version=m2.1`、`sessions[]`、`decisions`。服务的并发版本 `revision`、去重编号 `receipts` 和临时标识不导出 |
| 学习会话 | `id, created_at, goal, minutes, mode, material, events[], assessments[]`。时间为 UTC。带 `demo_kind` 的为合成示例，不能计入真人数据 |
| 材料与引用 | `material.title, version, blocks[]`。版本由标题及规范化块内容摘要截取 16 位。段落 `P1`，表格行 `T1.R1`。同名引用须连同会话与版本使用 |
| 教学事件 | `id, time, kind, mode, text, refs, contributor`。消息、设置决定、计算分开。贡献者为 `learner / ai / co_constructed / unknown`。更正保留 `original_contributor, corrected`。导师回复记录 `engine`，计算记录 `success` |
| 练习 | `id, task_id, task_version, protocol_version, rubric_version, schema_version, status, started_at, submitted_at, elapsed_seconds, choice, answer, refs`。固定建议映射保存在 `audit`，校验值用于发现不一致。学习页仅取公开投影。状态为 open、submitted 或 skipped |
| 学习证据 | 由对话、决定、计算及已提交练习生成，含 `session_id, task_id, task_version, time, refs, tool_condition, contributor, condition, text, dimension, concept`。教学任务使用会话编号和材料版本，练习使用题库编号和版本。跳过留在练习历史 |
| 能力观察 | `status, reason, prerequisites, evidence_ids, conflicting_evidence_ids, counts, last_verified_at`。关键词只用于索引，提示前后按本课此前是否有 AI 消息区分。未独立验证时最近验证时间为空，不推断长期习惯 |
| 下一步 | `id, title, reason, action, evidence_ids, alternatives, decision`。决定按建议编号保存为 accepted、declined 或 skipped。更正、撤回后按剩余证据重建，旧建议编号失效 |

当前练习固定为 `phase=practice`、`tool_condition=ai_fixed_advice`。分数、预测和实测迁移留空。正式研究还需要独立的同意、随机分组、送达和随访日志及双人评分，不能将导出包直接作为研究结果。
