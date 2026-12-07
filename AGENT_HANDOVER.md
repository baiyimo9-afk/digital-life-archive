# AI Agent 交接文档

本文面向后续接手重构的 AI 助手（Cursor、DeepSeek、Grok 等）。先阅读 `README.md` 了解产品目标，再按本文理解模块边界、已知风险和扩展点。

## 1. 当前系统在做什么

系统把网盘相册中的照片、视频和音频线索整理成长期数字生活档案：

1. 使用网盘网页会话鉴权并增量列出目录文件；
2. 分类为照片、短视频、大视频；
3. 视频优先走 `raw` 播放流，不可用时降级 `low`；HLS 播放列表分片下载后由 FFmpeg 合并；
4. 完整解码视频并按时长选择抽帧间隔，保留代表帧作为证据；
5. 证据素材进入档案馆媒体目录；日记 Markdown、索引和多端导出包由 exporter 层生成；
6. 可选通过 ima OpenAPI 上传单日 Markdown 和证据图片。

代码不负责替用户推断私人关系、情绪或地点；证据不足时必须保留“待确认”边界。

## 2. 模块职责

### `src/config.py`

加载 YAML 配置，暴露网盘路径、档案馆目录、审阅间隔、导出开关和 ima 凭证读取方法。

- 路径默认通过 `expandvars` / `expanduser` 转为通用本地路径；
- ima 长期凭证优先从环境变量读取，其次读取受限本地凭证文件；
- 不要在配置示例中写入真实 Client ID、API Key 或 Cookie。

### `src/pipeline.py`

审阅流水线核心：

- `classify()` 按大小和格式分类照片、短视频、大视频；
- `process_photo()` 下载图片并保存压缩证据副本；
- `process_video()` 获取播放条目、下载 HLS 或直连流、探测媒体信息、完整解码、抽帧并保存代表帧；
- `run()` 汇总鉴权状态、候选文件、分组和记录；单条失败不中断整批。

### `adapters/quark_adapter.py`

网盘接口层，隔离 HTTP、Cookie、HLS、FFprobe 和 FFmpeg 调用：

- `check_auth()` 检查账号、会员和根目录列表；
- `list_directory()` / `collect_files()` 遍历目录；
- `fetch_play_entry()` 获取播放流；
- `download_hls()` 下载 `.ts` 分片并合并 MP4；
- `download_direct()` 直连下载；
- `probe_media()` 读取时长、分辨率、编码和帧率；
- `frame_interval()` 按时长返回抽帧间隔；
- `extract_frames()` 调用 FFmpeg 抽帧，失败时回退单帧；
- `event_time()` 从文件时间戳或文件名提取事件时间。

### `adapters/ima_adapter.py`

知识库接口层：

- `check_repeated()` 检查同名条目，避免覆盖；
- `inspect_file()` 校验 Markdown / 图片类型和大小限制；
- `_cos_upload()` 使用 COS 临时凭证 PUT 对象；
- `upload_file()` 完成重复检查、创建媒体、COS 上传、写入知识库和媒体信息读取；
- `upload_diary_day()` 暂存证据图片，上传图片后把 Markdown 图片链接替换为远程地址，再上传日记 Markdown。

### `exporters/markdown_exporter.py`

日记 Markdown 与索引：

- 解析 frontmatter；
- 收集 Markdown 图片引用；
- 重建总索引；
- `guard_report_without_embedded_images()` 阻止汇总报告出现 `data:image/`；
- 统一日记日期和安全文件名。

### `exporters/html_exporter.py`

HTML 导出：

- `compressed_image()` 长边 1080、JPEG 70%；
- `embedded` 模式把图片转 Base64；
- `external` 模式复制素材到外链文件夹并使用相对路径；
- 单日 HTML 可内嵌；周报、月报、年报禁止内嵌。

### `exporters/obsidian_exporter.py`

写入 `.obsidian` 基础配置并打包 Vault ZIP；打包时排除导出目录自身和 Vault ZIP，避免递归膨胀。

### `exporters/archive_exporter.py`

高层编排：每日日记 ZIP、ima Markdown ZIP、Vault ZIP，并在前后刷新索引。

### `scripts/`

- `run_review.py`：审阅入口；
- `run_build_archive.py`：导出构建入口；
- `run_ima_import.py`：单日知识库上传入口。

## 3. 容易出 Bug 的位置

### 3.1 HLS 分片与合并

- m3u8 必须携带网盘会话请求；直接把未带 Cookie 的 m3u8 交给 FFmpeg 会返回 4XX。
- 分片 URL 要用 `urljoin` 相对播放列表解析；嵌套 m3u8 需要递归解析一层。
- concat 清单使用 FFmpeg `concat` demuxer；先尝试 `-c copy`，失败再重编码兜底。
- 分片目录在 `finally` 中删除；不要把 HLS 分片留在长期媒体目录。
- 合并后必须检查目标 MP4 存在且 `ffprobe` 可读。

### 3.2 鉴权过期

- 网盘 Cookie 过期会表现为账号、会员或根目录列表接口失败；错误信息只记录非敏感原因，不打印 Cookie。
- 网页 Cookie 不能替代 CLI OAuth；如果未来接入 CLI 工具，需要区分网页会话和 CLI 授权。
- ima 凭证过期时，知识库上传应失败并跳过；不能阻断审阅、日记生成和本地导出。
- COS 临时凭证只属于单次上传；不要缓存到 manifest、日记或导出 ZIP。

### 3.3 抽帧间隔与证据帧

- 短视频、普通大视频、一小时以上、两小时以上视频间隔不同；修改间隔时同步更新 README 和配置说明。
- 抽帧失败时回退到首帧或代表帧；必须记录帧数量和间隔原因。
- 证据副本是长期保留对象；原始下载媒体、临时帧图和解码中间文件应清理。

### 3.4 相对路径与图片裂图

- Markdown 和外链 HTML 一律使用相对路径；禁止把开发机绝对路径写入导出文件。
- ima 上传时先传图片取得远程地址，再替换 Markdown 图片链接；不要让知识库 Markdown 引用本地文件路径。
- 同名知识库条目幂等跳过；官方接口不支持覆盖已有文件时，不要设计自动覆盖逻辑。

### 3.5 汇总报告体积

- 周报、月报、年报不得出现 `data:image/` 或 Base64 data URI；`MarkdownExporter.guard_report_without_embedded_images()` 是最后防线。
- 长周期报告图片应使用外部相对路径；若媒体不可用，报告可退化为纯文字。

### 3.6 文件类型与大小限制

- Markdown / 文档类和图片类有独立大小上限；上传前在 `inspect_file()` 校验。
- 视频文件、`file://` 链接和外部视频平台链接不应进入知识库文件上传流程。

## 4. 开发背景与扩展新网盘

### 4.1 项目形成过程

这套实现最初来自真实的个人档案诉求：网盘相册、视频和音频需要被整理成可长期翻阅的生活记录，而不是停留在零散文件列表。早期约束包括网盘下载大小限制、云电脑算力和本地存储有限，以及直连请求容易被限速。

核心破局点是网页播放流：优先请求 `raw`，失败后降级 `low`；HLS 播放列表由带会话的 Python 请求解析，分片下载后用 FFmpeg 合并。流水线只保存抽帧所需证据副本，原始视频、临时分片和解码中间文件处理完成后清理。

导出架构围绕多端阅读设计：单日内嵌 HTML、外链 HTML 与原图素材、Obsidian Vault ZIP、纯 Markdown 知识库导入包。地点推断因素材缺少可靠位置元数据而不属于核心流程；周报、月报、年报始终禁止 Base64 内嵌图片。

知识库接入放弃浏览器扫码路径，改用开放平台 API。Markdown 本地相对路径无法被知识库解析，因此先上传图片取得云端 URL，再回填日记 Markdown 后上传。

### 4.2 新增网盘适配器

新增网盘适配器时，建议实现与 `QuarkAdapter` 同名或同职责的接口：

- 会话与鉴权检查；
- 目录遍历和文件元数据；
- 下载直连文件或播放流；
- 播放流降级策略；
- 媒体探测和代表帧抽取。

然后在 `src/pipeline.py` 中通过适配器选择器注入；流水线其余分类、证据保存和导出逻辑应保持不变。百度网盘、阿里云盘等接入时，先确认官方是否提供可自动化的下载或播放流接口；网页反爬和登录限制需要单独评估。

## 5. 如何扩展新导出端

新导出格式放在 `exporters/`，输入统一为日记 Markdown、证据媒体引用和配置：

1. 读取 `MarkdownExporter` 的图片引用；
2. 决定内嵌或外链；
3. 生成目标格式文件或 ZIP；
4. 在 `ArchiveExporter.build_all()` 中注册输出；
5. 长周期报告继续遵守禁止 Base64 内嵌规则。

## 6. 如何扩展新知识库与后续 AI 能力

新知识库适配器放在 `adapters/`，需要处理：

- 长期凭证读取，不硬编码到源码；
- 重复条目检查；
- 文件类型和大小校验；
- 临时凭证生命周期隔离；
- 上传失败返回非敏感错误；
- Markdown 图片远程化或保留知识库可解析的相对路径。

日记归纳层目前依赖大模型 Prompt 和可见证据线索。后续交由 Cursor、DeepSeek、Grok 等助手重构时，可优先评估：知识图谱或 GraphRAG 用于人物、活动与时间线关联；更稳定的 Token / Cookie 续期机制；新网盘与本地 NAS 适配器；以及新的知识库或笔记导出端。所有扩展仍需保留隐私边界和长周期报告禁止内嵌图片的约束。

## 7. 重构检查清单

提交前至少确认：

- [ ] `python -m py_compile` 通过所有 Python 文件；
- [ ] 源码和示例配置不含个人开发机绝对路径；
- [ ] 源码不含真实姓名、Client ID、API Key、Cookie 值或 Cookie 字段样例值；
- [ ] `.gitignore` 覆盖配置、Cookie、临时目录、媒体证据和导出 ZIP；
- [ ] 汇总报告守卫仍拒绝 `data:image/`；
- [ ] HTML 外链模式使用相对路径；
- [ ] HLS 分片目录和临时媒体可被清理；
- [ ] 知识库重复条目跳过而不是覆盖；
- [ ] 任一外部服务失败不会阻断本地日记生成。

## 8. 运行命令

```bash
python scripts/run_review.py --config config.yaml --dry-run
python scripts/run_review.py --config config.yaml
python scripts/run_build_archive.py --config config.yaml
python scripts/run_ima_import.py --config config.yaml 2026-12-07
```

`--dry-run` 只做鉴权、列目录和分类，不下载或解码媒体。
