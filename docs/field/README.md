# M3 研究工作台 · 协调人指南

**当前只用虚构内容演练。** 版本 `m3.field.1`，真人走查与正式试点均暂停。交付包包含题库、评分依据和管理程序，只交给负责部署与复核的协调人。参与者只用学习页面，评分者各收一份独立盲包。

## 第一次运行

用 Python 3.11+，在仓库根目录或解压根目录执行。默认回放只需标准库。建议新建仅本人可访问、未同步的外部目录。以下命令使用 PowerShell。

```powershell
$env:PYTHONUTF8 = "1"
$study = Join-Path $env:LOCALAPPDATA ("m3-synthetic-" + [guid]::NewGuid().ToString("N"))
python scripts/run_study.py --data-dir $study
```

1. 在[研究者入口](http://127.0.0.1:8766/admin)登录，密钥在新目录的 `admin.key` 中。选择「生成研究码」，单独保管只显示一次的研究码。
2. 用独立浏览器配置打开[参与者入口](http://127.0.0.1:8766/)，输入研究码，确认演练说明、完成前测并阅读澄清。回到管理页「刷新名单」，在「前测评分」按[量表](../measurement/protocol-v1.md)填入 0–8 分用于分层。
3. 参与者刷新后完成学习和即时测验。为检查持久化，可在已提交后按 Ctrl+C 停服，使用同一目录重启，凭原研究码继续。重新打开终端时把 `$study` 设为原路径。未提交草稿不会恢复。
4. 合成模式下由研究者选择「演练推进至第 7 天」，再由参与者完成复测。真实窗口为即时提交或跳过后 144–192 小时，两端均含。预约和登记不会发送通知。
5. 在管理页「下载双人盲评包」，检查 R1.zip、R2.zip 内的题面、作答、说明与空表。用「评分与分析」导入两份填写好的原评，处理分歧并下载汇总。[评分操作](console.md)说明表单和仲裁，[命令行与统计口径](ratings.md)说明如何重算。使用本例目录时将该页的 `$db` 设为 `$study`。
6. 用虚构记录检查退出和删除，刷新汇总，清理下载与外部副本。服务只监听本机，禁止代理转发。研究库与密钥须一起保管，SQLite 未自行加密。撤回和停采后的处理见[现场操作单](ops.md)。

## 打包与复验

在源码根目录运行，输出目录中不能已有同名文件。归档只收录指定的程序、静态资源、合成题库与样例、说明、测试及可选在线桥接代码和依赖锁。保留文件原始字节，采用固定顺序和 ZIP 元数据。包内不含研究库、签核、密钥、身份映射、回收表、模型配置、缓存或已安装依赖。

```powershell
$out = Join-Path $env:TEMP ("m3-package-" + [guid]::NewGuid().ToString("N"))
python scripts/package_study.py --out-dir $out
$zip = Join-Path $out "Knowledge-Agent-m3-field.zip"
Get-FileHash -Algorithm SHA256 $zip
Expand-Archive -LiteralPath $zip -DestinationPath "$out/unpacked"
Set-Location "$out/unpacked"
python scripts/package_study.py --verify
```

收到独立包时，先在可信渠道核对 ZIP 摘要，再解压到空目录并运行最后一条命令。`SHA256SUMS` 检查清单内各文件，不提供签名验证。下列测试另需 pytest，浏览器场景需 Python Playwright 与对应 Chromium。未安装浏览器时相关 pytest 用例会跳过。最后一条独立脚本要求浏览器可用。

```powershell
python -m pytest -q -rs tests/test_study_package.py
python -m pytest -q -rs tests -k "test_field"
python scripts/study_browser_smoke.py
```

独立包只提供工作台所需文件。部分说明中的原始研究、M2 与冻结方案背景链接仅在完整仓库可用。可选在线桥接用 Node.js 24 和 `npm ci --prefix pi_bench` 准备依赖，依赖安装可能联网。缺少依赖时 Node 回环测试跳过。请先阅读[发送内容、限额与账本](provider.md)，不要为离线复验添加 `--live` 或运行付费脚本。

[界面流程](ui.md) · [浏览器复验](browser.md) · [签核模板与数据边界](core.md) · [验收范围与真人待办](../acceptance/m3-field.md)
