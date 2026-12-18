# 算力机上的可用能力

[开始使用](../README.md) · [环境配置与排障](../scripts/dsh_lab/README.md) · [路线图](knowledge-agent-roadmap.md)

2026-12-16 部署记录。DeepSeek Harness Web 0.3.0-rc.2 加载基础包、Web 应用和自研的「一起探索」0.5.0。此前试装的外接领域插件已卸载。

| 需求 | 当前做法 |
| --- | --- |
| 开始会话 | 选择工作区，新建会话，选「一起探索 · Explore Together」。其他模式不注入该预设的个人记忆。 |
| 继续活动 | 回到同一工作区，说出活动、关键词或文件名。近期摘要随会话提供，更早的记录按需查找。 |
| 核对作品 | 对用户明确提到的工作区相对路径，活动详情可复查文件是否存在。文件内容不会因此自动读入。 |
| 管理记忆 | 账号菜单 → 设置 → 个人记忆。可展开查看、逐条删除或关闭跨会话记忆。已有会话内容不会撤回。 |

算力机另装有[写作插件](https://github.com/ChosenEcho/write-together/blob/main/README.md)。本地源码现已接入 Harness 原生 read、edit 和 apply_patch，并同步当前稿件与撤销历史，详见[实施计划](writing-native-tools-plan-2026-12-17.md)及[验证记录](writing-native-tools-progress-2026-12-18.md)。当前部署仍是旧版本，新的自主选工具行为尚未部署验证。当前网关的网页搜索能力及费用未确认。
