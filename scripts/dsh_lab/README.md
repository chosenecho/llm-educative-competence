# 连接算力机上的 DeepSeek Harness

[返回项目](../../README.md)

## 连接与退出

启动本机 Magpie 网关，双击 [open.cmd](open.cmd)。浏览器打开后保留终端，选择 `work` 和官方默认预设（如标准模式）。若已部署「一起探索 · Explore Together」插件，它会给官方默认预设自动附带记忆，无需单独选择预设。Ctrl+C 断开隧道。远端服务和作品会保留。

从仓库根目录运行异地入口需要预先配置 `pc-gpu-away`。异地链路尚未复验。

~~~powershell
python -B scripts/dsh_lab/open.py --away
~~~

## 部署位置

| 项目 | 实际配置 |
| --- | --- |
| 远端 | SSH 别名 `pc-gpu`，WSL 服务 `ka-dsh.service`，用户 `ka-dsh` |
| 隔离根目录 | `/opt/ka-dsh-lab`，下列路径均为环境内部路径 |
| 文件与会话 | `/work` 与 `/home/lab/.dsh` 持久保存 |
| 插件 | `/home/lab/.dsh/profiles/web` 配置；自研插件由设置 Host 插件与运行期注入 Host 插件接入（0.11.0 对应 `dsh-explore-together` 与 `dsh-explore-together/runtime`），向官方默认预设注入记忆工具与上下文。算力机上实际加载的包、版本、目录和记忆位置需登录核对 |
| 工具 | DeepSeek Harness Web：插件 0.11.0 需要 `>=0.3.0-rc.4`；此前记录的算力机版本为 0.3.0-rc.2，当前实际部署是否已升级需核对。Node 24.22.3，Python 3.12 虚拟环境 `/home/lab/.venv` |
| 模型 | DeepSeek V4.1 Flash，路由 `auto/deepseek-v4.1-flash` |

[连接脚本](open.py) 将本机回环端口 18958 转发至远端 Web。反向隧道把远端 `http://127.0.0.1:13425/v1` 转到本机 Magpie 3425 端口。此前算力机无法直连虚拟交换机地址 `172.18.112.1:3425`。断开后模型通道也会关闭。

## 排障

| 现象 | 检查 |
| --- | --- |
| 无法启动 | 确认游戏优先检查已通过，SSH 别名可用，本机 18958 和远端 13425 没有被其他隧道占用 |
| 页面能开但模型无响应 | 确认连接终端仍开着，Magpie 网关和 DeepSeek 路由可用 |
| 技能只作为文字发送 | 新开标准会话，输入命令前缀，从候选中选中技能 |
| 插件缺失 | 先核对 Web 配置、插件链接和版本兼容性，保留版本保护 |

只读检查服务状态：

~~~powershell
ssh pc-gpu "wsl.exe -u root -- systemctl is-active ka-dsh.service"
~~~

服务按需启动。确认没有人在使用后，才可用同一命令将 `is-active` 换成 `stop` 停止服务。日志包含登录链接，禁止转发。环境与 WSL 共享内核和网络，其他能连接远端回环端口的进程也可能访问网关。仅在可信算力机使用。模型和搜索请求按实际服务计费。
