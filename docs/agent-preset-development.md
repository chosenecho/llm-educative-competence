# 官方默认预设与个人记忆实现与审查

[设计规范](agent-preset.md) · [开发导航](README.md) · [统一测试约定](testing.md)

本文供实现者和审查者使用，说明 0.11.0 版本如何在不新增或改写 Agent 预设的前提下，把「一起探索 · Explore Together」的个人记忆与活动能力接入 DSH 官方默认预设，以及在哪里核对证据、修改实现。基线为 DSH 0.3.0-rc.4（见 [testkit/env.toml](../testkit/env.toml)）与该插件 0.11.0。插件仓库在 GitHub 上名为 `explore-together`，本工作区检出的目录是 `dsh-explore-together/`；下文提到 `runtime.mjs`、`agent.mjs` 等文件时，除非特别说明，均相对该插件仓库根目录。文件格式、工具参数和证据规则的完整定义以[插件说明](https://github.com/ChosenEcho/explore-together/blob/main/README.md)为准，测试分层与未验证项见[插件测试说明](https://github.com/ChosenEcho/explore-together/blob/main/TESTING.md)；运行期注入的设计原文与落地差异见 [runtime-injection-plan.md](https://github.com/ChosenEcho/explore-together/blob/main/docs/runtime-injection-plan.md)。

## 1. 当前状态与验证范围

| 层级 | 状态 | 依据 |
| --- | --- | --- |
| L0 静态检查 | PASS | `node ../try-together/testkit/check_plugin.mjs .`；插件 `0.11.0`。 |
| L1 单元测试 | PASS，66/66（2026-12-19 测试审计后；历史 run 为 132/132） | 插件仓库 `npm test`。 |
| L2 真宿主契约 | 审计前 PASS；审计后未重跑 | 隔离打包后的 Host 插件；历史 run `20261219-040902-61250b`。 |
| L3 真 DSH Web + 剧本模型 + Playwright | 审计前 PASS，8/8；审计后未重跑 | 同上历史 run；每个场景 `pageerrors=[]`。 |
| L4 真实模型 | **未验证** | 0.11.0 的架构已改为运行期注入，旧版本的 L4 记录不能沿用。 |

整合报告见 [report.json](../results/runs/20261219-040902-61250b/report.json) 与 [summary.md](../results/runs/20261219-040902-61250b/summary.md)。这是测试审计前的历史 run，审计后未重跑 L2/L3。本轮 8 个正式 L3 场景分别覆盖：官方标准模式下的记忆工具与默认档案/改名；官方聊天、极简、PTC、创造模式的注入；活动事件跨会话；文件渐进读取与原子拆分；记忆授权边界。它们都是真宿主加剧本模型，证明工具链、注入时机、可见性和界面机制，**不能证明真实模型会主动、恰当地选择记忆工具**；真实模型评估需另行授权、重复并单独记录。

本轮正式 L3 只加载「一起探索」插件及官方预设，没有把写作、阅读、画画与新的运行期注入组合联跑。“关闭记忆后领域工具照常”是设计验收要求，仍需在跨插件场景中单独核对。已有的跨领域视图回归可参考 [series-p07-views.yaml](../tests/scenarios/series-p07-views.yaml)（只加载写作、阅读、画画，不含记忆插件），在本轮不作为运行期注入证据。总仓的 [series-preset-writing.yaml](../tests/scenarios/series-preset-writing.yaml) 已同步到 0.11.0：插件键使用 `explore-together`，不再选择独立预设（使用官方默认标准模式），并断言自动附带的三个记忆工具；该场景本轮未运行 L3，不能当作已通过证据，应在后续跨插件回归中核对。桌面端在当前进程重启后的实机界面也未在本轮重新验证。

## 2. 架构与文件落点

```text
DSH profile
├─ 官方默认预设声明（standard / chat / ptc / minimal / cordis）：原样使用，不复制、不覆盖
├─ dsh-explore-together（Host 设置插件）
│    ├─ 设置页与个人空间 API、记忆开关、改名
│    └─ 空档案表时 ensureDefaultProfile()
└─ dsh-explore-together/runtime（Host 注入插件）
     ├─ 启动时 ensureDefaultProfile()，并用 session/event 维护当前回合的工具回执缓存
     ├─ 监听 agent/created、agent-preset/selected、agent/status
     ├─ 用实际 preset 判断是否在允许列表
     └─ 在 agent.ctx.effect 内
          ├─ systemPrompt.context：dsh-explore-together（required:true、interpolate:false）
          └─ tools.register：explore_together_recall / remember / memory
               └─ chat 另需先安装过滤型 NativeToolRegistry root
```

| 文件 | 在 0.11.0 中的职责 |
| --- | --- |
| `cordis.patch.yml` | 只有两个 Host 条目：`dsh-explore-together`（设置与 API）和 `dsh-explore-together/runtime`（记忆注入）。没有旧预设补丁行，不加载 `@deepseek-ai/dsh-agent-preset` 或官方预设插件列表。 |
| `package.json` | 版本 0.11.0；导出 `.`、`./runtime`、`./client`、`./package.json`。`./preset`、`./agent` 已移除。 |
| `runtime.mjs` | Host 插件 `apply`：校验允许列表、连接数据库、订阅事件、按实际预设注入或释放、处理空白会话重绑定、chat 延期路径和卸载清理。 |
| `agent.mjs` | 不再作为预设子插件加载。`createMemoryAgent(db)` 返回 `attach(agent)`、`observe(ctx)`、`dispose()`、`contextText(session)`；在一次 `agent.ctx.effect` 内注册一个 required 上下文和三个工具，并回滚失败的半组注册。 |
| `guidance.md`、`usage.md` | 运行期读取为 `MEMORY_RULES`，与 L1 一起拼入 required 上下文；不再注册为 persona 变量，也不依赖某个角色前缀引用它们。 |
| `profiles.mjs`、`index.mjs` | `DEFAULT_PROFILE_NAME`、`ensureDefaultProfile`、`renameProfile`；设置 Host 插件启动时自动建档，HTTP 增加 `rename` 动作，并对极端空表兜底。 |
| `personal-space.mjs`、`client.js` | 默认档案直接进入个人空间；档案名称输入与保存，刷新空间、会话头 Owner 和默认列表；关闭/开启等管理界面。设置页入口显示名为「一起探索 · Explore Together」，路由为 `/explore-together/settings`，客户端请求带 `X-Explore-Together-Settings: 1` 头。 |
| `memory-files.mjs`、`memory-context.mjs`、`memory-remember.mjs`、`memory-safety.mjs` | Markdown 文件存储与原子校验、九份根文件和 `MEMORY.md` 索引、L1 与按需读取/词法搜索、显式写入的文件变更与证据、授权与凭据判断。文件是语义记忆的唯一来源。 |
| `runtime-inject.test.mjs`、`agent-tools.test.mjs`、`profiles.test.mjs`、`settings-new.test.mjs` | 运行期注入与重绑定、required 上下文与三工具、默认档案/关闭/改名的主要 L1 落点。 |

`preset.mjs`、`preset.test.mjs`、`./preset` 与 `./agent` 导出、旧预设补丁行，以及旧 persona 变量的提供代码均已删除。当前代码不再读取或复制官方 `standard.patch.yml` 之类的预设声明。`runtime.mjs` 声明的 Host 服务为 `['agentPresets', 'tools', 'systemPrompt', 'agents']`；允许列表默认是 `standard`、`chat`、`ptc`、`minimal`、`cordis`，可由 `config.presets` 显式覆盖，空数组合法地禁用所有注入。新增官方默认预设时，应更新该列表并补行为测试，而不是扩大为“任意预设”。

## 3. 事件时序与生命周期

| 触发或阶段 | 实际处理 |
| --- | --- |
| Host 插件激活 | `runtime.apply(ctx, config)` 先校验 `config.presets`，再打开数据库；若档案表为空则 `ensureDefaultProfile`。随后创建 `createMemoryAgent(db)`，用 `memory.observe(ctx)` 订阅 `session/event`，建立 `agent -> 注入句柄` 的映射并注册事件监听。设置 Host 插件也会自动建档，两个入口都幂等。 |
| `agent/created` | 事件是串行且被等待的，Agent 创建完成前会等待监听器，因此这里注册的上下文和工具能出现在第一次模型请求中。处理器检查 `payload.signal.aborted`，调用 `syncAgent(payload.agent)`；任何异常只记录诊断，不让官方 Agent 创建失败；核心注册失败时回滚该 Agent 的整组注册，普通对话继续。 |
| 判定实际预设 | 优先 `ctx.agentPresets.composedPreset(agent.ctx)`，拿不到字符串时回退 `presetForSession(agent.session)`。Host 的 `ctx.agentPresets` 才是权威服务，`agent.ctx` 上并没有 `agentPresets`。未知、缺失、自定义和内部预设都不注入。 |
| 允许的非 chat 预设 | 若同一 Agent 已有同一预设的注入则 no-op；换到另一个允许预设时先释放旧句柄再重新 attach。`attach` 在单个 `agent.ctx.effect(mount)` 内注册上下文与三个工具，并按 session id 去重。新的 Agent 对象替换同一 session 的旧句柄。 |
| 非目标预设 | 若该 session 之前有注入则释放并删除映射，不留下工具、规则或 L1。 |
| `agent-preset/selected` | 空白会话在首轮前切换预设时，DSH 会重绑定同一个 live Agent，但不再次触发 `agent/created`。运行时按 `sessionId` 用 `ctx.agents.get(sessionId)` 找 live Agent，再 `syncAgent`：同 Agent 同预设 no-op；其他允许预设释放旧注入后重注；非目标预设只释放。切到自定义预设因此不会泄漏记忆。 |
| `agent/status` | 只在 `payload.status === 'running'` 且允许 `chat`、实际预设为 `chat` 时触发 `ensureChatInjection`。这是同步调用，位于首轮第一个请求组装之前；其他预设和别的状态在此分支被忽略。 |
| `session/event` | 仅用于当前回合内存回执：关注 `tool/call` 中的 `reading_document`/`writing_editor` 和真实形状的 `tool/result`（消息在 `event.data.message`）；在 `turn/start`、`turn/end`、真实 `user/message` 时清空。回执不自动落盘，只有同一回合显式 `explore_together_remember.activity.receipt` 才被校验后引用。 |
| 卸载 / HMR | 插件自身的 effect 清理函数取消三个事件监听，释放 `injected` 中所有记忆注入句柄，清空映射，停止 `observe`，并 `memory.dispose()`。Agent scope 自行释放时也会清理注册。**chat 的过滤型工具 root 是唯一例外：插件不 dispose 它，见第 5 节。** |

幂等性由 Agent 对象上的 `WeakMap`、按 session id 的 `injected` 映射和 `handle.disposed` 状态共同保证。重复 `agent/created`、重复选择同一预设或重载插件都不会重复注册同一组上下文/工具；旧句柄释放后再注入会得到新的闭包。`agent-preset/selected` 与 `agent/status` 的处理器也都捕获异常并只记录警告，避免记忆注入故障阻断普通对话。

## 4. required 上下文与三个工具

`agent.mjs` 的 `attach` 在同一 `agent.ctx.effect` 中做两件事：

1. 调用 `agentCtx.systemPrompt.context({ name: 'dsh-explore-together', order: 500, required: true, interpolate: false, text: input => contextText(input?.agent?.session ?? input?.session) })`。
2. 调用 `agentCtx.tools.register(definition)` 三次，分别注册 `explore_together_recall`、`explore_together_remember`、`explore_together_memory`；定义在每个 Agent 上新建。任何一次注册抛错会清理已经完成的注册再抛出，避免留下半组工具/上下文。

`contextText` 每次按当前会话求值：

- 有档案且已开启：`guidance.md` 与 `usage.md` 的静态规则（`MEMORY_RULES`），加自动生成的 `MEMORY.md`（L1）。不包含九份主题文件正文，不调用整理模型。
- 没有档案、档案已关闭或内部不可用：只返回对应的状态句，不包含使用规则与 L1。关闭状态仍保留管理工具的入口。
- `interpolate: false` 使记忆文本按字面进入上下文，不被当成提示词模板展开；`required: true` 是让它在完整 persona 和运行时上下文抑制下仍保留的关键，而不是普通 section 或非必需 context 能替代的。

**为什么必须是 required 上下文：** `chat` 与 `minimal` 的官方 persona 使用 `complete: true` 且 `includeRuntimeContext: false`。完整 persona 会压掉其他静态 section，非必需的运行时/动态上下文也会被 `suppressRuntimeContext()` 压掉，普通 `systemPrompt.section` 或变量都无法保证到达模型。DSH 的组装逻辑会保留 `required: true` 的运行时上下文，所以规则与 L1 放在这里，才能不改官方 persona 又让全部五个官方默认预设都看到记忆规则。这是在插件侧对 rc.4 组装行为的适配，不是给官方预设新增某种注入配置，也不修改 DSH 应用文件或官方预设声明。

这一取舍也决定了几条硬约束：不要改回 `complete: true` 的自定义 persona，不要注册第二个完整角色，不要恢复 persona 变量或只注册普通 section；修改提示词后必须核对实际请求，而不仅是源码里已注册。三个工具的名字集中在 `agent.mjs` 的 `MEMORY_TOOL_NAMES`，`runtime.mjs` 的 `CHAT_TOOL_ALLOWLIST` 复用它；改名字时须同步场景、PTC 脚本、README 和 TESTING，不保留旧别名。

## 5. 官方预设工具面与 chat 特例

| 预设 | 运行期呈现方式 | rc.4 隔离环境记录 |
| --- | --- | --- |
| `standard`、`cordis` | Agent 作用域注册的三个工具由各自工具 root 暴露；上下文仍是 required。 | 顶层工具 33 → 36，要求角色与原有工具保持不变。 |
| `minimal` | 同上；完整 persona 不会压掉 required 上下文。 | 顶层工具 3 → 6。 |
| `ptc` | 三个工具由 PTC 运行时提供给程序内的 `tools`；不额外增加顶层 schema。 | 顶层仍只有 `run_code`；程序内 `tools.explore_together_recall(...)` 可执行并返回记忆内容。 |
| `chat` | 官方原生 root 的允许列表会过滤 Agent 自有注册，需安装过滤型 root。 | 首轮请求工具为 `web_fetch` + 三个记忆工具，共 4 个；没有 `cua_run_code`，官方角色前缀保持。 |

这些数量只对应 rc.4 与当前 provider 和隔离环境，会随 DSH 官方版本、工具可用性和配置变化。回归应核对原有官方工具集合仍在、三个记忆工具可用（或 PTC 程序绑定可用），不要把 33/36 写死。

### chat 的实际实现

`chat` 官方的 native tool registry 使用包含 `web_search`、`web_fetch` 的 allowlist，实测会把 Agent 自有注册也过滤掉，因此只执行 `agent.ctx.tools.register()` 后模型看不到三个记忆工具。运行时在首轮 `agent/status` 变为 `running` 的同步回调中执行 `ensureChatInjection(agent)`：

1. 在 `agent.ctx.effect` 内，用 `createChatToolRoot(new NativeToolRegistry('dsh-explore-together chat tool root'))` 作为过滤包装。包装的 `register`/`include` 委托给底层 registry，`get`/`getAll` 只暴露 `web_search`、`web_fetch` 和三个记忆工具；`cua_run_code` 等其他工具都不在结果中。
2. 用 `agentCtx.tools.setRoot(...)` 把该 root 安装在 Agent 作用域，然后 `attachInjected(agent, key, 'chat')` 注册 required 上下文和三个工具。
3. 这个 root 必须常驻 Agent scope 生命周期，**不能**在插件卸载、HMR 或预设切换时 `dispose`：`setRoot` 的 disposer 会让 Agent 的工具注册表不可用，且不会回退到父 root；释放后 Agent 无法继续正常使用工具。插件卸载只释放自己记录的记忆注入句柄（`injected`），root 随 Agent scope 销毁。`globalThis[Symbol.for('dsh-explore-together.runtime.chat-roots')]` 的 WeakSet 记录已安装 root 的 Agent 作用域，防止 HMR 后重复 `setRoot`。
4. `syncAgent` 遇到 `chat` 时只释放该 session 旧的记忆注入，不立即 attach，也不在 `agent/created`/`agent-preset/selected` 里安装 root；必须等到首轮 `running`。因此从 `standard` 空白会话切到 `chat`，旧注入会在切换时释放，chat 的首个请求前再同时装好过滤 root、工具和 required 上下文。

实际验证时，`chat` 要看请求中的工具列表确实只有官方网页工具与三个记忆工具，且 `cua_run_code` 之类不出现；`web_search` 在过滤放行集合内，但本机 provider 不可用时请求中可能只出现 `web_fetch`，这不等于 root 没有放行它。

## 6. 默认档案、改名、关闭与文件记忆

### 启动建档与首次文件初始化

`profiles.mjs` 的 `ensureDefaultProfile(db, options)` 只在 `profiles` 表完全为空时，用一条带 `NOT EXISTS` 的 `INSERT` 创建名为“我的记忆”（可传 `options.name`）的档案，设置 `since` 为当前时间并更新 `selection`；整个写入在 SQLite savepoint 中，重复或并发调用不会创建第二个。已有任何档案行时返回当前档案且不修改；已关闭（`since IS NULL`）的档案不会因重启或升级重新开启。设置 Host 插件和 runtime 都会调用它，runtime 在 attach 前也有空表兜底。

档案行创建与文件初始化分开：文件存储由 `MemoryStore.ensure()`（设置页加载个人空间、`recall`/`remember` 等访问文件时）在 `memory/` 下准备九份根文件和自动生成的 `MEMORY.md`；不要误写为 `ensureDefaultProfile` 自身写入九份文件。空档案也有九类“暂无记录”的入口，设置页不再有必须先完成的建档门。

### 改名和关闭

- `renameProfile(db, id, name)` 与创建共用名称规则：字符串、trim 后非空、不超过 64 字符、无控制字符。它只更新 `profiles.name`；`uuid`、`since`、`generation`、`created`、`selection`、会话绑定和文件目录都不变。Host API 的 `rename` 动作返回统一错误码，客户端保存后刷新个人空间、会话头 Owner 徽标和默认档案列表。界面显示名不是目录名，也不是会话语义绑定。
- 关闭档案记忆后，`contextText` 只返回关闭状态句，不再包含规则与 L1；`explore_together_recall`、`explore_together_remember` 返回 `disabled` 类错误；三个工具的 schema 可以仍然注册。用户明确要求时，`explore_together_memory` 仍可执行状态、开启、关闭等管理动作（管理搜索等仍按明确请求工作）。普通 Agent、官方工具和领域工具不经过这个开关，继续使用。
- 档案开关、关闭后的只读/写入拒绝、管理动作和默认名都有 L1 与 L3 落点：`profiles.test.mjs`、`settings-new.test.mjs`、`agent-tools.test.mjs`、`runtime-inject.test.mjs`，L3 标准场景中的默认“我的记忆”与改名步骤。

### 文件记忆的不可变边界

每个档案的语义记忆只在插件数据目录 `$DSH_HOME/explore-together/profiles/<profile-uuid>/memory/` 中：九份主题根文件加可递归拆分的子文件。`MEMORY.md` 由程序根据九份根文件的 `name`、`description`、`updated` 自动生成，是只读的 L1 索引，不是第二份可编辑记忆；写入、删除、归档或拆分成功后重建。正文细节只能通过 `explore_together_recall` 读取，归档默认不参与 L1、默认召回和普通读取。

主模型在对话中显式调用 `explore_together_remember` 才更新：`evidence` 必须是当前回合用户真实消息的逐字片段；`changes` 原子提交根文件替换、子文件创建/删除/移动等；结构化 `activity` 由服务端生成 `memory/activities/<activity-id>/<event-id>.md` 事件文件，模型不手写。活动回执只可绑定同回合真实成功且结果可见的读写工具结果，不能替代用户原话证据。没有自动整理、额外模型、权重/分数、向量依赖或旧表迁移；旧的 `explore_together_read`、`activity_search`、`activity_read`、`explore_together_note` 不再暴露。完整规则见插件 README，不应在本文另立一套。

## 7. 测试入口与如何检查、修改

### 已有测试入口

在插件仓库根（本工作区 `dsh-explore-together/`）运行：

```powershell
npm test
node ../try-together/testkit/check_plugin.mjs .
```

在总仓根（本工作区 `try-together/`）运行：

```powershell
python -B testkit/tt.py test explore-together --level L0-L3
python -B testkit/tt.py test explore-together --level L3 --case official-chat-runtime-memory
```

testkit 的插件键为 `explore-together`，解析到仓库目录 `dsh-explore-together`。`tt.py` 的报告写到 `try-together/results/runs/<时间>-<编号>/`。真实模型 L4 不走 `tt.py test --level L4`，需按[统一测试约定](testing.md)另行授权、设定预算并单独记录；不要把剧本场景通过写成真实模型通过。

本轮 8 个正式 L3 场景位于插件 `tests/scenarios/`：`p06` → `official-standard-memory-tools`；`p09-official-chat.yaml`、`p09-official-minimal.yaml`、`p09-official-ptc.yaml`、`p09-official-cordis.yaml` 分别对应四个 `official-*-runtime-memory`；`p07` → `explore-together-activity-followup-tools`；`p08` → `explore-together-file-memory-progressive-recall`；`p10` → `explore-together-memory-authorization-boundaries`。L1 中运行期注入与重绑定的主要落点是 `runtime-inject.test.mjs`，三工具、required 上下文和回执边界在 `agent-tools.test.mjs`，默认档案与改名在 `profiles.test.mjs` 和 `settings-new.test.mjs`。

### 核对实际请求，而不是只搜 system 消息

1. **在模型服务端看真实请求体。** 在隔离宿主里，用不保存正文的观测读取模型收到的 `tools` 和各条 `messages`（包括 system 以及注入的运行时上下文消息）。工具可见性查 `tools[].function.name`；上下文查规则文字与 L1 标题/描述是否在所有角色的消息中被注入，并确认关闭时它们都不在。不能只拼接 `role == 'system'` 的文本，也不能因为没搜到旧预设角色就把“官方角色不变”和“required 上下文到达”一起判为通过。
2. **区分逐请求记录与按轮并集。** [testkit/model.py](../testkit/model.py) 的 `model.offered` 按轮合并，可能掩盖某一请求缺失；场景记录里的 `requests` 是逐请求快照，`each_offered` 和 `system_counts` 才能检查每一步。`allowed_tools` 会先把模型工具裁成聚焦集合，p07/p08/p10 的 `offered` 不是完整工具面；核对完整矩阵必须看未裁剪的 p06/p09 请求，或另行在宿主侧记录。
3. **当前 testkit 快照的边界。** 现有 `requests[]` 保存 `tools`、视图标记和 `system` 中若干标记的计数，不保存完整提示词。它能核对工具名和官方角色前缀，但不能单独证明动态上下文正文已经到达；要验证 required 上下文，应在 [testkit/model.py](../testkit/model.py) / [scenario.py](../testkit/scenario.py) 增加跨全部消息角色的标记断言，或在隔离环境临时读取完整请求后只保留布尔/计数结果。不要将完整提示词、认证头、真实档案或私人原文写入报告。
4. **按预设计核对不同呈现。** `standard`/`cordis` 看顶层工具与官方角色；`minimal` 看 `complete` 下仍有 required 上下文且工具原有 +3；`chat` 看请求工具恰为 `web_fetch`/`web_search`（受 provider 可用性影响）与三个记忆工具，`cua_run_code` 不出现；`ptc` 看顶层只有 `run_code` 且程序内 `tools.explore_together_*` 的调用结果，而不是要求顶层多三个 schema。具体计数只作 rc.4 对照，不作跨版本硬编码。
5. **自定义预设有单独证据层级。** 当前正式 L3 没有加入自定义 preset fixture；`runtime-inject.test.mjs`（含 `standard→chat`、`chat→custom`、`chat→ptc` 等重绑定用例）覆盖了假宿主上的 allowlist 与释放逻辑，M0 POC 曾在真实宿主验证 `poc-custom` 不注入；正式 L3 的隔离仍需新增自定义场景后再声称覆盖。自定义切换后除了看工具列表，还要看下一次请求没有记忆规则/L1。
6. **直接验证用户结果。** 工具返回 `ok` 不等于模型请求正确，也不等于用户看见。L3 还需检查编辑器/画布/阅读视图、页面截图和 `pageerrors`；真实模型是否主动写入、是否过度更新或拒绝/更正，只能由 L4 另行记录。

### 修改落点与回归

| 要改的行为 | 先看/改哪里 | 至少同步的回归 |
| --- | --- | --- |
| 目标预设、允许列表、重绑定、卸载 | `runtime.mjs` 的 `DEFAULT_PRESET_IDS`、`resolvePresetIds`、`syncAgent`、`ensureChatInjection`、清理函数 | `runtime-inject.test.mjs`；五个官方预设场景；空白会话切换；卸载/HMR；若是新增官方预设，更新允许列表并加一条行为测试。 |
| 记忆规则、L1 内容、注入形态 | `guidance.md`、`usage.md`、`agent.mjs` 的 `MEMORY_RULES`/`contextText`/`attach`；保持 `required: true`、`interpolate: false` | `agent-tools.test.mjs` 的上下文断言；chat/minimal 的实际请求；关闭态只剩余状态句；不要恢复变量或普通 section 方案。 |
| 三个记忆工具的名称和 schema | `agent.mjs` 的 `MEMORY_TOOL_NAMES`、`buildTools`；`runtime.mjs` 的 `CHAT_TOOL_ALLOWLIST` 复用名单 | `agent-tools.test.mjs`；p06/p09/p10；PTC 的 `tools.explore_together_*` 脚本；README、TESTING 与本文；不留下旧工具别名。 |
| chat 特殊路径 | `runtime.mjs` 的 `createChatToolRoot`、`CHAT_TOOL_ALLOWLIST`、chat WeakSet 标记和 `agent/status` 分支 | `runtime-inject.test.mjs` 的 filtered root/延迟安装/卸载后仍可用用例；L3 `official-chat-runtime-memory`；不得在卸载时 dispose root。 |
| 默认档案、关闭、改名 | `profiles.mjs`、`index.mjs`、`personal-space.mjs`、`client.js` | `profiles.test.mjs`、`settings-new.test.mjs`；L3 标准场景的默认空间/改名 UI；已有和已关闭档案不被自动修改。 |
| 文件记忆、证据、活动、归档删除 | `memory-files.mjs`、`memory-context.mjs`、`memory-remember.mjs`、`memory-safety.mjs` 及三个工具的实现 | `memory-files.test.mjs`、`memory-context.test.mjs`、`memory-remember.test.mjs`、`agent-tools.test.mjs`；L3 p07/p08/p10。不要引入后台整理/额外模型、权重分数或旧表迁移。 |
| 文档与状态 | 插件 README、TESTING 和本设计/开发文档；报告 run 号 | 更新前重读当前实现与最新报告；未执行的 L4、桌面实机或跨插件场景写“未验证”，不得把旧结果改写成新架构通过。 |

审查顺序建议：先读实际请求和工具面，再看三个工具的调用、文件/证据/活动，再看 UI 与关闭/改名，最后核对文档状态与报告一致。涉及权限、依赖或官方行为变化时，按[协作约定](../AGENTS.md)单独列出并保留变更前后证据。若运行期注入失败，代码应只记录诊断并让官方预设继续工作；不要通过覆盖官方预设声明、复制 `standard`、注册替代 persona 或改 DSH 应用文件来绕过失败。个人记忆文件是用户数据，禁用插件或回退实现时保留档案和作品，不要求用户清空配置。
