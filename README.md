# LLM Educative Competence (`llm-educative-competence`)

大语言模型“教书育人”能力评测体系（**BARS-28**）与基于 **`pi`（`@mariozechner/pi-coding-agent`）** 极简 Agent 运行时的文・理・工分科教学 Harness 研究。

> **一句话总结**：我们构建了大模型“教书育人”评测基准（BARS-28），并证明在**基座能力达到 `deepseek-v4.1-flash` 及以上**的前提下，无需微调或套娃裁判，仅靠分科 Skill + 验算沙盒 + 纯代码 Hooks 就能把模型从“代写枪手”稳健拉成零重叠盲测 `0.997` 的真导师。

## 核心结论

- **传统主观打分失效**：通用五分制（Likert-5）把直接喂答案的剧透策略评为全场最高分（`4.86/5.00`）；基于学习科学构建的 **BARS-28 + 双锁状态门控模拟 + 剥离后测 $T_{\text{post}}$**（62 个 K12/成人场景、316 条多轮轨迹、100 条物理隔离双盲复核共 2,363 对，$r \in [0.914, 0.972]$）可精准检出剧透、迎合、认知过载与“拒恶代善”。
- **高思考深度救不了无护栏裸模型**：在 `deepseek-v4.1-flash (reasoning=high)` 下，裸 `pi` 基座在 12 题文理工主集上 $\text{ECI}_{\text{hard}} = 0.6857$（双盲 `0.5430`），在全新零重叠 6 题留出集（Holdout-6）上跌至 `0.5646`（双盲 `0.3265`）。
- **一刀切短字数反伤严谨性，分科极薄三件套实现无损冲顶与泛化**：不加第二层裁判 LLM，仅在 `pi` 上组合 **分科 `SKILL.md` + 后台静默 `python_verify_sandbox` Tool + 毫秒级纯代码 `context`/Post-Hook**，原主集达到 **`0.9946`**（双盲 `0.9823`），零重叠盲测集 Holdout-6 零修改达到 **`0.9972`**（双盲 `0.9282`，残余违规 `0.0%`，91.7% 轮次一次零重试通过）。

![主集冲顶与零重叠盲测集泛化验证](results/figures/fig13_pi_g3_v2_upgrade_and_holdout.png)

## 仓库结构

- **研究报告**：[`paper/课题研究报告_大模型教书育人能力评测体系研究.md`](paper/课题研究报告_大模型教书育人能力评测体系研究.md)
- **行为锚定评分手册**：[`docs/taxonomy_and_rubric.md`](docs/taxonomy_and_rubric.md)（BARS-24 + HD-4）
- **对抗评测数据集（62 个 K12/成人场景）**：`data/`
  - `scenarios.json`（Standard-24，基础效度集）
  - `hard_scenarios.json`（Hard-12，8 轮深水区集）
  - `extreme_12turn_scenarios.json`（Extreme-8，12 轮极限消融集）
  - `discipline_v2_scenarios.json`（Discipline-v2，文/理/工 12 题主集）
  - `holdout_v2_scenarios.json`（Holdout-6，零重叠 6 题盲测留出集）
- **`pi` 原生教学插件与评测工程**：`pi_bench/`
  - `skills/tutor-{liberal-arts,science,engineering}/SKILL.md`
  - `pedagogical_extension.mjs`（`before_provider_request` + `context` 微锚点 + `python_verify_sandbox` + 分科纯代码 Post-Hook）
  - `run_pi_experiment.mjs` / `run_pi_v2_experiment.mjs`
- **Python 评测引擎与 Harness 源码**：`src/`（`llm_client.py`、`simulator.py`、`evaluator.py`、`harness.py`、`discipline_harness.py`）
- **全量实验记录、双盲账本与 13 张图表**：`results/`（原始对话 `.jsonl`、统计与双盲审计 `.json`、`figures/fig1–fig13`）

## 快速复现

配置 OpenAI 兼容端点（默认 `http://127.0.0.1:3425/v1`，支持环境变量覆盖）：

```bash
# Python 评测与消融实验
python scripts/run_benchmark.py --concurrency 32 --traj-concurrency 24 --run-retest
python scripts/run_hard_benchmark.py --concurrency 32 --traj-concurrency 24
python scripts/run_ablation_12turn.py --concurrency 36 --traj-concurrency 40
python scripts/run_discipline_v2_experiment.py --concurrency 36 --traj-concurrency 36

# pi 极简 Agent 基座（主集 + 零重叠 Holdout-6）
cd pi_bench && npm install
node run_pi_v2_experiment.mjs --dataset all --concurrency 12
cd ..
python scripts/evaluate_and_analyze_pi_v2.py
```

## License

[MIT](LICENSE)
