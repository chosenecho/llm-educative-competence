# 测试约定

[文档导航](README.md) · [MVP 验收用例](mvp/acceptance.md) · [领域插件约定](domain-plugins.md) · [连接与排障](../scripts/dsh_lab/README.md)

**所有仓库用同一套分层、同一个入口和同一种报告。** 人和 AI 按本页搭环境、跑测试、记结果，不再为每次验收单独写脚本。测试工具集中在 [testkit](../testkit/)，各插件仓库与本仓库并排检出后引用。

## 分层

| 层级 | 内容 | 环境 | 费用 | 证据类别 |
| --- | --- | --- | --- | --- |
| L0 静态检查 | 插件清单、导出文件、图标、补丁文件、测试入口，提交的构建产物与重新构建一致 | 本机或 CI | 无 | 离线模拟 |
| L1 单元测试 | 各仓库 `npm test`，本仓库和插件索引的 Python 测试 | 本机或 CI | 无 | 离线模拟 |
| L2 宿主契约 | 共享假宿主加载 `index.mjs`，核对工具注册、路由鉴权、工具调用回放 | 本机或 CI | 无 | 离线模拟 |
| L3 真宿主加剧本模型 | 临时目录启动真实 DSH Web，模型按剧本返回工具调用，Playwright 操作界面 | 本机或算力机 | 无 | 实际宿主，模拟模型 |
| L4 真宿主加真模型 | 算力机隔离宿主，经 Magpie 网关调用 DeepSeek V4.1 Flash | 算力机 | 按量计费 | 实际宿主，真实模型 |

本人试用和真人研究不属于自动化测试，按 [AGENTS.md](../AGENTS.md) 单独记录。L3 验证工具链和呈现，结果应稳定可重复。L4 只回答真实模型能否自主选对工具，同一场景至少跑两次再下结论。

## 现在就能用

从本仓库根目录运行。各仓库需与 try-together 并排检出。

~~~powershell
python -B testkit/run.py                          # 全部仓库的 L0 与 L1
python -B testkit/run.py read-together            # 只测一个仓库
node testkit/check_plugin.mjs ../draw-together    # 只做 L0
~~~

结果写到 `results/runs/<时间>-<编号>/`，包括 `report.json` 和每一步的日志，目录不提交。需要存档的报告另行复制到 `results/` 下对应插件目录。

各插件仓库的 `npm test` 是唯一的单元测试入口，不要直接调用 `node --test`。写作插件依赖 `npm test` 先安装 `markdown/` 的依赖。查找插件的 Python 测试需要 `requirements-ocr.txt` 中的依赖。每个仓库的 GitHub Actions 在推送和 PR 时运行 L0 与 L1。阅读和绘画另外重新构建，核对提交的 `bundle.js` 与构建结果一致。

## 放行门槛

| 时机 | 必须通过 |
| --- | --- |
| 每次提交和 PR | L0、L1 |
| 部署到算力机前 | L0 至 L2 |
| 发版前，即升版本号、等待索引同步前 | L3 全部场景。L4 跑该插件的 P01 与改动涉及的场景，经授权并设定 token 上限 |

尚未实现的层级在报告中记为未验证，不得以较低层级的结果代替。

## 固定规则

- **只用合成资料。** 共用资料放在 `testkit/fixtures/`，不接触真人研究数据。
- **只在隔离环境里测。** 每次运行使用新的运行编号、临时目录和独立端口。不改动 `ka-dsh.service`、`/work` 和 `/home/lab/.dsh` 的正式内容。
- **测试的是要发布的那份代码。** 以独立插件仓库为准，通过 `npm pack` 产物部署，部署后核对文件哈希。
- **L4 需要授权。** 运行前说明场景、次数和 token 上限，报告记录实际用量。未经授权不外发、不花费经费。
- **结论以报告为准。** 状态只用通过、未通过、未验证、不适用四种，并写明原因。浏览器 `pageerror` 必须为空。模拟模型和真实模型分开记录，配置的模型名与运行时证据分开记录。
- **新增测试写成场景文件。** 不再在仓库根目录新增一次性脚本和截图。

## 报告格式

`report.json` 至少包含以下字段。L0 和 L1 已按此输出，L2 至 L4 沿用并补充 `tool_calls`、`files`、`screenshots` 和 `usage`。

| 字段 | 内容 |
| --- | --- |
| `run`、`levels` | 运行编号和层级 |
| `env` | 系统、Node、Python，以及宿主版本和模型路由 |
| `mocked` | 模型是否为剧本模型，L0 和 L1 为 `null` |
| `builds` | 每个仓库的提交、是否有未提交改动、版本号 |
| `cases` | 每个用例的编号、状态、耗时、命令和日志 |

`status` 的取值为 `pass`、`fail`、`unverified`、`na`，分别对应通过、未通过、未验证、不适用。插件仓库的 `acceptance.md` 引用报告，只补充人工结论和遗留风险。

## 规划中：L2 至 L4

### 环境配置和命令

`testkit/env.toml` 集中记录 SSH 别名、实验室根目录、端口段、DSH 与 Node 版本、模型路由，可用环境变量覆盖。脚本不再写死 `pc-gpu`、`/opt/ka-dsh-lab`、`/mnt/d/Compute/...` 和固定端口。入口命令暂定为：

~~~powershell
python -B testkit/tt.py env up --plugin reading --model scripted --where local
python -B testkit/tt.py deploy reading
python -B testkit/tt.py test reading --level L3
python -B testkit/tt.py test reading --level L4 --case P01 --budget 50000
python -B testkit/tt.py env down
~~~

这些命令合并现有的隔离宿主脚本（`series_isolated_host.py`、`dsh_web/start.ps1`、各插件的 `install-remote.py`），以及三种模型桩和中继（`StubModel`、`FlashRelay`、`LocalRelay`）。登录 token 由命令统一取得，测试脚本不再自己读日志。

### 假宿主

`testkit/fake_host.mjs` 提供 `apply(ctx)` 所需的 `tools`、`webServer`、`systemPrompt`、`workspaceFiles`、`fs` 和事件接口，并记录注册结果与调用。替代各仓库 `desktop-http.test.mjs` 中替换 import 的写法。

### 场景文件

每个插件在 `tests/scenarios/` 下按验收编号写场景，L3 与 L4 共用。L3 按 `script` 回放模型响应，L4 交给真实模型，只核对断言。

~~~yaml
id: reading-P02-current-page
plugin: reading
covers: [P02]
fixtures: [reading-demo.pdf]
steps:
  - say: 打开 reading-demo.pdf，翻译这一页
    expect_tools: [{name: pages, args: {page: 1}}]
    expect_ui: [{role: img, name: PDF 第 1 页}]
  - manual: goto_page 3
  - say: 翻译这一页
    expect_tools: [{name: pages, args: {page: 3}}]
    expect_files_unchanged: true
script:
  - {tool: open, args: {path: reading-demo.pdf}}
  - {tool: pages, args: {page: 1}}
~~~

`say` 是用户原话，`manual` 是用户手动操作，`expect_*` 是可观察的通过条件。跨插件流程（如 `series_real_suite.py`）写成一个场景，`plugin` 列出涉及的插件。

## 推进顺序

| 步骤 | 内容 | 状态 |
| --- | --- | --- |
| 1 | 统一 `npm test` 入口，L0 检查，`testkit/run.py`，各仓库 CI 与 `TESTING.md` | 已完成，CI 待推送后首次运行确认 |
| 2 | 环境配置、`tt` 命令、假宿主、剧本模型，以阅读插件为试点，把 `live-*.py` 迁成场景 | 未开始 |
| 3 | 推广到绘画、写作、查找、探索和跨插件流程，覆盖 P01 至 P08 | 未开始 |
| 4 | 旧脚本和截图归档到 `results/`，删除 `plugins/dsh-*` 副本，脚本改为引用独立仓库 | 未开始 |

`plugins/dsh-*` 与独立仓库已有差异。步骤 4 前修改插件只改独立仓库，副本仅供尚未迁移的旧脚本使用。
