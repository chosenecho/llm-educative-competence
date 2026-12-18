# 测试约定

[文档导航](README.md) · [MVP 验收用例](mvp/acceptance.md) · [领域插件约定](domain-plugins.md) · [连接与排障](../scripts/dsh_lab/README.md)

**所有仓库用同一套分层、同一个入口和同一种报告。** 人和 AI 按本页搭环境、跑测试、记结果，不再为每次验收单独写脚本。测试工具集中在 [testkit](../testkit/)，各插件仓库与本仓库并排检出后引用。

## 分层

| 层级 | 内容 | 环境 | 费用 | 证据类别 |
| --- | --- | --- | --- | --- |
| L0 静态检查 | 插件清单、导出文件、图标、补丁文件、测试入口，提交的构建产物与重新构建一致 | 本机或 CI | 无 | 离线模拟 |
| L1 单元测试 | 各仓库 `npm test`，本仓库和插件索引的 Python 测试 | 本机或 CI | 无 | 离线模拟 |
| L2 宿主契约 | 共享假宿主加载 `index.mjs`，核对工具注册、路由鉴权和资源释放 | 本机 | 无 | 离线模拟 |
| L3 真宿主加剧本模型 | 临时目录启动真实 DSH Web，模型按剧本返回工具调用，Playwright 操作界面 | 本机或算力机 | 无 | 实际宿主，模拟模型 |
| L4 真宿主加真模型 | 隔离宿主经本机 Magpie 网关调用配置的模型 | 本机 | 按量计费 | 实际宿主，真实模型 |

本人试用和真人研究不属于自动化测试，按 [AGENTS.md](../AGENTS.md) 单独记录。L3 验证工具链和呈现，结果应稳定可重复。L4 只回答真实模型能否自主选对工具，同一场景至少跑两次再下结论。

## 现在就能用

从本仓库根目录运行。完整测试需要同级目录中的 read-together、draw-together、write-together、explore-together、search-together 和 dsh-plugin-index。准备 Python 3.12、Node 24 和 npm。首次使用先安装依赖并运行 `setup`。只跑单个插件时可省略其他仓库及其专用依赖。

~~~powershell
python -m pip install pytest httpx -r testkit/requirements.txt -r ../search-together/requirements-ocr.txt
python -m playwright install chromium
python -B testkit/tt.py setup
python -B testkit/tt.py test                          # 全部仓库的 L0 至 L3
python -B testkit/tt.py test reading --level L0-L1    # 只测一个插件的静态检查和单元测试
python -B testkit/tt.py test reading --level L3 --case P02
python -B testkit/tt.py test series --level L3        # 跨插件场景
python -B testkit/tt.py test reading --level L4 --case P01 --budget 50000
python -B testkit/tt.py up reading writing            # 保留隔离宿主，供手动试用
~~~

结果写到 `results/runs/<时间>-<编号>/`，包括 `report.json`、`summary.md`、每一步日志和场景截图，目录不提交。需要存档的报告另行复制到 `results/` 下对应插件目录。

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

## L2 至 L4

### 环境

`testkit/env.toml` 集中记录运行时版本、端口起点、模型路由和插件仓库名，可用 `TT_<分组>_<键>` 覆盖，例如 `TT_MODEL_BUDGET_TOKENS=50000`。每次运行使用新的临时目录和独立端口。登录 token、模型服务和宿主进程由 `tt.py` 管理。

L3 的模型服务按场景里的 `script` 返回工具调用，不访问外部模型。`up` 默认只回复，不调用工具。L4 和 `up --real` 经本机 Magpie 网关调用真实模型，必须显式传入正整数 `--budget`。一次运行的所有场景共用预算。按网关回报的用量在请求之间检查，最后一次请求可能超出余额。网关未返回用量时停止后续调用。

命令退出码为 0 表示所选检查通过，1 表示失败，2 表示存在未验证的场景或命令行参数错误。报告和截图可能包含本机临时宿主信息，存档前先检查内容。

### 场景文件

每个插件在 `tests/scenarios/` 下按验收编号写场景，跨插件场景放在本仓库的 `tests/scenarios/`。L3 与 L4 共用同一文件。L3 按 `script` 回放，L4 只核对 `expect`。

~~~yaml
id: reading-P02-current-page
plugins: [reading]
covers: [P02, P03]
fixtures: [reading-demo.pdf]
steps:
  - say: 打开 reading-demo.pdf。
    script:
      - {tool: reading_document, args: {action: open, path: reading-demo.pdf, page: 1}}
    expect:
      ui:
        - {label: PDF 第 1 页}
  - do:
      - {click: {role: button, name: 下一页}}
  - say: 翻译这一页。
    script:
      - {tool: reading_document, args: {action: pages}}
    expect:
      tools:
        - {name: reading_document, args: {action: pages}, result_contains: ['"pages":[2]']}
      unchanged: [reading-demo.pdf]
~~~

`say` 是用户原话，`do` 是界面操作，`expect` 检查工具调用、界面、文件内容和文件是否被改动。需要轮询的工具可在剧本步骤写 `until`。某个层级暂时不能跑时，在场景顶层写 `skip`，报告记为未验证并给出原因。

## 推进顺序

| 步骤 | 内容 | 状态 |
| --- | --- | --- |
| 1 | 统一 `npm test` 入口、L0 检查、各仓库 CI 与 `TESTING.md` | 已完成，首次 CI 通过 |
| 2 | `env.toml`、`tt.py`、宿主契约、剧本模型，阅读场景迁入 `tests/scenarios/` | 已完成本地实现 |
| 3 | 绘画、写作、查找、探索和跨插件场景 | 已覆盖各插件现有 P 级场景，未覆盖全部 P01 至 P08 |
| 4 | 五个插件的脚本、文档和查找基准迁入独立仓库或改用独立仓库路径 | 已移除五份重复源码 |

历史记录中的旧路径可对照[迁移前的插件目录](https://github.com/ChosenEcho/try-together/tree/37546f55df5d4dfac60ecbc944203eaa22c1e8b7/plugins)。制作与地图仍保留在本仓库。查找插件的旧基准见 [benchmarks](https://github.com/ChosenEcho/search-together/tree/main/benchmarks)。
