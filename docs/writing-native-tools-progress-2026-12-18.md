# 写作插件原生读写验证记录

本文保留当时的路径和命令。可查阅[迁移前的插件目录](https://github.com/ChosenEcho/try-together/tree/37546f55df5d4dfac60ecbc944203eaa22c1e8b7/plugins)，当前测试入口见[测试约定](testing.md)。

2026-12-18，本地源码和 bundle 已更新。未安装到用户环境，未发布。

## 工具与使用流程

在对话中说「只改新定义这一段」。已知文稿和唯一原文时可直接 edit。需要定位时用 state 核对 file_path、选文和物理行号，再用 read 的 offset 和 limit 读取附近行。模型工具清单已去掉旧 read 和 find 动作。原生读取截断单行时可用 longText 按字符偏移续读。原生读取结束时，编辑器核对文件版本，未变化就跳过正文回传。没有阅读次数限制，全文检查允许分页。

新稿仍用 create 防覆盖。引用选区要跟随手改或保留 Markdown 标记时可使用 replace。原生 edit 遇到已变化的原文会失败，不自动换工具重试。打开、定位、撤销、重做和收起仍由编辑器执行。用户可以继续输入，写入期间如发生冲突，保留手稿并暂停自动保存，需人工核对和另存。

## 本地复验

- node scripts/series_build_writing.mjs 重新生成 bundle.js。
- node --test plugins/dsh-writing/*.test.mjs 通过 54 项，含实际注册入口和请求归属、重复窗口、版本、取消、输入法、暂存、行号、撤销、重做和范围测试。
- node scripts/writing_release_probe.mjs plugins/dsh-writing 通过 4 项。
- node scripts/writing_native_host_probe.mjs <本机 node_modules/@deepseek-ai 路径> 使用本地 Harness 0.3.0-rc.2 的真实文件工具和文件服务，测试适配器提供事件和编辑器通信。合成文件按指定行读取一次后精确替换一次，核对实际文件、编辑器、撤销和重做。另测 apply_patch、失效原文和提交前外部写入，外部改动保留。
- python scripts/writing_native_browser_probe.py 用 Chromium 加载构建后的 Markdown 编辑器和模拟文件接口。在 2003 行合成稿上验证原生读取期间手动输入、更新后滚动显示、整稿比对与撤销重做。

## 证据边界

以上分项运行，未覆盖完整 Harness Web 或桌面端的工具注册、沙箱、真实会话及自主模型选择。插件清单要求 rc.3 以上，需在相应版本复验。原会话首次修改前 14 次逐段读取，脚本调用数不能外推为真实模型改善幅度。局部范围由任务指引和精确匹配引导，未增加语义授权系统。同一会话的多个在线窗口分别确认各自的稿件和版本，版本不一致时停止。多处修改之间的手改仅在能唯一定位时保留撤销，位置歧义会放弃不安全的历史。当前稿件之外的文件及远端调用由宿主处理。
