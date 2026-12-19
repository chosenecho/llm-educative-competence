# AI 验收卡

产品能力验收的真实模型入口。每张卡对应一个插件，执行者只读目标卡；一卡一个新隔离宿主，日常提交不跑，发版时四张均为必跑项。

当前只搭骨架，卡片的能力目标和验收结果均留空，不据此判定通过或失败。

```powershell
python -B testkit/tt.py accept                 # 列出卡片
python -B testkit/tt.py accept WR-01           # 读取一张卡
python -B testkit/tt.py accept WR-01 RD-01     # 读取多张卡
```

| 卡号 | 插件 | 文件 |
| --- | --- | --- |
| WR-01 | writing | `WR-01.md` |
| RD-01 | reading | `RD-01.md` |
| DR-01 | drawing | `DR-01.md` |
| EX-01 | explore-together | `EX-01.md` |

插件列沿用 testkit 键：`explore-together` 对应「一起探索 · Explore Together」插件。
