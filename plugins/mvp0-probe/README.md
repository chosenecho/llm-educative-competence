# MVP-0 接入探针 · dsh-mvp0-probe

最小原生插件：订阅宿主 `session/event`，把真实送达消息的 role / source.kind / id 写入 `DSH_HOME/mvp0-host-observations.jsonl`。不实现记忆产品或首页。

## 离线

```powershell
node --test plugins/mvp0-probe/test/mvp0.test.mjs
```

## 隔离 Web 宿主

`scripts/dsh_web/start.ps1 -Mode on` 会把本包装入临时 profile（见该脚本）。用 `scripts/dsh_web/mvp0_host.py` 驱动本地 stub 模型与 Playwright，不要使用远端 `ka-dsh.service`。
