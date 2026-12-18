# 一起查找 · Search Together

独立的 dsh-pdf-index 插件，只负责工作区 PDF 入库与查询。没有阅读界面，也不依赖阅读插件。通过普通 PDF 路径、版本和文件页码与其他工具衔接。

打包时不需要阅读插件的示例文件。需要重新生成扫描 PDF 测试样本时，可给 package-deploy.py 传入 --demo-source 和一个 PDF 路径。该步骤需要 PyMuPDF，输出供测试使用。

用户说“找出这本书讲桥改变相遇方式的那一页”，模型自动 ingest，核对 status，通过 query 或 pages 找出依据。需要展示时使用已安装的阅读工具打开原页，用户可直接翻页。没有阅读工具时返回路径和页码。

## 接口

工具 pdf_index 提供四个 action。

| action | 参数 | 结果 |
| --- | --- | --- |
| ingest | path | document 和 reused |
| status | id | 状态、总页数、文字页数量、扫描页码 |
| query | id, query | 文字层关键词候选、原文片段、路径、版本、文件页码、覆盖范围 |
| pages | id, pages | 最多四页 JPEG 附件与页码 |

无文字层页面使用 RapidOCR ONNX CPU 逐页识别，文字写入 FTS5，候选的 source=ocr 表示识别结果。imagePages 保留扫描页码，ocrPages 表示 OCR 已处理页码，空白页可能没有识别文字。ready 表示处理完成，不保证文字准确。失败页返回 partial 和 failedPages，仍可查图，再 ingest 可重试。旧版图像索引再次 ingest 时补做 OCR。模糊查询通过模型转换关键词和检查页面完成，没有向量检索。文件上限 64 MiB，最多返回十条文字候选。页码从 1 开始，与书内印刷页码可能不同。

Skill 位于 skill/SKILL.md，部署时安装到宿主 ~/.dsh/skills/pdf-entry-index。已有工作区 PDF 自动入库。搜索互联网或下载由其他工具完成，获得文件后再入库。

## 运行与部署

隔离测试可用 PDF_INDEX_PORT 指定服务端口，默认 18959。对应 profile 的 pdf-index-service.json 可增加整数 port，范围 1–65535，省略时同样使用 18959。连接固定为本机回环地址。PDF_INDEX_DATA 指定独立数据目录，该目录及已有数据库须由运行服务的用户拥有写权限。卸载插件时保留该目录，重新安装可继续查询。

Python 依赖 PyMuPDF、rapidocr-onnxruntime 和 SQLite FTS5。使用 requirements-ocr.txt 在独立 venv 安装，双线程 CPU，同一时刻只处理一份文档，不占 GPU。服务仅监听 127.0.0.1:18959，使用 bearer token。工作区按根路径哈希隔离。保留旧 /opt/ka-library-data 数据目录以兼容已有索引。服务重启后未完成任务标记 failed，再 ingest 可继续。

在仓库根执行 python plugins/dsh-pdf-index/package-deploy.py，再通过 ssh pc-gpu wsl.exe -u root -- python3 /mnt/d/Compute/pdf-index-install.py 安装。停用旧 ka-library 服务，启用 ka-pdf-index，重启隔离宿主 ka-dsh，不改用户 PDF。

本地验证执行 python plugins/dsh-pdf-index/test_service.py 和 node --test plugins/dsh-pdf-index/index.test.mjs。真实模型验收脚本为 live-visual-test.py，需要本机已连接隔离宿主隧道。
