# 一起试试 · 产品方向与开发导航

[Agent 预设与提示词设计规范](agent-preset.md) · [Agent 预设与提示词开发文档](agent-preset-development.md)

[系列插件与安装](../README.md) · [交互与职责](domain-plugins.md) · [视觉规范](visual-style.md) · [测试与验收](testing.md) · [连接与排障](../scripts/dsh_lab/README.md)

一个人可以带着模糊的念头开始，亲自动手、委托 AI 或只聊一聊。用户随时可以停下、换方向，过一段时间再回来。计算机相关活动与其他兴趣平等。项目不按对话轮数或作品评分衡量人的发展，也不建立人格、隐性动机或成长分数。

## 现在做什么

四个独立插件分别负责探索、写作、阅读与绘画。各仓 README 说明用法和限制，[插件索引](https://github.com/ChosenEcho/dsh-plugin-index)列出可安装版本。源码、发布包和算力机可能处于不同版本，判断部署情况时核对目标环境实际加载的包。

- **完成一次活动。** 先验证只靠对话能否找到对象、操作、展示、撤销和收起，再验证手动接手后 AI 能否跟上最新状态。写作还要检查原生文件工具、编辑器和撤销历史是否一致。
- **接续活动。** 个人记忆与活动引导由一起试试负责。每个领域都检查记忆的证据来源、关闭与删除效果、何时适合建议，以及用户拒绝后能否换方向。跨领域联想要有可核对的依据。参见[个人记忆与活动接续设计](memory-system.md)。
- **扩展方向。** [一起动手](../plugins/dsh-make/skills/make-an-idea/SKILL.md)和[一起制图](../plugins/dsh-map/README.md)仍在总仓试验。按实际使用决定是否独立，暂不建设统一首页。

## 去哪里改

| 工作 | 位置 |
| --- | --- |
| 插件行为、构建、使用说明和宿主场景 | 对应独立仓库及其 `tests/scenarios/` |
| 跨插件约定、公共测试工具、连接脚本 | 本仓 `docs/`、[testkit](../testkit/) 和 [dsh_lab](../scripts/dsh_lab/) |
| 收录与分发 | [dsh-plugin-index](https://github.com/ChosenEcho/dsh-plugin-index) |

## 研究资料

[从好奇到实践](research/from-curiosity-to-practice.md) · [欲望](research/desire/README.md) · [主体](research/subject/README.md) · [关系](research/relations/README.md)

早期教育研究 M1–M3 已冻结，真人研究暂停。[评分协议](measurement/protocol-v1.md)、[M2 清单](m2/m2.1.json)、[M3 清单](m3/freeze.json)和[研究工作台](field/README.md)用于复验。旧实验的输入、结果和启动说明只适用于当时的版本。
