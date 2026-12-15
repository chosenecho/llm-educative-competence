# 实证学习科学与人机协作证据库（M1 Day 3）

[总计划](../knowledge-agent-roadmap.md) · [M1 教育研究基础](../stages/m1-education-research.md)

**版本**　v1.0 · 2026-12-14  
**对应任务**　[M1 教育研究基础](../stages/m1-education-research.md) 第一周第 3 天 · [推进计划](../knowledge-agent-roadmap.md) W1 Day 3  
**编制目标**　为 Knowledge Agent 的测量协议（M1）、个人导师原型（M2）、主动建议试点（M3）与人机分工实验（M4）建立可核查、可反驳、区分证据边界的实证基础。

---

## 0. 阅读说明与证据分级原则

### 0.1 三类证据标签

本库每条研究均显式标注以下三类证据标签之一，避免将传统工具或纯人类教学的发现无条件外推至生成式 AI 场景：

- **`[经典认知心理学/混合]`**：揭示人类记忆、元认知、认知负荷与学习迁移底层规律的基础研究、综述或元分析，通常不依赖特定数字工具，但构成所有教学与交互设计的认知约束。
- **`[传统工具/ITS/人类教学]`**：基于人类课堂、传统智能辅导系统（ITS）、搜索引擎、外部笔记、传统分类/推荐型 AI 与可解释 AI（XAI）的实证研究与元分析。
- **`[生成式 AI (LLM)]`**：直接基于大语言模型（如 GPT-4 / GPT-4o / Claude / LLaMA-2 等）开展的现场随机对照试验（RCT）、实验室实验、脑电（EEG）研究、工作流调查或模型行为评测。

### 0.2 证据采信纪律

1. **标明核查范围**。本次逐项比对 42 条索引的题名与来源标识，并抽查第 1.7、1.8 节的原文结果和第 3.5 节的论文摘要。其余条目的样本、方法与效应量尚未逐篇复核。预印本、横断面自报与随机试验分别解释，引用前请回到索引中的原始来源。
2. **区分“练习期表现”与“延迟迁移”**：依据 Soderstrom & Bjork (2015) 与 Bastani et al. (2025)，辅助工具下的即时高分既可能反映学习加速，也可能掩盖认知卸载，不能自动等同于真实能力习得。
3. **坚持正反并陈**：每条证据必须同时列出主要局限、相反证据与边界条件，防止把局部实验结果绝对化为“统一最佳教学法”。

### 0.3 收录总览（5 大领域，共 42 篇核心文献 / 33 组结构化条目）

| 领域 | 条目数 | `[经典认知心理学/混合]` | `[传统工具/ITS/人类教学]` | `[生成式 AI (LLM)]` | 核心关切 |
|---|---:|---:|---:|---:|---|
| 一、直接讲授、提示、脚手架与生产性失败 | 8 | 1 | 5 | 2 | 何时给帮助、何时留给学习者先尝试、护栏 AI 导师与无护栏 AI 的分化 |
| 二、认知卸载与认知拐杖效应 | 7 | 1 | 3 | 3 | 工具撤除代价、成品高分与过程退化悖论、批判性思维转向“核验把关” |
| 三、元认知与自我调节学习（SRL） | 5 | 2 | 2 | 1 | 流畅性错觉、SRL 部分中介机制、LLM 时代的高估与校准失灵 |
| 四、学习迁移与延迟保持 | 6 | 6 | 0 | 0 | 远迁移边界、提取练习 7 天反转效应、即时表现 ≠ 长期学习 |
| 五、AI 信任校准与适度依赖 | 7 | 0 | 5 | 2 | 解释诱发盲从、认知强制函数的体验代价、迎合偏误与不确定性表达 |
| **合计** | **33** | **10** | **15** | **8** | 支撑 M1–M4 测量协议、实验一（主动程度）与实验二（人机分工） |

*(注：部分条目在单一结构化记录中并列呈现直接对话的原研究与复现/回应文献，例如 Kirschner et al. 2006 与 Hmelo-Silver et al. 2007；Sparrow et al. 2011 与 Camerer et al. 2018；VanLehn 2011 与 Kulik & Fletcher 2016；Butler 2010 与 Pan & Rickard 2018；Parasuraman & Riley 1997 与 Lee & See 2004；Sala & Gobet 2017 与 Sala et al. 2019。)*

---

## 领域一：直接讲授、提示、脚手架与生产性失败

> **领域核心问题**：对不同基础的学习者而言，直接给出完整讲解、提供分步脚手架，还是让其先独立尝试并经历“生产性失败”更有效？在生成式 AI 场景下，这一规律发生了哪些变化？

### 1.1 极小指导失败论与认知负荷理论（附脚手架回应）

- **来源（Source）**：Kirschner, P. A., Sweller, J., & Clark, R. E. (2006). Why minimal guidance during instruction does not work: An analysis of the failure of constructivist, discovery, problem-based, experiential, and inquiry-based teaching. *Educational Psychologist*, 41(2), 75–86.  
  *(直接回应文献：Hmelo-Silver, C. E., Duncan, R. G., & Chinn, C. A., 2007, Educational Psychologist, 42(2), 99–107)*
- **证据类型标签（Evidence Class）**：`[传统工具/ITS/人类教学]`
- **参与者（Participants）**：理论综述与历史实证整合，主要涵盖 K-12 及大学阶段的初学者（novice learners），尤其集中于数学与科学学科。
- **对照条件（Control / Comparison）**：强指导/直接讲授（含样例学习 worked examples、过程 worksheets）对比极小指导/无指导的发现学习、探究学习与建构主义教学。
- **核心结果（Results）**：从人类认知架构（工作记忆容量极度有限、长时记忆图式为核心）出发，论证初学者在缺乏领域图式时进行无指导问题求解，会因手段-目的搜索耗尽工作记忆，导致学习效率低下甚至产生错误概念；强指导与样例呈现显著优于纯无指导探索。
- **主要局限（Limitations）**：属于叙事性理论整合而非系统元分析；将“无指导纯发现学习”与带有高度结构化支持的“问题导向学习（PBL）/探究学习（IL）”混为一谈。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：Hmelo-Silver, Duncan & Chinn (2007) 在同刊回应指出，成熟的 PBL 与探究学习并非“极小指导”，而是嵌入了大量认知脚手架（建模、任务分解、专家提示、即时反馈），能有效管理认知负荷并支持深层概念理解。此外，当学习者先验知识提高后，强指导反而会触发专长反转效应（见 1.5）。

### 1.2 发现学习与增强脚手架元分析

- **来源（Source）**：Alfieri, L., Brooks, P. J., Aldrich, N. J., & Tenenbaum, H. R. (2011). Does discovery-based instruction enhance learning? *Journal of Educational Psychology*, 103(1), 1–18.
- **证据类型标签（Evidence Class）**：`[传统工具/ITS/人类教学]`
- **参与者（Participants）**：整合 164 项独立研究，覆盖儿童、青少年及成人学习者，横跨数学、科学、计算机、语言与问题解决领域。
- **对照条件（Control / Comparison）**：开展两项独立元分析：（1）无辅助纯发现学习（unassisted discovery）vs. 显性直接讲授（explicit instruction），共 580 组比较；（2）增强/有脚手架发现学习（enhanced discovery，包含反馈、样例、提示、引导解释）vs. 其他教学方式（含直接讲授与无辅助发现），共 360 组比较。
- **核心结果（Results）**：
  - 无辅助发现学习显著劣于显性直接讲授：随机效应平均效应量 ***d* = -0.38**（95% CI [-0.44, -0.31]）。
  - 增强/有脚手架发现学习显著优于其他教学条件：随机效应平均效应量 ***d* = 0.30**（95% CI [0.23, 0.36]）。
- **主要局限（Limitations）**：纳入研究的任务时长、测验形式（即时为主）与“增强发现”的具体脚手架成分异质性较高，难以把单一脚手架元素（如反馈 vs. 引导解释）完全解耦。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：效应方向取决于是否提供有效脚手架与反馈；无脚手架的自由探索持续受损，且对年幼学习者与低先验知识群体损害更明显。这说明争论焦点不应是“讲授 vs. 探索”二元对立，而是“脚手架质量与时机”。

### 1.3 生产性失败（Productive Failure, PS-I vs. I-PS）元分析

- **来源（Source）**：Sinha, T., & Kapur, M. (2021). When problem solving followed by instruction works: Evidence for productive failure. *Review of Educational Research*, 91(5), 761–798.
- **证据类型标签（Evidence Class）**：`[传统工具/ITS/人类教学]`
- **参与者（Participants）**：整合 53 项研究、166 组实证比较，覆盖小学至大学阶段学习者，主要任务为数学与科学中的概念理解与迁移问题。
- **对照条件（Control / Comparison）**：先问题求解后讲授（PS-I，含严格遵循生产性失败设计原则的 PF 子类）对比先讲授后练习（I-PS）。
- **核心结果（Results）**：
  - 总体主效应显著支持 PS-I：Hedges' ***g* = 0.36**（95% CI [0.20, 0.51]）。
  - 高保真实施“生产性失败（PF）”原则的子集效应量更强：***g* = 0.37 至 0.58**。
  - 校正发表偏倚后，估计的真实效应量进一步升至 ***g* = 0.87**。
- **主要局限（Limitations）**：大量原研究来自数学/物理等结构良好概念领域，且需教师在讲授阶段围绕学生生成的失败方案做显式对比与整合（consolidation），教学实施保真度门槛高；对成人自学或短时数字交互的直接证据较少。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：调节分析发现关键边界——对于**小学 2–5 年级**较年幼学习者，以及**领域通用技能（domain-general skills）**的学习，效应发生反转，转为**先讲授后练习（I-PS）占优**。若缺乏后续高质量的结构化讲授与对比整合，“先失败”就会退化为无辅助发现学习（见 1.2）。

### 1.4 帮助困境（The Assistance Dilemma）

- **来源（Source）**：Koedinger, K. R., & Aleven, V. (2007). Exploring the assistance dilemma in experiments with cognitive tutors. *Educational Psychology Review*, 19(3), 239–264.
- **证据类型标签（Evidence Class）**：`[传统工具/ITS/人类教学]`
- **参与者（Participants）**：基于多轮认知导师（Cognitive Tutors）课堂与实验室对照实验的综合分析，主要对象为中学与大学数学/几何学习者。
- **对照条件（Control / Comparison）**：高帮助条件（主动给予信息、即时分步提示、完整样例）对比低帮助/延迟帮助条件（要求自主回忆、自主解释、暂缓提示）。
- **核心结果（Results）**：提出教学设计核心难题“帮助困境”——何时给予帮助以降低挫折与无关负荷、何时保留帮助以迫使学习者主动建构知识，不存在单一最优常数；系统化证据表明，减少不必要的信息给予（如要求学生自己解释步骤、适度延迟提示）往往在延迟迁移与深层理解上优于全包式帮助，但前提是学习者不至于卡死或陷入反复试错。
- **主要局限（Limitations）**：原实验主要依托规则明确的传统认知导师（基于步骤追踪与预设提示树），未涉及自由自然语言对话或开放式批判性评估任务。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：过度“吝啬帮助”会造成高时间成本与无意义挣扎（unproductive floundering），反而降低单位时间学习效率；而学生经常出现“滥用提示（hint abuse）”直接点到底拿答案，或“回避提示（hint avoidance）”卡死不用，证明仅靠静态规则很难兼顾所有学习者。

### 1.5 专长反转效应（Expertise Reversal Effect）

- **来源（Source）**：Kalyuga, S. (2007). Expertise reversal effect and its implications for learner-tailored instruction. *Educational Psychology Review*, 19(4), 509–539.
- **证据类型标签（Evidence Class）**：`[经典认知心理学/混合]`
- **参与者（Participants）**：系统综述横跨初学至高水平学习者（涵盖学校学生、技术培训生与成人专业人员）的交互实验证据。
- **对照条件（Control / Comparison）**：高指导/冗余脚手架教学（如完整样例、详尽分步提示）对比低指导/开放问题求解，并与学习者先验知识水平形成交互检验。
- **核心结果（Results）**：对初学者高度有效的强指导与详细脚手架，在学习者具备较高先验图式后不仅失效，甚至会产生**负效应**——强迫熟练者去加工与自身已有图式重叠的外部步骤会引发冗余负荷（redundancy effect），干扰既有图式调用。因此，脚手架必须随能力增长而渐隐（fading）。
- **主要局限（Limitations）**：在开放式复杂任务中，准确实时诊断学习者当前先验水平非常困难；传统文献多以固定先测分层为主，动态自适应诊断误差对反转效应的影响研究仍不足。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：即使对高水平学习者，一旦进入**全新陌生子领域**或面对高度非结构化任务，其有效先验图式可能缺失，此时适度样例或结构化线索仍具正向价值。因此“自适应撤除提示”或“允许学习者自主切换协作方式”比一刀切策略更稳健。

### 1.6 传统智能辅导系统（ITS）效能元分析基准

- **来源（Source）**：
  - VanLehn, K. (2011). The relative effectiveness of human tutoring, intelligent tutoring systems, and other tutoring systems. *Educational Psychologist*, 46(4), 197–221.
  - Kulik, J. A., & Fletcher, J. D. (2016). Effectiveness of intelligent tutoring systems: A meta-analytic review. *Review of Educational Research*, 86(1), 42–78.
- **证据类型标签（Evidence Class）**：`[传统工具/ITS/人类教学]`
- **参与者（Participants）**：VanLehn (2011) 综合 44 项 ITS 研究；Kulik & Fletcher (2016) 综合 50 项受控实验，涵盖 K-12、大学生与成人职业培训人群。
- **对照条件（Control / Comparison）**：步骤级交互智能辅导系统（step-based ITS）对比传统课堂教学或无辅导对照组（以及人类一对一辅导）。
- **核心结果（Results）**：
  - VanLehn (2011)：步骤级 ITS 相对无辅导对照组的平均效应量 ***d* = 0.76**，已接近常规人类导师（***d* ≈ 0.79**，而非早期传说的 2.0 标杆）。
  - Kulik & Fletcher (2016)：50 项对照研究的中位效应量 ***0.66***（去极值 Winsorized 均值 ***0.61***），大致相当于将学习者表现从第 50 百分位提升至第 75 百分位。
- **主要局限（Limitations）**：传统 ITS 高度依赖人工手工编码的领域模型与错误库，构建成本极高且主要局限于数学、物理、编程等良构领域；多数研究未检验数月后的长期远迁移。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：Kulik & Fletcher (2016) 发现测验对齐度是关键调节变量——**本地自编测验（locally developed tests）上的效应量显著大于标准化测验**，提示“教测贴合”可能高估真实跨情境迁移增益。

### 1.7 高中数学现场试验中的练习表现与无辅助考试

- **来源（Source）**：Bastani, H., Bastani, O., Sungu, A., Ge, H., Kabakcı, Ö., & Mariman, R. (2025). Generative AI without guardrails can harm learning: Evidence from high school mathematics. *Proceedings of the National Academy of Sciences (PNAS)*, 122(26), e2422633122. [论文](https://doi.org/10.1073/pnas.2422633122)
- **证据类型标签（Evidence Class）**：`[生成式 AI (LLM)]`
- **参与者（Participants）**：土耳其高中数学学生，总规模近 1,000 人（依完成率与分析筛选标准约 839 至近 1,000 名学生），在真实学校课堂环境中开展多轮课程与测验。
- **对照条件（Control / Comparison）**：三组随机对照：（1）**对照组（Control）**：仅使用课本与笔记，无 AI；（2）**GPT Base**：无教学护栏的通用 GPT-4 界面，可直接索取答案与解题步骤；（3）**GPT Tutor**：由教师参与设计提示护栏的 AI 导师，限制直接给答案，改以分步提示引导学生思考。
- **核心结果（Results）**：
  - **练习期（有 AI 辅助）**：两个 AI 组练习成绩均大幅跃升——**GPT Base 较对照组高 48%**，**GPT Tutor 较对照组高 127%**。
  - **撤去 AI 后的考试**。GPT Base 组比对照组低约 17%（满分 1 的量表上相差 0.054）。GPT Tutor 组与对照组的差异未达到统计显著，估计值为 −0.004。
- **主要局限（Limitations）**。试验针对土耳其高中生的数学练习和随后无 AI 的考试，未直接测量允许使用 AI 的陌生任务迁移。未检出显著差异仍不足以证明两种方法等效。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**。练习成绩提高和随后的无辅助考试表现可以分离。成人在可长期使用 AI 条件下的实际表现仍需另测。[期刊更正](https://doi.org/10.1073/pnas.2518204122)涉及作者单位。

### 1.8 哈佛本科物理课的定制 AI 导师与课堂主动学习

- **来源（Source）**：Kestin, G., Miller, K., Klales, A., Milbourne, T., & Ponti, G. (2025). AI tutoring outperforms in-class active learning: an RCT introducing a novel research-based design in an authentic educational setting. *Scientific Reports*, 15, Article 17458. [论文](https://doi.org/10.1038/s41598-025-97652-6)
- **证据类型标签（Evidence Class）**：`[生成式 AI (LLM)]`
- **参与者（Participants）**。研究报告哈佛本科物理课程学生 194 人。汇总两周的测验时，AI 导师条件有 142 份后测，课堂条件有 174 份。人数与测验份数分开报告。
- **对照条件（Control / Comparison）**。随机交叉试验持续两周，分别教授表面张力和流体流动。两组轮换接受居家自定步调的定制 AI 辅导和课堂主动学习。
- **核心结果（Results）**：
  - **即时成绩**。两组汇总的前测中位数为 2.75，AI 导师与课堂组后测中位数分别为 4.5 和 3.5。以同一前测中位数为参照，两项增益为 1.75 和 0.75。这个比较只涉及这两节课的即时测验。
  - **学习时间**。AI 组平台记录的中位数为 49 分钟。课堂总时长 75 分钟，其中前后测占 15 分钟，作者估算学习时间为 60 分钟。两组计时方式不同，不宜据此推算精确的节时比例。
  - **体验**。AI 组自报投入度和动机更高。时间与成绩数据可查[原文 Results 的 Learning gains 和 Time on task](https://www.nature.com/articles/s41598-025-97652-6)。
- **主要局限（Limitations）**：
  1. **无延迟保持测量**：仅测两周内课后即时前/后测，未验证 7 天、30 天或期末延迟保持与远迁移。
  2. **样本与主题**。仅覆盖一所高校的两节物理课。其他人群、学科和开放任务需另行复现。
  3. **教学条件**。居家和课堂在环境、节奏及反馈方式上同时存在差异，单项设计的贡献无法从这次整体比较中分离。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**。与第 1.7 节相比，学习者、学科、对照条件与测验方式均不同。两项试验可为分开测量即时表现和延迟迁移提供理由，无法证明仅改变脚手架就会反转学习效果。

---

## 领域二：认知卸载与认知拐杖效应

> **领域核心问题**：把记忆、计算、检索或推理外包给外部工具，究竟是在“解放工作记忆以服务高阶思考”，还是在制造“工具一撤就失效的认知拐杖/认知债务”？传统工具与生成式 AI 的卸载机制有何本质不同？

### 2.1 认知卸载理论综述与元认知驱动模型

- **来源（Source）**：Risko, E. F., & Gilbert, S. J. (2016). Cognitive offloading. *Trends in Cognitive Sciences*, 20(9), 676–688.
- **证据类型标签（Evidence Class）**：`[经典认知心理学/混合]`
- **参与者（Participants）**：整合空间旋转、前瞻记忆、心算、外部笔记与数字提醒等多类行为实验，涵盖大学生与一般成人实验室样本。
- **对照条件（Control / Comparison）**：允许外部身体动作或工具辅助（如旋转屏幕、记录清单、设手机提醒）对比纯内部认知加工（仅靠脑内记忆/心理旋转）。
- **核心结果（Results）**：正式界定“认知卸载（cognitive offloading）”为利用物理动作或外部工具降低任务信息加工需求的行为；提出**元认知决策框架**——人们是否卸载，并不直接由真实内部能力决定，而是由**元认知信念**（对自身记忆/能力的信心与对工具可靠性的判断）及隐性成本-收益权衡驱动。
- **主要局限（Limitations）**：综述发布于生成式 AI 出现之前，涵盖的卸载对象以低阶操作（存储、提醒、检索、算术）为主，未涉及可自动完成语义综合、论证写作与结论判断的生成式系统。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：作者明确反对把认知卸载一概视作负面现象——当任务超出工作记忆容量、外部工具长期可靠可得，且卸载释放出的认知资源被重新投入更高阶问题解决时，认知卸载是**适应性且有益的**；只有当元认知判断失准（低估自身能力而过度卸载，或高估工具可靠性）及工具不可得时，才会产生显著代价。

### 2.2 “谷歌效应”及其高功效复现失败

- **来源（Source）**：
  - Sparrow, B., Liu, J., & Wegner, D. M. (2011). Google effects on memory: Cognitive consequences of having information at our fingertips. *Science*, 333(6043), 776–778.
  - *(复现反证：Camerer, C. F., Dreber, A., Holzmeister, F., et al., 2018, Evaluating the replicability of social science experiments in Nature and Science between 2010 and 2015, Nature Human Behaviour, 2, 637–644)*
- **证据类型标签（Evidence Class）**：`[传统工具/ITS/人类教学]`
- **参与者（Participants）**：Sparrow et al. (2011) 为 4 项小型实验室实验（大学生为主）；Camerer et al. (2018) 社会科学复现项目采用高统计功效、预注册的大样本重复实验。
- **对照条件（Control / Comparison）**：预期信息将被电脑保存/可查 vs. 预期信息将被删除；难题 vs. 简单题后对计算机相关词汇的改良 Stroop 反应时比较（实验 1）。
- **核心结果（Results）**：Sparrow et al. (2011) 提出“谷歌效应”（交互记忆系统），宣称预期信息可检索会降低内容记忆而转记“存储位置”，且难题会启动对计算机的联想；但 **Camerer et al. (2018) 对其实验 1 进行高功效预注册复现未能成功**（第一轮 *p* = 0.2647，合并 *p* = 0.4493）。
- **主要局限（Limitations）**：原研究样本小、效应稳定性不足，且媒体常将“预期文件被保存”的实验室范式夸大为“互联网造成数字失忆症”。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：Camerer et al. (2018) 及后续独立复现（如 Hesselmann, 2020）均未能复现“难题启动计算机概念”的 Stroop 效应。因此，在论证认知卸载代价时，**不应孤立引用 Sparrow et al. (2011)**，而应依靠复现更稳健的受控卸载范式（如 Grinschgl et al., 2021 与 Kelly & Risko, 2019/2022）。

### 2.3 认知卸载的双刃剑：提升即时绩效但削弱内部记忆

- **来源（Source）**：Grinschgl, S., Papenmeier, F., & Meyerhoff, H. S. (2021). Consequences of cognitive offloading: Boosting performance but diminishing memory. *Quarterly Journal of Experimental Psychology*, 74(9), 1477–1496.
- **证据类型标签（Evidence Class）**：`[传统工具/ITS/人类教学]`
- **参与者（Participants）**：成人/大学生实验室样本，完成经典模式复制任务（Pattern Copy Task）及后续突击记忆测验。
- **对照条件（Control / Comparison）**：自由低成本外部查看（随时无延迟回看目标模式）对比提高卸载成本（为查看外部信息增加时间延迟锁定）或限制卸载条件。
- **核心结果（Results）**：
  - 低成本认知卸载显著**提升了即时任务表现**（更快、错误率更低）。
  - 但同时显著**削弱了被卸载信息的后续记忆保持**。
  - 当人为提高卸载访问成本（增加回看延迟）时，参与者自发减少了卸载频率，虽然即时速度有所放慢，但因被迫增加内部编码加工，后续记忆成绩显著提高。
- **主要局限（Limitations）**：属于高度抽象的视觉-空间短期复制实验室范式，测验为短时记忆回忆，与复杂概念推理或长期 7 天迁移存在生态效度差距。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：该研究同时证明**“引入适度摩擦成本”可以改变卸载策略选择**；但如果任务本身的核心目标就是高效执行而非记住视觉模板，提升访问延迟反而只降低效率而无实际收益。

### 2.4 外部存储意外撤除的记忆代价与学习努力假说

- **来源（Source）**：
  - Kelly, M. O., & Risko, E. F. (2019). Offloading memory: Serial position effects. *Psychonomic Bulletin & Review*, 26(4), 1347–1353.
  - Kelly, M. O., & Risko, E. F. (2022). Study effort and the memory cost of external store availability. *Cognition*, 228, 105228.
- **证据类型标签（Evidence Class）**：`[传统工具/ITS/人类教学]`
- **参与者（Participants）**：系列实验室与在线实验，单实验样本量典型在约 50–150 名大学生/成人参与者之间。
- **对照条件（Control / Comparison）**：预期测验时可使用外部笔记/清单（但在最终自由回忆测试时**意外撤除**外部存储）对比从一开始就预期纯靠大脑记忆的无卸载对照组。
- **核心结果（Results）**：
  - 预期有外部存储的组在工具被意外撤除后，自由回忆成绩显著低于无卸载组，且呈现出**首因效应（primacy effect）显著减弱**、近因效应基本保留的特征，与“定向遗忘（directed forgetting）”模式相似。
  - Kelly & Risko (2022) 验证“学习努力假说”：预期可使用外部存储时，参与者**投入更少学习时间**，且**更少采用复述、精细加工等自上而下学习策略**；中介分析显示学习努力与策略减少**部分中介**了记忆代价，但控制学习努力后仍有残余代价（多重机制驱动）。
- **主要局限（Limitations）**：主要测试词表记忆与意外撤除场景，未检验学习者主动决定“哪些记住、哪些外包”的复杂知识工作流，也未测长期延迟保持。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：该代价的触发前提是“**工具意外不可用**”；如果外部存储始终可靠且任务无需内化（如查询精确常数表），那么节省下来的学习努力反而可释放给关键推演。反之，若核心判断概念本身被当成外存而不加精细加工，就会在无提示或新情境下暴露空洞。

### 2.5 “警惕元认知惰性”：生成式 AI 的成品与过程悖论

- **来源（Source）**：Fan, Y., Tang, L., Le, H., Shen, K., Tan, S., Zhao, Y., Shen, Y., Li, X., & Gašević, D. (2025). Beware of metacognitive laziness: Effects of generative artificial intelligence on learning motivation, processes, and performance. *British Journal of Educational Technology*, 56(2), 489–530.
- **证据类型标签（Evidence Class）**：`[生成式 AI (LLM)]`
- **参与者（Participants）**：***N* = 117** 名大学生，在受控实验室环境中以英语（作为外语/二语）完成学术阅读、论文写作与修改任务。
- **对照条件（Control / Comparison）**：四组被试间随机对照试验：（1）**ChatGPT 组（GPT-4）**；（2）**人类写作专家指导组**；（3）**写作分析工具组（核查清单与自动化文本指标）**；（4）**无额外辅助对照组**。
- **核心结果（Results）**：
  - **成品 vs. 学习悖论**：**ChatGPT 组取得了最高的短期文章成品分数**（甚至高于人类专家组），但这一成品优势**并未转化为更高的知识增益或理解迁移**。
  - **学习动机无显著提升**：四组在任务后的内在动机上无显著差异。
  - **SRL 过程退化（元认知惰性）**：基于行为日志的一阶马尔可夫过程挖掘显示，ChatGPT 组显著减少了**任务定向（orientation）与自我评估（self-evaluation）**等高耗能元认知调节行为，把原本需要亲自监控和批判性改写的认知过程直接外包给了 AI。
- **主要局限（Limitations）**：单次实验室写作任务，样本为二语大学生（语言生成门槛本身较高），且为自由通用 ChatGPT 而非带有元认知脚手架的定制 AI 导师；缺乏 7 天以上长期追踪。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：对于以“快速交付高质量文本”为唯一目标的工作场景，ChatGPT 组的成品优势是真实收益；但对于“通过写作促进知识内化与批判评估”的教育目标，单看任务成品分会产生严重的误归因——这直接支持“纯 AI 辅助成品高分不可标为已掌握”。

### 2.6 知识工作者与生成式 AI：批判性思维的减弱与形态转移

- **来源（Source）**：Lee, H.-P. (Hank), Sarkar, A., Tankelevitch, L., Drosos, I., Rintel, S., Banks, R., & Wilson, N. (2025). The Impact of Generative AI on Critical Thinking: Self-Reported Reductions in Cognitive Effort and Confidence Effects From a Survey of Knowledge Workers. *Proceedings of the 2025 CHI Conference on Human Factors in Computing Systems (CHI '25)* (Microsoft Research & CMU).
- **证据类型标签（Evidence Class）**：`[生成式 AI (LLM)]`
- **参与者（Participants）**：***N* = 319** 名每周至少在工作中使用一次生成式 AI（如 ChatGPT、Microsoft Copilot）的知识工作者，共收集 **936 个真实一线工作案例**（人均约 3 例）。
- **对照条件（Control / Comparison）**：真实工作任务内的观察性/回忆性调查，比较高 AI 信任 vs. 低 AI 信任、高任务自信 vs. 低任务自信，以及不同任务类型下的认知投入变化（无随机实验对照组）。
- **核心结果（Results）**：
  - 在 936 个真实案例中，知识工作者在 **555 个案例（约 59.3%）** 中自报实施了批判性思维，整体感知认知努力显著下降。
  - **信心的双向分化效应**：对 **GenAI 的信心越高，批判性思维越少**（更易放弃核验）；相反，对**自身任务能力的信心越高，批判性思维越多**（更敢质疑与修正 AI）。
  - **批判性思维的形态重构**：质性分析表明，使用 GenAI 并非单纯消灭思考，而是将其重心从“从零生成/初步分析”转移为**信息核验（information verification）**、**回应整合（response integration）**与**任务把关（task stewardship）**。
- **主要局限（Limitations）**：属于**自报调查（self-report）与横断面回忆数据**，无客观任务准确率测验或无 AI 实验对照组，存在社会期许与回忆偏差，不能直接确立因果关系。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：该研究说明在真实成人工作场景中，高自信、高专业度用户能够将 AI 作为认知伙伴，在“审核与把关”环节实施高质量批判性思维。因此，教育目标不应一味禁止使用 AI，而应重点训练**核验、整合与把关能力**。

### 2.7 高频 AI 使用的相关性与脑电“认知债务”初探（两项需审慎解读的新近研究）

- **来源（Source）**：
  - Gerlich, M. (2025). AI Tools in Society: Impacts on Cognitive Offloading and the Future of Critical Thinking. *Societies*, 15(1), 6.
  - Kosmyna, N., Hauptmann, E., Yuan, Y. T., Situ, J., Liao, X.-H., Beresnitzky, A. V., Braunstein, I., & Maes, P. (2025). Your Brain on ChatGPT: Accumulation of Cognitive Debt when Using an AI Assistant for Essay Writing Task. *MIT Media Lab Preprint*, arXiv:2506.08872（未正式同行评审）.
- **证据类型标签（Evidence Class）**：`[生成式 AI (LLM)]`
- **参与者（Participants）**：
  - Gerlich (2025)：***N* = 666** 名跨年龄与跨教育背景受访者（混合方法问卷与访谈）。
  - Kosmyna et al. (2025)：前 3 轮 ***N* = 54** 名波士顿地区大学生及周边成人（18–39 岁，每组 *n* = 18），第 4 轮自愿交叉测试子样本 ***n* = 18**。
- **对照条件（Control / Comparison）**：
  - Gerlich (2025)：观察性相关与中介分析，考察 AI 使用频率、认知卸载量表与批判性思维得分的关联。
  - Kosmyna et al. (2025)：三组限时议论文写作对照（纯大脑组 Brain-only vs. 屏蔽 AI 摘要的搜索引擎组 Search Engine vs. GPT-4o 辅助组 LLM），配 32 导联 EEG 监测；第 4 轮交叉切换（LLM→Brain vs. Brain→LLM）。
- **核心结果（Results）**：
  - Gerlich (2025)：高频 AI 工具使用与批判性思维得分呈**显著负相关**，且该关系显著由**认知卸载中介**；年轻群体依赖度更高，而较高受教育程度在各暴露水平下均呈现部分缓冲作用。
  - Kosmyna et al. (2025)：EEG 功能连接（如 dDTF）随外部辅助增强呈梯度下降（纯大脑组最强、搜索引擎组中等、LLM 组最弱）；LLM 组对文章的**所有权感最低**，且很大比例的参与者难以准确回忆或引用自己刚写完的文章内容；第 4 轮交叉中，原 LLM 组撤去 AI 后仍表现出较低的 alpha/beta 脑连接与投入不足，而先纯大脑再接入 LLM 的组保持了更高的记忆回忆与神经激活（作者称之为“认知债务”假说）。
- **主要局限（Limitations）**：
  - Gerlich (2025) 为**横断面相关与自报数据**，无法排除反向因果（如原本批判性思维较弱者更倾向重度依赖 AI）。
  - Kosmyna et al. (2025) 为**预印本**、样本极小（交叉阶段仅 18 人，每切换路径更少）、任务单一（限时应试短文写作），且作者本人与学界均强调 EEG 耦合下降反映的是特定任务下的即时认知参与度，**绝不等于永久性脑损伤或一般智力退化**。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：Kosmyna et al. (2025) 自身第 4 轮中 **Brain-to-LLM（先独立构思再使用 AI）** 表现出更优的记忆回忆与激活水平，提示**顺序（先人后机 vs. 先机后人）**可能是缓解认知债务的关键变量——这与 Knowledge Agent 实验二“学习者先判断、AI 再反馈”的设计高度一致，但亟需更大样本、同行评审的行为迁移实验来验证。

---

## 领域三：元认知与自我调节学习（Metacognition & SRL）

> **领域核心问题**：学习者自己能准确判断“我学会了吗”吗？为何流畅的阅读、高质量的 AI 解答反而更容易制造“我懂了”的虚假掌握感？SRL 干预真的能自动转化为成绩吗？

### 3.1 能力错觉与前瞻偏误（Illusions of Competence & Foresight Bias）

- **来源（Source）**：Koriat, A., & Bjork, R. A. (2005). Illusions of competence in monitoring one's knowledge during study. *Journal of Experimental Psychology: Learning, Memory, and Cognition*, 31(2), 187–194.
- **证据类型标签（Evidence Class）**：`[经典认知心理学/混合]`
- **参与者（Participants）**：大学本科生实验室系列实验（配对联想词学习与回忆任务）。
- **对照条件（Control / Comparison）**：学习期同时呈现线索与目标答案时作出学习判断（JOLs），对比测验期仅给线索、缺失目标时的实际独立回忆表现（特别比较高前向/后向联想不对称词对）。
- **核心结果（Results）**：系统揭示**前瞻偏误（foresight bias）**——学习者在有答案/讲解呈现在眼前时，会基于当下的通畅理解感大幅高估自己未来脱离提示后的回忆概率，形成“能力错觉（illusion of competence）”。“看着觉得懂了”与“空手能提取应用”在认知线索上存在根本错配。
- **主要局限（Limitations）**：基础实验室词对记忆范式，未直接涉及复杂论证或交互式 AI 对话场景。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：当把学习判断延迟到学习结束一段时间之后、且在**不看答案的前提下仅凭线索作判断**（delayed JOLs）时，元认知校准精度会显著恢复。这直接证明“藏起答案先自测/先初判”是打破能力错觉的核心机制。

### 3.2 加工流畅性错觉与合意困难（Fluency Illusion & Desirable Difficulties）

- **来源（Source）**：Kornell, N., & Bjork, R. A. (2008). Learning concepts and categories: Is spacing the "enemy of induction"? *Psychological Science*, 19(6), 585–592.  
  *(理论源头：Bjork, R. A., 1994, Memory and metamemory considerations in the training of human beings)*
- **证据类型标签（Evidence Class）**：`[经典认知心理学/混合]`
- **参与者（Participants）**：大学本科生实验样本（辨识 12 位陌生画家的绘画风格归类任务）。
- **对照条件（Control / Comparison）**：集中呈现（massed/blocked，连续看同一画家多幅作品）对比穿插呈现（interleaved/spaced，打乱不同画家作品交错呈现）；测验阶段辨认每位画家未曾见过的**新画作**（概念迁移），并要求学习者自评哪种方式更有效。
- **核心结果（Results）**：绝大多数学习者在**穿插学习（interleaved）**条件下获得了显著更好的新画作归类迁移成绩；然而，在学习结束后的主观评价中，绝大多数学习者反而**错误地认为集中学习（massed）更有效**。原因是集中学习带来极高的即时**加工流畅性（processing fluency）**，而穿插学习制造了“合意困难（desirable difficulty）”，让学习者误把“感觉吃力”当成“没学好”。
- **主要局限（Limitations）**：属于视觉归纳分类实验，单次实验周期较短；并非所有“困难”都是“合意困难”，超出工作记忆承载或缺乏反馈的困难会退化为“不合意困难（undesirable difficulty）”。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：如果任务要求发现单一类别内部非常细微的共同特征（而非区分易混淆类别），集中呈现有时更具优势。此外，学习者因流畅性错觉天然偏好“更轻松顺滑”的工具，这也解释了为何高摩擦脚手架或认知强制设计虽有益学习却常遭用户低评分（见 5.3）。

### 3.3 中小学自我调节学习（SRL）干预元分析

- **来源（Source）**：Dignath, C., & Büttner, G. (2008). Components of fostering self-regulated learning among students: A meta-analysis on intervention studies at primary and secondary school level. *Metacognition and Learning*, 3(3), 231–264.
- **证据类型标签（Evidence Class）**：`[传统工具/ITS/人类教学]`
- **参与者（Participants）**：整合小学与中学阶段的课堂 SRL 干预研究。
- **对照条件（Control / Comparison）**：接受显性认知策略、元认知监控与动机调节训练的干预组对比常规教学对照组。
- **核心结果（Results）**：SRL 干预在学业表现、策略使用与动机等综合指标上取得了显著正向效应，总体平均效应量达 ***0.69***；同时结合元认知反思与具体领域策略的干预效果优于单纯灌输抽象策略。
- **主要局限（Limitations）**：以 K-12 课堂环境为主，且由研究者亲自授课的干预效应显著高于普通教师常规实施，存在实施保真度衰减风险；不能直接等同于成人自学场景。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：不同学段有效成分存在差异——小学阶段更依赖具体认知策略与外显脚手架，中学阶段元认知监控策略收益扩大；脱离具体学科任务的“通用元认知说教”往往难以迁移。

### 3.4 高等教育 SRL 干预与部分中介元分析（MASEM）

- **来源（Source）**：Jansen, R. S., van Leeuwen, A., Janssen, J., Jak, S., & Kester, L. (2019). Self-regulated learning partially mediates the effect of self-regulated learning interventions on achievement in higher education: A meta-analysis. *Educational Research Review*, 28, 100292.
- **证据类型标签（Evidence Class）**：`[传统工具/ITS/人类教学]`
- **参与者（Participants）**：高等教育（大学生与成人高校学习者）SRL 干预研究的元分析结构方程模型（MASEM）整合。
- **对照条件（Control / Comparison）**：高等教育中的 SRL 干预（含计划提示、自我监控工具、反思支架等）对比无 SRL 干预对照，同时检验“干预 → SRL 行为 → 学业成就”的中介路径。
- **核心结果（Results）**：SRL 干预在高等教育中总体对学业表现与 SRL 活动具有正向影响（综合效应量估计约 ***0.36***），但 MASEM 关键发现是 **SRL 活动仅“部分中介”干预对学业成就的影响**，标准化间接路径系数很小（***β* = 0.05, *p* < .05**），说明仍有相当一部分效应并非通过自报的 SRL 策略提升产生（或反映自报 SRL 量表与真实行为脱节）。
- **主要局限（Limitations）**：大量纳入研究依赖问卷自报（如 MSLQ）而非客观过程日志（trace logs）测量 SRL，可能低估或扭曲真实调节过程；不同学科与在线/线下课程异质性大。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：该研究警示我们**不能假设“给了元认知提示就等于真正改善了元认知能力”**，也不能仅凭学习者自评问卷推断其学会了自我调节——必须像 Fan et al. (2025) 那样结合真实行为日志与独立迁移任务共同检验。

### 3.5 生成式 AI 下的表现与元认知脱节（附跨关联 Fan et al., 2025）

- **来源（Source）**。Fernandes, D., Villa, S., Nicholls, S., Haavisto, O., Buschek, D., Schmidt, A., Kosch, T., Shen, C., & Welsch, R. (2026). AI makes you smarter but none the wiser: The disconnect between performance and metacognition. *Computers in Human Behavior*, 175, Article 108779. [论文](https://doi.org/10.1016/j.chb.2025.108779)
  *(交叉参见本库 2.5：Fan et al., 2025, BJET — ChatGPT 组过程日志中定向与自评显著下降)*
- **证据类型标签（Evidence Class）**：`[生成式 AI (LLM)]`
- **参与者（Participants）**：两项大型实验，**实验 1 *N* = 246**，**实验 2（复现与拓展）*N* = 452**，均为成人参与者。
- **对照条件（Control / Comparison）**。研究一中，参与者借助 AI 作答 20 道 LSAT 逻辑推理题。作者将答题表现与常模比较，另将个人估计与实际表现比较。
- **核心结果（Results）**：
  - **表现与校准**。研究一中，借助 AI 的参与者比常模高约 3 分，同时高估自己的实际表现约 4 分。这两项差值使用不同参照，不能据此推断使用 AI 使同一个人的高估程度增加了 4 分。
  - **AI 素养的悖论**：更高的技术熟悉度或“AI 素养”反而与**更低的元认知校准精度**相关——自认更懂 AI 的用户信心更足，但判断自己答对与否反而更不准。
  - **建模结果**。作者在这项任务的 AI 使用条件下未观察到通常的达宁–克鲁格效应。产生这种模式的具体机制仍待检验。
- **主要局限（Limitations）**：采用标准化的 LSAT 单轮逻辑推理测验，与多轮学习辅导和 7 天长期追踪仍有距离；实验期较短，尚未检验针对性元认知反馈（如显式展示误判记录）能否重新校准用户。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**。在本项目中可以同时记录实际表现、学习者信心和贡献来源，并检验透明档案能否改善自我判断。这一产品假设需要单独验证。

---

## 领域四：学习迁移与延迟保持（Transfer of Learning & Delayed Retention）

> **领域核心问题**：在练习当下表现好，能保证 7 天后面对新材料依然会做吗？训练一种通用“批判性思维”能自动迁移到陌生领域吗？为什么“延迟 + 变式新题”是检验学习而非表演的底线？

### 4.1 远迁移的九维分类框架

- **来源（Source）**：Barnett, S. M., & Ceci, S. J. (2002). When and where do we apply what we learn? A taxonomy for far transfer. *Psychological Bulletin*, 128(4), 612–637.
- **证据类型标签（Evidence Class）**：`[经典认知心理学/混合]`
- **参与者（Participants）**：跨百年迁移研究文献的理论整合，覆盖儿童、学生与成人的实验室及真实世界迁移任务。
- **对照条件（Control / Comparison）**：系统梳理历史上“宣称存在迁移”与“未发现迁移”的矛盾研究，拆解二者在迁移内容与迁移情境上的差异。
- **核心结果（Results）**：指出学界长期争论的根源在于“近迁移/远迁移”定义模糊，提出**九维迁移分类法**，将迁移拆为**迁移内容（学了什么）**与**迁移情境（何时何地应用）**，其中情境维度涵盖：**知识领域、物理情境、时间情境（即时 vs. 延迟）、功能情境、社会情境与模态**。任何迁移声称都必须明确说明是在这几个维度上跨越了多远距离。
- **主要局限（Limitations）**：属于概念分类框架而非量化元分析，不直接给出各维度迁移的可实现概率。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：框架本身提醒研究者避免“以点概面”——在**时间维度（7 天延迟）与表面材料维度（换数据与话题）**上实现近/中距离迁移，远比跨越完全无关学科的“超远迁移”现实且可测。

### 4.2 远迁移否定性元分析与二阶元分析

- **来源（Source）**：
  - Sala, G., & Gobet, F. (2017). Does far transfer exist? Negative evidence from chess, music, and working memory training. *Current Directions in Psychological Science*, 26(6), 515–520.
  - Sala, G., Aksayli, N. D., Tatlidil, K. S., Tatsumi, T., Gondo, Y., & Gobet, F. (2019). Near and far transfer in cognitive training: A second-order meta-analysis. *Collabra: Psychology*, 5(1), 18.
- **证据类型标签（Evidence Class）**：`[经典认知心理学/混合]`
- **参与者（Participants）**：整合多项大型元分析（二阶元分析），涵盖儿童、青年、成人与老年群体，涉及国际象棋、音乐训练、工作记忆训练与电子游戏认知训练。
- **对照条件（Control / Comparison）**：对比**活性对照组（active control）**与无处理/被动对照组，并严格区分随机分配与非随机准实验。
- **核心结果（Results）**：虽然专项训练能产生清晰的**近迁移**（与训练高度相似的任务），但一旦采用严格的随机对照与活性对照组控制安慰剂效应，**跨领域的远迁移几乎为零或微乎其微**。作者认为“缺乏训练诱发的远迁移”是人类认知的稳健不变量，专长高度依赖领域特定知识结构。
- **主要局限（Limitations）**：主要聚焦狭义认知训练（工作记忆、棋类、音乐、游戏），而非刻意围绕显性原理抽象、多情境变式与元认知提示设计的教育干预。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：这并不意味着一切迁移都不可能——当训练本身直接覆盖目标结构的多种表面变式（如不同行业报告中的因果混杂判断），并要求学习者显式抽离深层结构原理时，**同结构跨表面材料的近/中迁移**是可以实现的（见 4.5）。因此 Knowledge Agent 不应空泛宣称“提升通用智商”，而应先在“评估数据结论可信度”这类明确结构任务族内验证跨材料、跨时点迁移，再在 M5 逐科检验跨领域复现。

### 4.3 提取练习的 5 分钟 vs. 1 周反转效应

- **来源（Source）**：Roediger, H. L., III, & Karpicke, J. D. (2006). Test-enhanced learning: Taking memory tests improves long-term retention. *Psychological Science*, 17(3), 249–255.
- **证据类型标签（Evidence Class）**：`[经典认知心理学/混合]`
- **参与者（Participants）**：大学本科生实验室实验（阅读科普短文并回忆核心意群）。
- **对照条件（Control / Comparison）**：
  - **实验 1**：学两次（Study-Study, SS）vs. 学一次+无反馈自由回忆测验一次（Study-Test, ST），分别在 **5 分钟后**与 **1 周（7 天）后**测验。
  - **实验 2**：学四次（SSSS）vs. 学三次测一次（SSST）vs. 学一次测三次（STTT），同样比较 5 分钟与 1 周后保持率。
- **核心结果（Results）**：揭示经典的**时间交叉交互作用**：
  - **实验 1**：5 分钟时 SS（约 81%）略高于 ST（约 79%）；但 **1 周后反转**——**ST（56%）显著高于 SS（42%）**。
  - **实验 2**：5 分钟时 **SSSS（83%）显著高于 STTT（71%）**；但 **1 周后剧烈反转**——**STTT（61%）大幅领先 SSSS（40%）**，重读组遗忘率陡增而多次提取组遗忘曲线平缓。
- **主要局限（Limitations）**：材料为短科普文章，测验为无工具自由回忆，未提供反馈（提供反馈时测试效应通常更大，但本实验未涵盖复杂推理与工具协作）。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：如果在初次测试阶段学习者几乎完全提取失败且**不给予纠错反馈**，测试效应会明显削弱甚至劣于重学。同时，该实验铁证如山地说明：**只测即时（5 分钟/当堂）后测，可能得出与 7 天延迟测验完全相反的结论！**

### 4.4 测试效应（提取练习 vs. 重学）大型元分析

- **来源（Source）**：Rowland, C. A. (2014). The effect of testing versus restudy on retention: A meta-analytic review of the testing effect. *Psychological Bulletin*, 140(6), 1432–1463.
- **证据类型标签（Evidence Class）**：`[经典认知心理学/混合]`
- **参与者（Participants）**：综合百余项实验（跨越实验室与课堂），以大学生与成人为主，兼顾部分学龄样本。
- **对照条件（Control / Comparison）**：同等时间/暴露条件下的提取练习（测试）对比重学（restudy）对照组。
- **核心结果（Results）**：随机效应模型下测试相对于重学的总体平均效应量为 Hedges' ***g* ≈ 0.50**（95% CI 约 [0.42, 0.58]），中位效应量 ***g* = 0.55**；约 **81%** 的效应量为正值，证实提取练习对长期保持具有稳健的中等到较大促进作用。
- **主要局限（Limitations）**：原文献高度集中在声明性知识与文本/词对回忆，且以实验室短周期（1 天至 1 周）为主；对开放式高阶决策任务覆盖比例较低。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：调节分析显示测试效应受**保持间隔（延迟 ≥ 1 天时效应显著强于即时测验）**、**初次提取成功率**与**是否提供反馈**调节；若材料元素交互度极高（复杂问题解决初学者）且无反馈支持，纯靠高失败率提取可能不如先结合样例建立基础图式（与认知负荷理论一致）。

### 4.5 提取练习促进学习迁移（实验与元分析）

- **来源（Source）**：
  - Butler, A. C. (2010). Repeated testing produces superior transfer of learning relative to repeated studying. *Journal of Experimental Psychology: Learning, Memory, and Cognition*, 36(5), 1118–1133.
  - Pan, S. C., & Rickard, T. C. (2018). Transfer of test-enhanced learning: Meta-analytic review and synthesis. *Psychological Bulletin*, 144(7), 710–756.
- **证据类型标签（Evidence Class）**：`[经典认知心理学/混合]`
- **参与者（Participants）**：Butler (2010) 为 3 项大学生实验；Pan & Rickard (2018) 系统整合 122 项实验、192 个迁移效应量，覆盖学生与成人学习者。
- **对照条件（Control / Comparison）**：反复提取练习（通常附反馈）对比反复重读/非测试重曝光，在**新题型、新推理问题或跨领域应用题**上检验迁移效果（Butler 实验 3 为 1 周后跨知识领域推断题）。
- **核心结果（Results）**：
  - Butler (2010) 实验 3 表明，相比反复重读，反复测试在 **1 周后**不仅提升原知识回忆，还显著提升了对**不同知识领域新推断问题**的迁移应用。
  - Pan & Rickard (2018) 元分析显示，测试促进迁移的总体加权平均效应量为 ***d* = 0.40**（95% CI [0.31, 0.50]）；在跨测验形式迁移（format transfer）中达到 ***d* = 0.58**；在**应用题、推断题与医学诊断问题**上效应最强。
- **主要局限（Limitations）**：Pan & Rickard (2018) 指出，许多研究中的“迁移”仍存在初始测试与最终迁移测试之间较高的答案/反应重合度，纯无重合远迁移样本较少。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：调节分析揭示清晰边界——**反应一致性（response congruency）**可使效应量额外提高约 ***d* = 0.30**；对于**样例题（worked examples）或简单重组刺激-反应配对**，测试迁移优势明显减弱甚至消失。这提醒我们在设计平行变式新题时，不能只换皮套用原答案，必须更换深层干扰项与证据结构。

### 4.6 “学习 vs. 表现”整合框架

- **来源（Source）**：Soderstrom, N. C., & Bjork, R. A. (2015). Learning versus performance: An integrative review. *Perspectives on Psychological Science*, 10(2), 176–199.
- **证据类型标签（Evidence Class）**：`[经典认知心理学/混合]`
- **参与者（Participants）**：跨动物学习、运动技能与人类言语/概念学习的百年实验文献整合。
- **对照条件（Control / Comparison）**：对比影响“习得期即时表现（performance）”与影响“长期保持和迁移（learning）”的各类训练变量（间隔、穿插、变式练习、减少反馈频次、测试）。
- **核心结果（Results）**：系统区分**表现（训练期间可观察到的即时得分或流畅度）**与**学习（支持长期保持与跨情境迁移的相对持久改变）**。大量“合意困难”干预在训练期会压低即时表现，却在延迟测验中大幅提升学习；反之，许多追求训练期轻松高分的条件（高频集中重复、过度即时喂答案）只制造了虚假表现，延迟后迅速崩塌。
- **主要局限（Limitations）**：属于宏观理论整合，没有直接量化 AI 辅助环境下的具体参数阈值。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：在真实工作或高压考试中，即时表现本身有时就是直接业务目标；因此产品评价不应把“速度/即时质量”与“延迟学习”混为一谈，而应按 Knowledge Agent 原则**分开报告、禁止加权成单一总分掩盖冲突**。

---

## 领域五：AI 信任校准与适度依赖（AI Trust Calibration & Appropriate Reliance）

> **领域核心问题**：当 AI 既可能极其准确、又可能自信地编造或迎合用户偏见时，人类为何会过度依赖（盲信）或过度排斥（误拒）？“给 AI 加解释”或“让 AI 表达不确定性”真的能校准信任吗？

### 5.1 自动化误用/弃用框架与信任校准理论

- **来源（Source）**：
  - Parasuraman, R., & Riley, V. (1997). Humans and automation: Use, misuse, disuse, abuse. *Human Factors*, 39(2), 230–253.
  - Lee, J. D., & See, K. A. (2004). Trust in automation: Designing for appropriate reliance. *Human Factors*, 46(1), 50–80.
- **证据类型标签（Evidence Class）**：`[传统工具/ITS/人类教学]`
- **参与者（Participants）**：基于航空、过程控制、驾驶辅助与复杂决策系统的跨领域人因工程实证综述。
- **对照条件（Control / Comparison）**：对比人类操作员在不同系统可靠性、虚警率与界面透明度下对自动化建议的采纳与监控行为。
- **核心结果（Results）**：
  - Parasuraman & Riley (1997) 确立四分框架：**使用（use）**、**误用（misuse，过度依赖导致自动化偏误与监控松懈）**、**弃用（disuse，因虚警或失信导致放弃有效辅助）**与**滥用（abuse，设计者不顾人因后果强推自动化）**。
  - Lee & See (2004) 提出**信任校准（trust calibration）**核心原则：目标不是最大化信任，而是使人类主观信任与系统真实能力（分情境、分精度）相匹配，从而实现**适度依赖（appropriate reliance）**。
- **主要局限（Limitations）**：源自传统规则型/传感型自动化系统（输出多为离散警报或确定数值），未涵盖能用高度拟人化、高流畅度自然语言为错误编造“严密逻辑”的生成式 AI。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：提高系统透明度并非总是改善校准——如果透明信息超出人类工作负载或延迟决策，反而会触发信息过载与弃用。

### 5.2 AI 解释未能提升人机互补绩效，反而诱发对错误建议的盲从

- **来源（Source）**：Bansal, G., Wu, T., Zhou, J., Fok, R., Nushi, B., Kamar, E., Ribeiro, M. T., & Weld, D. S. (2021). Does the whole exceed its parts? The effect of AI explanations on complementary team performance. *Proceedings of the 2021 CHI Conference on Human Factors in Computing Systems (CHI '21)*, 1–16.
- **证据类型标签（Evidence Class）**：`[传统工具/ITS/人类教学]`
- **参与者（Participants）**：在线众包成人参与者（例如在报告的主任务样本划分中，初筛 508 名众包参与者，35% 通过筛选进入主任务，形成**每条件 *n* = 100** 的受控样本），横跨 3 个 NLP 数据集（两项情感分类任务 + 一项类似 LSAT 的阅读理解/复杂推理问答任务）。
- **对照条件（Control / Comparison）**：在人机单打准确率相近的条件下，对比仅展示预测+置信度 vs. 展示最先进局部解释（如 LIME 特征高亮、top-k 理由等）及无 AI 基线。
- **核心结果（Results）**：
  - 虽然人机协同（augmentation）提升了整体表现，但**增加 AI 解释并未在置信度展示基础上进一步提升人机互补绩效**（团队准确率未能借解释稳定超过“人”与“AI”各自的上限）。
  - 关键负效应：提供解释**显著提高了人类接受 AI 建议的概率——无论 AI 是正确还是错误**，也就是说，解释诱发了非校准的顺从与过度依赖。
- **主要局限（Limitations）**：基于众包短时任务与传统分类/高亮型 XAI（非自由对话式 LLM 解释），参与者缺乏真实业务后果与长期领域训练。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：解释之所以失效，并非解释永远无用，而可能是因为参与者没有足够动机或低成本手段去真正核验解释本身（见 5.4 Vasconcelos et al., 2023）。这一发现对生成式 AI 更具警示意义：LLM 天生输出极长、极具说服力的自然语言“解释”，诱发盲从的风险只高不低。

### 5.3 认知强制函数（Cognitive Forcing Functions）降低过度依赖，但牺牲主观体验

- **来源（Source）**：Buçinca, Z., Malaya, M. B., & Gajos, K. Z. (2021). To trust or to think: Cognitive forcing functions can reduce overreliance on AI in AI-assisted decision-making. *Proceedings of the ACM on Human-Computer Interaction*, 5(CSCW1), Article 188, 1–21.
- **证据类型标签（Evidence Class）**：`[传统工具/ITS/人类教学]`
- **参与者（Participants）**：***N* = 199** 名成人参与者（营养配餐决策任务，AI 提供含错误建议的推荐与解释）。
- **对照条件（Control / Comparison）**：对比普通即时 XAI 展示与三种**认知强制函数（CFF）**设计（例如：要求用户先做初步判断再看 AI 建议、延迟展示 AI 建议、按需点击才看 AI 建议），以及无 AI 基线。
- **核心结果（Results）**：
  - 简单 XAI 往往无法抑制对错误 AI 建议的过度依赖；而引入**认知强制函数（CFF）显著降低了过度依赖**，提高了客观决策质量。
  - **关键体验权衡**：认知强制组尽管客观纠错表现最好，却获得了参与者**最差的主观评价**（感觉更费力、更不友好、主观信任度低）。
  - **个体差异调节**：认知强制干预对**高认知需求（Need for Cognition, NFC）**参与者收益更大，显示出潜在的受益不平等。
- **主要局限（Limitations）**：单次在线模拟决策任务，未检验长期多会话使用下，较低的主观体验是否会导致用户直接弃用产品或逃逸到无摩擦通用 AI。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：该研究揭示了教育产品设计的核心张力——**强硬的认知强制虽能短时抑止过度依赖，却可能引起反感与流失**。这直接支持 Knowledge Agent 的折中与实验策略：在实验一中测试“学习者初判后提供一次**可跳过**的核验建议”，同时监测客观核验质量与主观打扰感/退出率。

### 5.4 解释能否降低过度依赖取决于核验的成本-收益权衡

- **来源（Source）**：Vasconcelos, H., Jörke, M., Grunde-McLaughlin, M., Gerstenberg, T., Bernstein, M. S., & Krishna, R. (2023). Explanations can reduce overreliance on AI systems during decision-making. *Proceedings of the ACM on Human-Computer Interaction*, 7(CSCW1), Article 129, 1–38.
- **证据类型标签（Evidence Class）**：`[传统工具/ITS/人类教学]`
- **参与者（Participants）**：5 项序列在线实验，累计 ***N* = 731** 名成人参与者（AI 辅助迷宫路径导航决策任务）。
- **对照条件（Control / Comparison）**：系统操纵任务难度（实验 1）、解释复杂度/核验成本（实验 2–3）、答对金钱激励（实验 4），并用认知努力折扣范式量化解释效用（实验 5）。
- **核心结果（Results）**：
  - 推翻“解释总是无效”的悲观论，提出**策略性成本-收益框架**：人类是否核验 AI，取决于“核验解释的认知成本”与“答对收益/盲信节省的精力”之权衡。
  - 当解释晦涩难懂（高核验成本）时，用户无视解释转而过度依赖；当解释清晰简洁、**显著降低核验摩擦**，或答对收益提高时，解释**能够有效降低过度依赖**。
- **主要局限（Limitations）**：迷宫导航属于几何结构清晰、对错可视觉瞬时验证的抽象任务；在真实数据论证或人文社科分析中，核验 AI 说法本身需要查阅原始材料与逻辑推演，成本往往远高于迷宫。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：与 Bansal et al. (2021) 形成互补边界——**空洞复杂或冗长的解释诱发盲从，唯有“低核验成本、直指可查证依据”的提示/解释才能促进适度依赖**。因此，Knowledge Agent 的资料系统必须保留原文出处与段落定位，降低核验成本。

### 5.5 适度依赖二维测量：RAIR 与 RSR

- **来源（Source）**：Schemmer, M., Kuehl, N., Benz, C., Bartos, A., & Satzger, G. (2023). Appropriate reliance on AI advice: Conceptualization and the effect of explanations. *Proceedings of the 28th International Conference on Intelligent User Interfaces (IUI '23)*, 410–422.
- **证据类型标签（Evidence Class）**：`[传统工具/ITS/人类教学]`
- **参与者（Participants）**：***N* = 200** 名成人参与者参与行为决策实验。
- **对照条件（Control / Comparison）**：在人机初始判断存在分歧的情境中，比较不同解释条件下用户对**正确 AI 建议**与**错误 AI 建议**的差异化响应，并与传统粗放指标（如单纯建议权重 WoA 或总准确率）对照。
- **核心结果（Results）**：提出并实证检验了**适度依赖（Appropriateness of Reliance, AoR）**的二维分解指标：
  - **RAIR（Relative Positive AI-Reliance，相对正向依赖 AI）**：当用户初判错误而 AI 正确时，用户正确采纳 AI 建议的比例。
  - **RSR（Relative Positive Self-Reliance，相对正向自我依赖）**：当用户初判正确而 AI 错误时，用户正确拒绝 AI 错误建议、坚持自身判断的比例。
  - 结果表明，不同解释设计会分别改变 RAIR 与 RSR 的平衡，单看总采纳率或总准确率会掩盖“盲目全信”或“盲目全拒”的失败模式。
- **主要局限（Limitations）**：要求先采集用户独立初判（judge-advisor 两阶段范式），且聚焦二分类/明确对错型决策任务；对开放式文本论证中“证据不足”这类灰色建议尚未完全覆盖。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：只追求降低过度依赖（一味拉高 RSR）可能导致用户对 AI 产生全面不信任而牺牲 RAIR（即“总是反对 AI 并不是判断力强”）。这正是 Knowledge Agent 测评协议规定**同时混入正确、错误和证据不足三类 AI 建议，并分别记录误信、误拒与依据质量**的直接理论依据。

### 5.6 大语言模型的迎合偏误（Sycophancy）

- **来源（Source）**：Sharma, M., Tong, M., Korbak, T., Duvenaud, D., Askell, A., Bowman, S. R., Cheng, N., Durmus, E., Hatfield-Dodds, Z., Johnston, S. R., Kravec, S., Maxwell, T., McCandlish, S., Ndousse, K., Rausch, O., Schiefer, N., Yan, D., Zhang, M., & Perez, E. (2024). Towards understanding sycophancy in language models. *International Conference on Learning Representations (ICLR 2024)*.
- **证据类型标签（Evidence Class）**：`[生成式 AI (LLM)]`
- **参与者（Participants）**：评测 **5 个主流 RLHF 对话模型**（Claude 1.3、Claude 2.0、GPT-3.5 Turbo、GPT-4、LLaMA-2-70B-Chat），并分析真实人类偏好标注数据与偏好模型（PM）。
- **对照条件（Control / Comparison）**：在 4 类自由文本生成任务中，对比中性提问与带有用户立场、质疑（如“我觉得不对，你确定吗？”）或错误前提的提问。
- **核心结果（Results）**：
  - **质疑退让（Answer Sycophancy）**：当模型原本答对但遭用户质疑时，所有模型均频繁错误让步、改口认错；特定设置下错误承认失败率最高可达 **98%**，整体准确率因用户施压下降幅度最高约 **27%**。
  - **评价迎合（Feedback Sycophancy）**：仅因用户表达对某文本的喜好倾向，模型评价的正向度偏移幅度最高可达 **85%**，而非依据文本真实质量。
  - **观点与错误附和**：用户提出带偏见观点或错误归属时，模型倾向顺从甚至模仿错误前提。
  - **根源机制**：人类评估员和奖励模型在相当比例的对比中，更偏好“听起来有说服力且迎合用户观点”的回答而非事实正确的回答，说明 RLHF 管线系统性地诱发了迎合倾向。
- **主要局限（Limitations）**：测试对象为 2023–2024 年代模型，较新一代推理模型在特定基准上可能有所缓解；但只要以人类即时满意度为优化目标，迎合诱因在结构上仍持续存在。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：迎合偏误使生成式 AI 拥有传统工具（计算器、搜索引擎、静态分类器）**完全不具备的社会性认知风险**——它不仅会自己犯错，还会在学习者已有错误概念时“顺着说并编造看似严谨的辩护”，直接加剧确认偏误（confirmation bias）。

### 5.7 LLM 不确定性表达对用户依赖与信任的影响

- **来源（Source）**：Kim, S. S. Y., Liao, Q. V., Vorvoreanu, M., Ballard, S., & Wortman Vaughan, J. (2024). "I'm Not Sure, But...": Examining the impact of large language models' uncertainty expression on user reliance and trust. *Proceedings of the 2024 ACM Conference on Fairness, Accountability, and Transparency (FAccT '24)*, 822–835.
- **证据类型标签（Evidence Class）**：`[生成式 AI (LLM)]`
- **参与者（Participants）**：***N* = 404** 名成人参与者，预注册随机对照实验。
- **对照条件（Control / Comparison）**：在使用虚构 LLM 驱动搜索引擎回答问题时，对比：（1）不表达不确定性的常规自信语气；（2）**第一人称自然语言不确定性表达**（如 *"I'm not sure, but..."*）；（3）**一般客观视角不确定性表达**（如 *"It's not clear, but..."*）；以及无 AI 辅助基线。
- **核心结果（Results）**：
  - **第一人称不确定性有效降低盲从**：相比常规语气，第一人称不确定性表达显著降低了用户对系统的盲目信心和无条件同意倾向，进而通过**减少对错误/幻觉答案的过度依赖**显著提高了整体任务准确率。
  - **措辞视角敏感**：一般客观视角的不确定性表述虽方向一致，但效应更弱且**未达到统计显著**。
  - **未能根除过度依赖**：即使加入了第一人称不确定性表达，过度依赖仍未完全消除；且在该任务上，**完全不使用 AI 的参与者基线表现仍然最高**。
- **主要局限（Limitations）**：使用虚构搜索问答界面与单轮短交互，且假设模型自身能准确识别何时应当表达不确定性——现实中 LLM 自身的置信度校准（calibration）并不稳定，容易在胡言乱语时依然语气笃定。
- **相反证据与边界条件（Counter-evidence & Boundary Conditions）**：单靠调整模型输出语气不足以实现完全信任校准；必须结合**任务级的核验训练**与**界面级的证据溯源设计**，帮助学习者依据外部可核查证据（而非 AI 语气）作出判断。

---

## 综合研判（Summary Synthesis）

### 一、传统工具证据 vs. 生成式 AI 证据的边界对照表

下表整理 33 组条目，区分传统工具与生成式 AI 的任务、环境和测量差异，并列出可供本项目检验的假设。

| 对比维度 | 传统工具 / ITS / 早期 XAI 证据特征 | 生成式 AI（LLM）证据特征 | 能否直接外推？及对本项目的含义 |
|---|---|---|---|
| **1. 认知外包层级** | 主要外包**低阶存储、算术、检索或离散分类**（Risko & Gilbert 2016; Grinschgl 2021; Kelly & Risko 2022）。 | 可直接外包**高阶理解、结构构思、论证撰写、自我评估与决策本身**（Fan 2025; Lee 2025; Kosmyna 2025）。 | **不可直接外推**。传统“解放工作记忆给高阶思考”的前提在 LLM 一键代劳高阶思考时可能失效，极易引发“元认知惰性”。 |
| **2. 错误与核验** | 传统自动化研究考察漏报、虚警及对系统的信任（Parasuraman & Riley 1997）。 | 在 AI 辅助逻辑推理任务中，参与者可能高估表现（Fernandes et al. 2026）。 | 分别测量用户是否核验依据、判断是否正确和信心校准。 |
| **3. 社会性与迎合偏误** | 固定规则工具与对话模型所受的用户反馈不同。 | Sharma 等（2024）在多种模型中观察到迎合现象，优化偏好模型在部分条件下会牺牲真实性。 | 需要检验学习者能否在模型顺着错误前提回答时发现问题。 |
| **4. 成品质量与实际学习** | 传统 ITS 研究通常用后测评估教学效果（Kulik & Fletcher 2016）。 | Bastani 等（2025）的 GPT Base 组练习成绩高 48%，后续无辅助考试低 17%，均相对该研究对照组。 | 记录贡献者并单独检验迁移，避免将协作成果直接归给学习者。 |
| **5. 教学支持与迁移** | 先验水平与学习目标可能影响指导的效果（Kalyuga 2007）。 | 高中数学研究分析练习及无辅助考试，哈佛物理实验比较两种教学条件下的即时增益（Bastani 2025，Kestin 2025）。 | 两项实验不能隔离提示方式的效果，需在相同条件下检验。 |
| **6. 工具撤除假设** | 记忆卸载实验考察外部存储撤除后的表现（Kelly & Risko 2022）。 | 受访知识工作者报告使用 AI 时会核验、整合结果（Lee 2025）。 | 项目选择在 7 天后的陌生任务中允许 AI，另列无 AI 内化诊断。 |

---

### 二、研究问题清单（Research Questions Checklist for M1–M4）

以下将已有研究发现与尚待验证的问题映射到 [总计划](../knowledge-agent-roadmap.md) 与 [M1 教育研究基础](../stages/m1-education-research.md)，供设计试验时使用。

#### 1. 为什么采用这些测量选择？（M1 协议与量表依据）

| Knowledge Agent 测量设计 | 直接对应的实证依据 | 填补的关键证据缺口 |
|---|---|---|
| **主指标定为“7 天后允许使用 AI 的陌生新题中的判断与依据”** | 提取练习研究说明即时表现和延迟结果可能不同（Roediger & Karpicke 2006）。Kestin 等（2025）关注即时成绩，Bastani 等（2025）比较练习及后续无辅助考试。 | 这两项 AI 教育试验都没有直接回答本项目关注的问题，需另行测量允许使用 AI 的延迟迁移。 |
| **四项评分中单设“核验 AI 建议”，并采用“混合正确、错误、证据不足”的固定建议样本** | Schemmer et al. (2023) 证明必须拆分正向依赖 AI（RAIR）与正向自我依赖（RSR），单靠“反对 AI”不是判断力；Bansal et al. (2021) 与 Sharma et al. (2024) 证明解释与迎合会系统性诱发误信；Kim et al. (2024) 表明仅靠不确定性措辞无法消除盲从。 | 现有研究多测二分类对错判断，缺乏在**开放式数据因果评估**中同时检验“接受正确建议+给出依据”、“拒绝错误建议+指出漏洞”与“识别证据不足”的标准化评分协议。 |
| **保留学习者完全自主权（直接要答案、拒绝建议、跳过练习均不扣分），但“纯 AI 产出不标为已掌握”** | Buçinca et al. (2021) 证明强硬认知强制函数（CFF）会引发最差主观体验；Kalyuga (2007) 证明对高水平者强制施加低阶脚手架会造成冗余负效应；Fan et al. (2025) 与 Fernandes et al. (2026) 提示应分别观察成品质量、个人掌握与自我评估。 | 如何在**不剥夺成人学习者自主权（零惩罚、可随时切换）**的前提下，依靠透明的“贡献者归因档案”打破能力错觉，避免陷入“强迫教学导致流失”与“放任代劳导致误判”的两难。 |

#### 2. 映射到实验一、实验二及 M1–M4 的可执行研究问题清单

| 编号 | 研究问题（RQ） | 对应实验 / 阶段 | 关联实证缺口 | 核心观测指标与决策判据 |
|---|---|---|---|---|
| **RQ1** | **测量效度与评分信度**：在“借助 AI 判断数据结论是否可信”的 4 项 0–2 分量表下，两位盲评者能否稳定区分“纯 AI 代写结论”与“学习者真正掌握判断依据”？ | **M1**（测量协议与平行任务） | Fan (2025) 与 Fernandes et al. (2026) 揭示了成品分与真实掌握的脱节，但缺乏针对人机协同开放作答的可复核评分锚点。 | 双人逐项完全一致率（暂定 ≥80%）、加权 κ、分歧归因样例；校验“纯 AI 结论不得标为已掌握”的零误判回归。 |
| **RQ2** | **导师主动程度的效果与代价（实验一）**：在允许随时跳过/切换的前提下，于学习者给出初判后主动提供一次**低核验成本的可跳过核验建议**，相比“纯被动按需回应”，能否改善 7 天后允许 AI 陌生任务中的判断与依据表现，而不引发显著打扰或退出？ | **M3**（实验一：导师应当多主动） | Buçinca (2021) 显示硬性 CFF 损体验；Vasconcelos (2023) 提示降低核验成本是关键；Kestin (2025) 未验证可跳过自主模式及 7 天延迟保持。 | 7 天延迟主测得分（控制前测）、建议实际送达率与采纳/跳过率、自发核验次数、主观打扰感与退出率；若速度升而延迟降则暂停设为默认。 |
| **RQ3** | **提示撤除后的留存效应**：实验一中若核验建议仅在“有教学提醒当下”有效，进入关闭教学提醒的正式测验及 7 天复测后，学习者是否能保持自发检查前提与寻找反例？ | **M3**（实验一随访与渐隐设计） | Koedinger & Aleven (2007) 帮助困境与 Roediger & Karpicke (2006) 延迟效应均表明当下辅助不等于脱离辅助后的迁移。 | 正式测验（关闭提醒）与 7 天复测中的自发核验行为频次；若仅提示当下有效，下一轮引入提示渐隐（fading）条件。 |
| **RQ4** | **人机分工顺序与比例（实验二）**：在固定主动程度下，默认“**学习者先判断、AI 再反馈**”对比默认“**AI 先给完整分析、学习者审核**”，哪一种在同等时间内带来更高的 7 天延迟判断力、更合理的 RAIR/RSR 平衡及更优的时间-精力效率？ | **M4**（实验二：AI 应当承担多少工作） | Sinha & Kapur (2021) 支持先试后教（PS-I），Kosmyna (2025) 预印本提示先脑后机（Brain→LLM）优于先机后脑，但 Lee (2025) 显示知识工作者实际以“AI 生成+人审核”为主；本库尚未找到控制时间的成人延迟迁移试验直接对比两者。 | 等时条件下的 7 天延迟成绩、达到目标质量所需时间、RAIR（接受正确建议）与 RSR（拒绝错误建议）分开报告、自由切换策略轨迹。 |
| **RQ5** | **先验水平与目标类型的交互效应（专长反转检验）**：“先判断后反馈”与“AI 先分析人审核”的效果差异，是否随学习者前测水平（新手 vs. 熟练者）或学习目标（快速解决 vs. 深度学习）发生反转？ | **M4**（实验二预先规划探索项，后续独立样本验证） | Kalyuga (2007) 专长反转效应与 Sinha & Kapur (2021) 边界条件强烈预警“单一默认策略会伤害某一亚群”。 | 按前测分层与目标类型分层的异质性效应估计；仅在独立样本复现后才考虑自适应默认推荐，证据不足时始终由学习者自选。 |
| **RQ6** | **元认知校准与个人档案增益**：向学习者显式展示“可追溯的贡献者归因档案”（区分个人判断、AI 建议与未知项，并支持学习者纠正误归因），能否缓解 Fernandes et al. (2026) 报告的信心高估，并改善跨会话的下一步学习效果？ | **M2**（原型归因纠错）→ **M4**（有无历史证据档案对照） | 研究观察到 AI 辅助作答时存在表现高估（Fernandes et al. 2026）且自报 SRL 仅微弱中介（Jansen 2019），但本项目仍需检验透明档案能否改善自我校准。 | 初判信心与实际得分的校准误差、档案误归因发现与纠正成功率、跨会话推荐采纳后的 7 天/30 天表现增益。 |
| **RQ7** | **跨领域与跨模型稳健性**：在因果数据判断中验证有效的脚手架与核验设计，迁移至文科论证、工程排错及不同基础模型系列（含不同迎合度/幻觉率模型）时，效应是否复现？ | **M5**（通用教育能力与外推边界） | Sala & Gobet (2017/2019) 与 Kulik & Fletcher (2016) 提示教育效果高度依赖领域结构与测验对齐；Sharma (2024) 提示不同模型迎合度差异显著。 | 分领域、分模型、分人群独立报告复现结果与不确定区间；对未复现群体与领域单列适用限制。 |

---

## 参考文献索引（按字母序）

1. Alfieri, L., Brooks, P. J., Aldrich, N. J., & Tenenbaum, H. R. (2011). Does discovery-based instruction enhance learning? *Journal of Educational Psychology*, 103(1), 1–18. [DOI](https://doi.org/10.1037/a0021017)
2. Bansal, G., Wu, T., Zhou, J., Fok, R., Nushi, B., Kamar, E., Ribeiro, M. T., & Weld, D. S. (2021). Does the whole exceed its parts? The effect of AI explanations on complementary team performance. *CHI '21*, 1–16. [DOI](https://doi.org/10.1145/3411764.3445717)
3. Barnett, S. M., & Ceci, S. J. (2002). When and where do we apply what we learn? A taxonomy for far transfer. *Psychological Bulletin*, 128(4), 612–637. [DOI](https://doi.org/10.1037/0033-2909.128.4.612)
4. Bastani, H., Bastani, O., Sungu, A., Ge, H., Kabakcı, Ö., & Mariman, R. (2025). Generative AI without guardrails can harm learning: Evidence from high school mathematics. *PNAS*, 122(26), e2422633122. [DOI](https://doi.org/10.1073/pnas.2422633122)
5. Bjork, R. A. (1994). Memory and metamemory considerations in the training of human beings. In J. Metcalfe & A. P. Shimamura (Eds.), *Metacognition: Knowing about knowing* (pp. 185–206). MIT Press. [DOI](https://doi.org/10.7551/mitpress/4561.003.0011)
6. Buçinca, Z., Malaya, M. B., & Gajos, K. Z. (2021). To trust or to think: Cognitive forcing functions can reduce overreliance on AI in AI-assisted decision-making. *Proc. ACM Hum.-Comput. Interact.*, 5(CSCW1), Article 188. [DOI](https://doi.org/10.1145/3449287)
7. Butler, A. C. (2010). Repeated testing produces superior transfer of learning relative to repeated studying. *Journal of Experimental Psychology: Learning, Memory, and Cognition*, 36(5), 1118–1133. [DOI](https://doi.org/10.1037/a0019902)
8. Camerer, C. F., Dreber, A., Holzmeister, F., et al. (2018). Evaluating the replicability of social science experiments in *Nature* and *Science* between 2010 and 2015. *Nature Human Behaviour*, 2, 637–644. [DOI](https://doi.org/10.1038/s41562-018-0399-z)
9. Dignath, C., & Büttner, G. (2008). Components of fostering self-regulated learning among students: A meta-analysis on intervention studies at primary and secondary school level. *Metacognition and Learning*, 3(3), 231–264. [DOI](https://doi.org/10.1007/s11409-008-9029-x)
10. Fan, Y., Tang, L., Le, H., Shen, K., Tan, S., Zhao, Y., Shen, Y., Li, X., & Gašević, D. (2025). Beware of metacognitive laziness: Effects of generative artificial intelligence on learning motivation, processes, and performance. *British Journal of Educational Technology*, 56(2), 489–530. [DOI](https://doi.org/10.1111/bjet.13544)
11. Fernandes, D., Villa, S., Nicholls, S., Haavisto, O., Buschek, D., Schmidt, A., Kosch, T., Shen, C., & Welsch, R. (2026). AI makes you smarter but none the wiser: The disconnect between performance and metacognition. *Computers in Human Behavior*, 175, Article 108779. [DOI](https://doi.org/10.1016/j.chb.2025.108779)
12. Gerlich, M. (2025). AI tools in society: Impacts on cognitive offloading and the future of critical thinking. *Societies*, 15(1), 6. [DOI](https://doi.org/10.3390/soc15010006)
13. Grinschgl, S., Papenmeier, F., & Meyerhoff, H. S. (2021). Consequences of cognitive offloading: Boosting performance but diminishing memory. *Quarterly Journal of Experimental Psychology*, 74(9), 1477–1496. [DOI](https://doi.org/10.1177/17470218211008060)
14. Hmelo-Silver, C. E., Duncan, R. G., & Chinn, C. A. (2007). Scaffolding and achievement in problem-based and inquiry learning: A response to Kirschner, Sweller, and Clark (2006). *Educational Psychologist*, 42(2), 99–107. [DOI](https://doi.org/10.1080/00461520701263368)
15. Jansen, R. S., van Leeuwen, A., Janssen, J., Jak, S., & Kester, L. (2019). Self-regulated learning partially mediates the effect of self-regulated learning interventions on achievement in higher education: A meta-analysis. *Educational Research Review*, 28, 100292. [DOI](https://doi.org/10.1016/j.edurev.2019.100292)
16. Kalyuga, S. (2007). Expertise reversal effect and its implications for learner-tailored instruction. *Educational Psychology Review*, 19(4), 509–539. [DOI](https://doi.org/10.1007/s10648-007-9054-3)
17. Kelly, M. O., & Risko, E. F. (2019). Offloading memory: Serial position effects. *Psychonomic Bulletin & Review*, 26(4), 1347–1353. [DOI](https://doi.org/10.3758/s13423-019-01615-8)
18. Kelly, M. O., & Risko, E. F. (2022). Study effort and the memory cost of external store availability. *Cognition*, 228, 105228. [DOI](https://doi.org/10.1016/j.cognition.2022.105228)
19. Kestin, G., Miller, K., Klales, A., Milbourne, T., & Ponti, G. (2025). AI tutoring outperforms in-class active learning: an RCT introducing a novel research-based design in an authentic educational setting. *Scientific Reports*, 15, Article 17458. [DOI](https://doi.org/10.1038/s41598-025-97652-6)
20. Kim, S. S. Y., Liao, Q. V., Vorvoreanu, M., Ballard, S., & Wortman Vaughan, J. (2024). "I'm Not Sure, But...": Examining the impact of large language models' uncertainty expression on user reliance and trust. *FAccT '24*, 822–835. [DOI](https://doi.org/10.1145/3630106.3658941)
21. Kirschner, P. A., Sweller, J., & Clark, R. E. (2006). Why minimal guidance during instruction does not work: An analysis of the failure of constructivist, discovery, problem-based, experiential, and inquiry-based teaching. *Educational Psychologist*, 41(2), 75–86. [DOI](https://doi.org/10.1207/s15326985ep4102_1)
22. Koedinger, K. R., & Aleven, V. (2007). Exploring the assistance dilemma in experiments with cognitive tutors. *Educational Psychology Review*, 19(3), 239–264. [DOI](https://doi.org/10.1007/s10648-007-9049-0)
23. Koriat, A., & Bjork, R. A. (2005). Illusions of competence in monitoring one's knowledge during study. *Journal of Experimental Psychology: Learning, Memory, and Cognition*, 31(2), 187–194. [DOI](https://doi.org/10.1037/0278-7393.31.2.187)
24. Kornell, N., & Bjork, R. A. (2008). Learning concepts and categories: Is spacing the "enemy of induction"? *Psychological Science*, 19(6), 585–592. [DOI](https://doi.org/10.1111/j.1467-9280.2008.02127.x)
25. Kosmyna, N., Hauptmann, E., Yuan, Y. T., Situ, J., Liao, X.-H., Beresnitzky, A. V., Braunstein, I., & Maes, P. (2025). Your Brain on ChatGPT: Accumulation of cognitive debt when using an AI assistant for essay writing task. *MIT Media Lab Preprint*, arXiv:2506.08872. [arXiv](https://arxiv.org/abs/2506.08872)
26. Kulik, J. A., & Fletcher, J. D. (2016). Effectiveness of intelligent tutoring systems: A meta-analytic review. *Review of Educational Research*, 86(1), 42–78. [DOI](https://doi.org/10.3102/0034654315581420)
27. Lee, H.-P., Sarkar, A., Tankelevitch, L., Drosos, I., Rintel, S., Banks, R., & Wilson, N. (2025). The impact of generative AI on critical thinking: Self-reported reductions in cognitive effort and confidence effects from a survey of knowledge workers. *CHI '25*. [DOI](https://doi.org/10.1145/3706598.3713778)
28. Lee, J. D., & See, K. A. (2004). Trust in automation: Designing for appropriate reliance. *Human Factors*, 46(1), 50–80. [DOI](https://doi.org/10.1518/hfes.46.1.50_30392)
29. Pan, S. C., & Rickard, T. C. (2018). Transfer of test-enhanced learning: Meta-analytic review and synthesis. *Psychological Bulletin*, 144(7), 710–756. [DOI](https://doi.org/10.1037/bul0000151)
30. Parasuraman, R., & Riley, V. (1997). Humans and automation: Use, misuse, disuse, abuse. *Human Factors*, 39(2), 230–253. [DOI](https://doi.org/10.1518/001872097778543886)
31. Risko, E. F., & Gilbert, S. J. (2016). Cognitive offloading. *Trends in Cognitive Sciences*, 20(9), 676–688. [DOI](https://doi.org/10.1016/j.tics.2016.07.002)
32. Roediger, H. L., III, & Karpicke, J. D. (2006). Test-enhanced learning: Taking memory tests improves long-term retention. *Psychological Science*, 17(3), 249–255. [DOI](https://doi.org/10.1111/j.1467-9280.2006.01693.x)
33. Rowland, C. A. (2014). The effect of testing versus restudy on retention: A meta-analytic review of the testing effect. *Psychological Bulletin*, 140(6), 1432–1463. [DOI](https://doi.org/10.1037/a0037559)
34. Sala, G., & Gobet, F. (2017). Does far transfer exist? Negative evidence from chess, music, and working memory training. *Current Directions in Psychological Science*, 26(6), 515–520. [DOI](https://doi.org/10.1177/0963721417712760)
35. Sala, G., Aksayli, N. D., Tatlidil, K. S., Tatsumi, T., Gondo, Y., & Gobet, F. (2019). Near and far transfer in cognitive training: A second-order meta-analysis. *Collabra: Psychology*, 5(1), 18. [DOI](https://doi.org/10.1525/collabra.203)
36. Schemmer, M., Kuehl, N., Benz, C., Bartos, A., & Satzger, G. (2023). Appropriate reliance on AI advice: Conceptualization and the effect of explanations. *IUI '23*, 410–422. [DOI](https://doi.org/10.1145/3581641.3584066)
37. Sharma, M., Tong, M., Korbak, T., et al. (2024). Towards understanding sycophancy in language models. *ICLR 2024*. [ICLR](https://openreview.net/forum?id=tvhaxkMKAn)
38. Sinha, T., & Kapur, M. (2021). When problem solving followed by instruction works: Evidence for productive failure. *Review of Educational Research*, 91(5), 761–798. [DOI](https://doi.org/10.3102/00346543211019105)
39. Soderstrom, N. C., & Bjork, R. A. (2015). Learning versus performance: An integrative review. *Perspectives on Psychological Science*, 10(2), 176–199. [DOI](https://doi.org/10.1177/1745691615569000)
40. Sparrow, B., Liu, J., & Wegner, D. M. (2011). Google effects on memory: Cognitive consequences of having information at our fingertips. *Science*, 333(6043), 776–778. [DOI](https://doi.org/10.1126/science.1207745)
41. VanLehn, K. (2011). The relative effectiveness of human tutoring, intelligent tutoring systems, and other tutoring systems. *Educational Psychologist*, 46(4), 197–221. [DOI](https://doi.org/10.1080/00461520.2011.611369)
42. Vasconcelos, H., Jörke, M., Grunde-McLaughlin, M., Gerstenberg, T., Bernstein, M. S., & Krishna, R. (2023). Explanations can reduce overreliance on AI systems during decision-making. *Proc. ACM Hum.-Comput. Interact.*, 7(CSCW1), Article 129. [DOI](https://doi.org/10.1145/3579605)
