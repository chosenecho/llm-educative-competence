# 一起试试 · Try Together

**有个想法，就一起试试。**

基于 DeepSeek Harness 的个人实践系列插件。想写一首歌、读懂一本书，或者记录家乡的变化，都可以从一句话开始。

**共同设计原则**　用户说出想做的事，AI 负责把相关作品和工具带到眼前。目标是只用对话就能完成主要操作，用户也能随时自己动手。见[让 AI 按用户意图组织工作空间](docs/decisions/004-workspace-interaction.md)。

**今天可以用**　算力机上的 DeepSeek Harness 和自研的「一起探索 · Explore Together」预设。个人记忆默认开启，可在账号菜单 → 设置 → 个人记忆中管理。

**接着做**　在同一工作区说“上次老街的录音做到哪了？”就可以找回进展。想换方向时，直接说手边有什么、能用多久。

## 开始使用

1. 保持 Magpie 网关运行，双击 [open.cmd](scripts/dsh_lab/open.cmd)，保留终端窗口。
2. 选择 `work` 工作区，新建会话，选择「一起探索 · Explore Together」，直接说想做的事。
3. 要继续时，回到同一工作目录，打开作品或告诉助手文件名。关掉隧道不会清空远端目录。

> 我想把外婆以前常唱的小调记下来，只记得开头几句。我们可以从哪里开始？

## 项目文档

[文档导航](docs/README.md) · [产品职责](docs/decisions/003-free-development.md) · [路线图](docs/knowledge-agent-roadmap.md) · [写作插件](https://github.com/ChosenEcho/write-together) · [验收用例](docs/mvp/acceptance.md) · [连接与排障](scripts/dsh_lab/README.md) · [测试约定](docs/testing.md)

## 系列项目

| 中文 | English | 仓库或模块 |
| --- | --- | --- |
| 一起试试 · 总目录 | Try Together | [try-together](https://github.com/ChosenEcho/try-together) |
| 一起探索 | Explore Together | [explore-together](https://github.com/ChosenEcho/explore-together) |
| 一起写作 | Write Together | [write-together](https://github.com/ChosenEcho/write-together) |
| 一起阅读 | Read Together | [read-together](https://github.com/ChosenEcho/read-together) |
| 一起画画 | Draw Together | [draw-together](https://github.com/ChosenEcho/draw-together) |
| 一起查找 · PDF 检索 | Search Together | [search-together](https://github.com/ChosenEcho/search-together) |
| 插件市场 | Plugin Index | [dsh-plugin-index](https://github.com/ChosenEcho/dsh-plugin-index) |
| 一起动手 | Make Together | dsh-make |
| 一起制图 | Map Together | dsh-map |

可安装的插件见[插件索引](https://github.com/ChosenEcho/dsh-plugin-index)。旧版探索预设可能仍显示为「一起探索 · Explore」。
