# 远端插件与搜索

[开始使用](../README.md) · [连接与排障](../scripts/dsh_lab/README.md)

2026-12-15 在算力机隔离环境复核。Web 0.3.0-rc.2 启动清单包含以下 10 个社区插件，各自的前端脚本均返回 HTTP 200。用途来自插件提供的能力，未逐项完成用户界面验收。

| 想做的事 | 已加载的插件 | 可以从这里开始 |
| --- | --- | --- |
| 写一段音乐 | [Music Studio](https://github.com/jypjypjypjyp/dsh-music-studio) | 请助手写四小节旋律，用播放卡片试听 |
| 写小说 | [NovelNovel](https://github.com/wanrenhuifu/NovelNovel) | 从一个人物和一段场景起稿 |
| 探索地理 | [Digital Earth](https://github.com/CVEO/dsh-digital-earth) | 输入 `/earth`，找一条熟悉的河 |
| 听录音、看视频 | [Media Tab](https://github.com/Moosphan/dsh-media-tab) | 打开工作目录里的音视频 |
| 剪辑影像 | [Video Editor](https://github.com/heswy/dsh-video-editor) | 整理片段顺序，导出链路待验证 |
| 做图文作品 | [Artifact](https://github.com/Jannchie/dsh-artifact) | 把散步笔记排成一页图文 |
| 展示运动过程 | [Motion UI](https://github.com/Scorp1o117/dsh-motion-ui) | 制作一张动态示意图 |
| 做计算实验 | [Jupyter](https://github.com/kikulmj/dsh-jupyter) | 打开 `Examples/plot-demo.ipynb`，此前内核已生成图像 |
| 设计物件 | [CAD](https://github.com/LAU-MARS/dsh-cad) | 查看 `Examples/box.step`，此前已验证建模与导出 |
| 制作游戏 | [Godot Bridge](https://github.com/Smalldy/godot-bridge) | Godot 4.4.1 可无界面运行，未验证图形播放 |

## 工具指引和检索

- `/try-with-me` 提供简短工具建议。[技能源文件](../plugins/try-with-me/SKILL.md) 中的候选仓库与实机安装清单分开管理。实际启用状态以本页和宿主为准。
- `/find-sources` 在远端提供检索指引。Harness 自带网页搜索，当前网关的官方搜索可用性和费用未确认。备用 DDGS 曾通过 Bing 返回公开结果。第三方搜索会发送查询词，避免输入个人记录、私有文件和凭证。
- 原候选 MIDI Studio、Visual Studio 和 dsh-novel 因版本不兼容被禁用。保留 Harness 默认保护。Music Studio 和 NovelNovel 是另两个项目。
- 这些工具由宿主管理。个人记忆和首页引导见[开发计划](knowledge-agent-roadmap.md)。
