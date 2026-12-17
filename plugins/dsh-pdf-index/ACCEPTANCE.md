# 2026-12-16 验收记录

## 已通过

- Python 服务测试 5 项，包括文字查询、重复入库、扫描页 JPEG、页码和四页上限、版本替换、工作区隔离及加密文件失败状态。
- Node 工具测试 2 项，包括四动作 schema、附件顺序、工作区路径与大小边界。
- Skill quick_validate 通过，已安装到算力机宿主技能目录。
- dsh-reading 回归 28 项通过，构建通过。
- 算力机直接 HTTP 验收通过，文字 PDF 查询命中第 2 页，扫描 PDF 三页图像返回有效，未认证请求为 403。
- 算力机 ka-pdf-index 和 ka-dsh 均 active，旧 ka-library 已停用。
- 真实 DeepSeek V4.1 Flash 会话从普通查找请求自主调用 ingest、query、pages，扫描图像定位第 2 页，再由 reading_document 打开。第一轮出现 processing，模型调用 status 后继续。第二轮复用 ready 文档，未再查询 status，最终返回内容一致。完整轨迹记录见 live-visual-result.json，阅读工具返回 page=2、visible=true。

## 测试范围与遗留限制

使用两个三页合成 PDF，未验证长篇书籍、低清扫描或复杂多栏版面。索引无 OCR，扫描 ready 仅指页登记完成。模糊定位依赖模型转换关键词和按批看图，未实现向量搜索。真实会话比较整份文档使用约 166K 输入输出累计 token，不能据此推断长书成本。

自动入库依赖模型执行 Skill 和工具说明，无后台文件夹监控。互联网搜索和下载不属于此插件。索引复用旧数据目录，未删除用户 PDF。未提交或发布代码。

初次端到端脚本在会话收起工具轨迹后断言失败，随后通过 verify-existing.py 读取同一完成会话的轨迹复核，不重复调用模型。重新打开历史会话不会自动恢复阅读面板，因此核对 trace 中阅读工具的成功状态与首次完成时的可见第 2 页。

## 2026-12-16 轻量 OCR 接入验收

扫描 PDF 入库已接入 rapidocr-onnxruntime 1.4.4。只有无文字层页进行 OCR，单进程串行处理文档，ONNX CPU 两线程。查询命中附 source=text 或 ocr。OCR 失败返回 partial 和 failedPages，原页图像仍可请求，再次 ingest 重试。旧 image 页在再次 ingest 时补做 OCR，不自动全库重跑。

本地 Windows Python 服务测试 7 项通过，Node 工具测试 2 项通过。新增真实 OCR 覆盖英文扫描、中英文混合 PDF、空白页。注入故障测试验证 partial、图像回退和旧索引升级。原有加密失败、替换版本、工作区隔离继续通过。Skill 校验通过。

最终算力机部署已使用 /opt/ka-pdf-index/venv/bin/python。相同 7 项服务测试通过，HTTP 文字版与扫描版都命中 bridge 对应第 2 页，扫描版 ocrPages 为 1、2、3，JPEG 返回和未认证拒绝通过。ka-pdf-index 与 ka-dsh active。

真实 DeepSeek 会话约 26 秒完成，模型自主调用 ingest、query，轨迹确认 source=ocr，实际阅读视图显示第 2 页，无前端脚本错误。证据见 live-ocr-result.json、live-ocr-preview.png。测试脚本中的 page=null 是输入控件定位未命中，页码通过可见页面状态核对。

限制仍包括三页合成资料无法代表长书、竖排、低清扫描和复杂版面。识别质量无保证。PyMuPDF 与 OCR 的 PDF 锁当前覆盖整份文档处理，因此长书入库期间，原页图像请求可能等待或超时，文字 status/query 可以查询进度。首次启动的依赖下载需要可用网络，可预下载 wheel 离线安装。传递依赖未完全锁定。未改用户 PDF，未提交或发布。
