# 一起制图 · Map Together · 地图插件 P0

在仓库根目录运行 `node --test plugins/dsh-map/test/*.test.mjs` 做模拟测试。运行 `python plugins/dsh-map/test/iso.py` 在 pc-gpu 的 WSL 实验环境做宿主验证。需要 SSH 和 WSL systemd。脚本使用独立 HOME、DSH_HOME、私有网络和限时服务。仅测试副本用 probe 作为入口，由它挂载和销毁真实 index.mjs。

Harness 0.3.0-rc.2 已通过 stdio 测试。两个 Agent 初始都可见加载入口，A 用原名 maps_text_search 加载后，仅 A 能解析 mcp__map_p0__maps_text_search。直接执行工具返回 West Lake 模拟地点。卸载后注册项、加载入口和搜索工具消失。on-demand 控制加载范围，其他 Agent 仍能自行加载。P0 PASS 后 systemd 到时停止隔离 Web。

没有访问高德或使用 Key。dsh-map/amap-web-service 是拟用的 CredentialKey。MCP 模板要求另一种 CredentialRef。contract.mjs 的 Bearer 模板仅为候选方案，尚需验证安全注入和服务鉴权。不要把 Key 放进 URL、聊天、日志或作品。

对话与视图仍待实现。用户可说“找西湖附近的博物馆”，AI 展示地图和候选列表，用户可手动改范围、选择或移除地点。首次凭据授权需本人操作。本轮未调用模型或生成作品。
