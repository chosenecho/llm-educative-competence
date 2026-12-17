# 轻量 OCR 安装试验

候选使用 rapidocr-onnxruntime 1.4.4，模型随包提供。独立环境安装命令为 python -m pip install --only-binary=:all: -r requirements-ocr.txt。先创建 Python 3.12 venv，避免修改宿主环境。当前仅试装，未接入生产入库流程。

算力机 Ubuntu x86_64 / Python 3.12 独立环境位于 /opt/ka-pdf-index/venv。普通 PyPI 访问 SSL EOF，使用已有代理后安装成功。全部依赖使用预编译 wheel，无 CUDA、PaddlePaddle 或编译步骤。本次 ONNX Runtime 解析为 1.32.0，传递依赖尚未锁定。

中英文合成单页识别通过。双线程 CPU，模型共 15.44 MiB，包含 PyMuPDF 的独立环境 575.9 MiB。初始化 0.067 秒，两次识别 0.239 / 0.179 秒，整个测试进程峰值 RSS 330.7 MiB。数据仅为简单样张，不能代表整本书、复杂排版或低清扫描。

Windows 当前已有同版 RapidOCR，可使用相同脚本检查。Linux ARM、macOS 和其他 Python 版本尚未验证，二进制依赖是否有 wheel 需要单独检查。

已接入正式扫描页入库流程。部署脚本自动创建独立 venv 并安装 requirements-ocr.txt，systemd 改用独立环境。完整验收见 ACCEPTANCE.md 的轻量 OCR 接入验收。
