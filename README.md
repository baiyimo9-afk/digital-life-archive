# Digital Life Archive

基于云电脑与大模型的全自动数字生活档案馆。系统从网盘相册中增量拉取照片和视频，通过播放流下载、完整解码和代表帧抽帧沉淀证据素材，再生成可在手机 HTML、Obsidian Vault 和知识库之间流转的日记档案。

## 核心亮点

- **突破网盘大文件下载限制**：普通下载接口对大文件受限后，改用网页播放接口的 `raw` / `low` 播放流；HLS 播放列表由 Python 会话下载分片，再用 FFmpeg 合并为本地 MP4。
- **秒级可解释抽帧分析**：短视频、普通大视频、一小时以上和两小时以上视频使用不同抽帧间隔；代表帧作为日记证据，原始临时媒体处理后清理。
- **多端日记输出**：
  - 手机阅读：压缩图片内嵌 HTML；
  - 电脑整理：外链 HTML + 原图素材文件夹、Obsidian Vault ZIP；
  - 知识库共享：纯 Markdown + 相对路径图片 ZIP，可导入 ima 知识库。
- **隐私优先**：Cookie、API Key、临时 COS 凭证不进入日志、日记、Markdown、HTML、ZIP 或定时任务规则；汇总报告禁止 Base64 内嵌图片。

## 产品示意图

这些说明图由 AI 生成，画面中的日记文字与场景均为虚构示例，不包含任何真实个人信息或凭证。

![网盘相册中的照片和视频，会经过下载与抽帧，生成日记，再分别送到手机、电脑和知识库。](docs/images/architecture-pipeline.jpg)

*网盘相册中的照片和视频，会经过下载与抽帧，生成日记，再分别送到手机、电脑和知识库。*

![同一天的生活记录，可以在手机 HTML、电脑 Obsidian 仓库和知识库 Markdown 之间流转。](docs/images/multi-end-exports.jpg)

*同一天的生活记录，可以在手机 HTML、电脑 Obsidian 仓库和知识库 Markdown 之间流转。*

![Cookie 和 API Key 只留在本机，不进入 Git、日记、日志或导出包。](docs/images/privacy-first.jpg)

*Cookie 和 API Key 只留在本机，不进入 Git、日记、日志或导出包。*

![单日日记可以内嵌图片供手机阅读；周报、月报、年报使用外链图片，避免文件过大导致手机卡顿。](docs/images/daily-vs-long-reports.jpg)

*单日日记可以内嵌图片供手机阅读；周报、月报、年报使用外链图片，避免文件过大导致手机卡顿。*

![夜间自动把当日影像整理成 Markdown、HTML 和 Vault ZIP。](docs/images/nightly-archive.jpg)

*夜间自动把当日影像整理成 Markdown、HTML 和 Vault ZIP。*

![长视频完整解码后按间隔抽帧，把代表帧作为日记证据。](docs/images/video-to-diary-frames.jpg)

*长视频完整解码后按间隔抽帧，把代表帧作为日记证据。*

## 真实界面示意（已脱敏）

除上方 AI 生成的产品示意图外，下面几张是真实交互界面的局部裁切，只保留导出与归档相关区域，并已用实心色块遮盖状态栏、头像、输入栏等无关信息。它们用于说明多端导出长什么样，不是原始聊天，也不是私人日记正文。

![Obsidian 仓库打包选项](docs/images/ui-redacted/ui-obsidian-export-options.jpg)

*Obsidian 仓库 ZIP / 安装包存档等导出选项。*

![Obsidian Vault 包交付](docs/images/ui-redacted/ui-obsidian-vault-ready.jpg)

*Vault ZIP 交付示意。*

![多格式导出：Markdown、HTML、日记 ZIP、Obsidian Vault ZIP](docs/images/ui-redacted/ui-multi-format-exports.jpg)

*Markdown / HTML / 日记 ZIP / Obsidian Vault ZIP 四类导出。*

![知识库专用 Markdown 导入包](docs/images/ui-redacted/ui-ima-markdown-package.jpg)

*面向知识库的纯 Markdown + 相对路径图片导入包。*

![导出规则与多端打包进展](docs/images/ui-redacted/ui-pipeline-export-milestones.jpg)

*导出规则与多端打包相关的进展记录。*

更多说明见 [`docs/images/ui-redacted/`](docs/images/ui-redacted/)。

## 效果演示：一张图 + 时间 + 发生了什么

项目的核心产出不是「再生成一张说明图」，而是把每天的照片 / 视频整理成可阅读的生活记录：**每一条证据 = 一张图 + 时间 + 发生了什么**。

下面是仓库内的虚构样例日（人物、地点、事件与图片均为编造或 AI 生成，不含真实个人数据）。完整 Markdown 与证据图见 [`examples/demo-day/`](examples/demo-day/)。

### 时间轴（摘录）

- **09:18**：咖啡馆桌面 — 晨读停留
- **14:36**：公园步道 — 午后散步
- **18:22**：手机美食教程代表帧 — 晚间观看短视频
- **21:05**：书桌夜读 — 整理笔记

### 单条证据示例

![咖啡馆桌上的咖啡与书本](examples/demo-day/evidence/2026-03-15/img_01.jpg)

*2026-03-15 09:18 · 咖啡馆晨读：桌面上的咖啡与书本；可见事实写画面里有什么，生活线索写这件事大概在过怎样的一天。*

![阳光下的公园步道与远处喷泉](examples/demo-day/evidence/2026-03-15/img_02.jpg)

*2026-03-15 14:36 · 公园散步：林荫步道与远处喷泉。*

![台灯下的书桌、笔记本与电脑](examples/demo-day/evidence/2026-03-15/img_03.jpg)

*2026-03-15 21:05 · 书桌夜读：台灯、笔记本与电脑（演示画面，无账号或密钥）。*

更多条目（含视频代表帧字段：时长、类型、可见事实）见 [`examples/demo-day/2026-03-15.md`](examples/demo-day/2026-03-15.md)。

### 功能演示视频

另有一支约 55 秒的功能演示短片（虚构叙事，非真实照片 / 真实聊天）：

- 视频：[`docs/demo/diary-story.mp4`](docs/demo/diary-story.mp4)（约 12 MB，1920×1080；为方便克隆已再压缩）
- 目录说明：[`docs/demo/`](docs/demo/)
- 配乐：Kevin MacLeod《Gymnopédie No.1》（CC BY），许可见 [`docs/demo/MUSIC-LICENSE.txt`](docs/demo/MUSIC-LICENSE.txt) 与 [`docs/demo/配乐许可.txt`](docs/demo/配乐许可.txt)

片中人物与事件均为虚构，仅用于说明「影像 → 归档 → 日记」的流程观感。视频源工程不在本仓库。

## 架构流程

```mermaid
flowchart TD
    A[网盘目录鉴权与会话] --> B[增量列出照片与视频]
    B --> C{文件类型分类}
    C -->|照片| D[下载原图并生成压缩证据图]
    C -->|短视频/大视频| E[raw 播放流，失败降级 low]
    E --> F[HLS 分片下载或直连下载]
    F --> G[FFmpeg 完整解码并按间隔抽帧]
    G --> H[保留视频代表帧与照片证据副本]
    H --> I[日记 Markdown 与时间线索引]
    I --> J[内嵌 HTML]
    I --> K[外链 HTML + 素材文件夹]
    I --> L[Obsidian Vault ZIP]
    I --> M[ima Markdown 导入 ZIP / API 上传]
```

## 目录结构

```text
OpenSource_Digital_Life_Archive/
├── README.md
├── AGENT_HANDOVER.md
├── requirements.txt
├── config.example.yaml
├── .gitignore
├── adapters/
│   ├── quark_adapter.py          # 网盘列表、播放流、HLS、下载、抽帧
│   └── ima_adapter.py             # 知识库鉴权、重复检查、COS 上传、条目写入
├── exporters/
│   ├── markdown_exporter.py       # 日记索引、图片引用、报告图片内嵌守卫
│   ├── html_exporter.py           # 内嵌版 / 外链版 HTML
│   ├── obsidian_exporter.py       # Obsidian 配置与 Vault ZIP
│   └── archive_exporter.py        # 每日 ZIP、ima Markdown ZIP、打包编排
├── scripts/
│   ├── run_review.py              # 网盘审阅入口
│   ├── run_build_archive.py       # 日记与导出包构建入口
│   └── run_ima_import.py           # 单日日记和证据图知识库上传入口
├── docs/
│   ├── images/                   # 产品说明示意图（AI 生成，虚构场景）
│   ├── images/ui-redacted/       # 真实界面局部示意（已脱敏）
│   └── demo/                     # 功能演示视频与配乐许可（体积较大）
├── examples/
│   └── demo-day/                 # 效果演示：一张图 + 时间 + 发生了什么
└── src/
    ├── config.py                  # YAML 配置加载
    └── pipeline.py                # 文件分类、下载、解码、证据帧流水线
```

## 快速开始

### 1. 安装依赖

需要 Python 3.10+，系统外部依赖为 FFmpeg 和 FFprobe。

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. 准备配置

```bash
cp config.example.yaml config.yaml
```

在 `config.yaml` 中填写：

- `quark.cookie_jar`：已登录网盘网页会话导出的 MozillaCookieJar 文件路径；
- `archive.root`：本地档案馆根目录；
- `ima.knowledge_base_id`：目标知识库 ID；
- `ima.client_id_env` / `ima.api_key_env`：环境变量名，或使用受限本地凭证文件。

不要把真实 Cookie、API Key、照片、日记素材或生成的 ZIP 提交到 Git。`.gitignore` 已覆盖常见敏感文件和导出目录。

### 3. 运行网盘审阅

```bash
python scripts/run_review.py --config config.yaml --dry-run
python scripts/run_review.py --config config.yaml
```

流水线会完成鉴权检查、文件分类、播放流下载、解码、抽帧和证据副本保存。日记正文可由大模型基于证据记录和可见画面线索生成；证据不足的人物、关系、情绪和地点应标记为待确认。

### 4. 构建日记导出包

```bash
python scripts/run_build_archive.py --config config.yaml
```

输出包括：

- 每日日记 Markdown；
- 内嵌压缩图 HTML；
- 外链 HTML 与素材文件夹；
- 每日日记 ZIP；
- Obsidian Vault ZIP；
- ima Markdown 导入 ZIP。

### 5. 上传到知识库（可选）

```bash
python scripts/run_ima_import.py --config config.yaml 2026-12-07
```

脚本先上传证据图片并取得可访问地址，再把 Markdown 中的图片链接替换为远程地址；同名条目幂等跳过，不覆盖知识库已有内容。

## 定时任务示例

Linux `cron` 可在每天本地时间运行审阅和打包；知识库上传失败只记录非敏感原因，不阻断日记生成：

```cron
0 * * * * cd /path/to/project && python scripts/run_review.py --config config.yaml
30 0 * * * cd /path/to/project && python scripts/run_build_archive.py --config config.yaml
40 0 * * * cd /path/to/project && python scripts/run_ima_import.py --config config.yaml
```

## 导出规则

- **单日 HTML**：内嵌版允许压缩后 Base64 图片；外链版使用相对路径和原图素材文件夹。
- **周报 / 月报 / 年报**：禁止 Base64/data URI 内嵌图片，只能使用外部相对图片路径或纯文字报告，避免超大文件导致设备卡死。
- **ima 导入包**：只包含 Markdown 日记和图片文件夹；排除 HTML、其他 ZIP 和 Obsidian 配置。
- **临时文件**：HLS 分片、解码中间文件和临时帧图在单条素材处理完成后清理；长期保留的只有证据副本和导出包。

## 安全边界

- 网盘 Cookie 只用于当前会话鉴权；日志和台账不保存 Cookie 值、授权头或下载授权值。
- ima 长期凭证只从环境变量或受限本地凭证文件读取；COS 临时凭证仅用于单次上传，不落盘到 manifest。
- 私人对话原话、亲密细节和临时情绪不进入长期日记；音频转写只提炼非敏感活动线索。
- 若网盘会话、播放流或知识库接口变更，适配器应返回非敏感错误原因，避免整批任务中断。

## 开发纪实：从网盘限制到多端档案闭环

### 第一阶段：痛点与网盘限制

初始目标不是单纯下载文件，而是让 AI 持续读取网盘相册、视频和音频线索，提取时间、地点、人物、动作等可归档信息，再组织成按日、周、月、年串联的生活日记。

落地时遇到三类约束：

1. 网盘下载接口对单文件大小存在限制；
2. 云电脑算力和本地存储有限，不适合直接全量下载并解码 TB 级原画视频；
3. 普通直连请求容易受到网盘限速影响。

破局方向是使用网盘网页播放接口的播放流：优先尝试 `raw`，不可用时降级 `low`；Python 会话解析 HLS 播放列表，下载分片后交由 FFmpeg 合并。这样只拉取抽帧分析所需的播放流，避免把原始大文件完整写入本地磁盘。

### 第二阶段：目录架构与算力保护

档案馆采用时间线优先的目录组织：日记按年、月、日归档；证据媒体通过相对路径引用，避免解压或迁移后图片裂开；总索引负责串联日记条目。地点归纳因原始素材缺少可靠位置信息而不纳入核心流程。

导出矩阵覆盖手机阅读、电脑整理和知识库共享：

- **单日内嵌 HTML**：图片压缩后以 Base64 嵌入，适合手机直接打开或转发；
- **单日外链 HTML**：HTML 使用相对路径，原图保留在素材文件夹，适合 PC 端查看细节；
- **Obsidian Vault ZIP**：包含基础 Vault 配置，解压后可直接导入 Obsidian；
- **ima Markdown ZIP**：只包含 Markdown 日记和图片文件夹，图片继续使用相对路径。

周报、月报、年报禁止内嵌 Base64 图片，只能使用外部相对路径或纯文字报告，避免长周期汇总文件膨胀到设备难以打开。

### 第三阶段：知识库接入

知识库接入优先使用开放平台 API，而不是依赖无头浏览器扫码。标准流程为：创建媒体条目 → 上传 COS 对象 → 写入知识库条目。

由于知识库无法解析本地 Markdown 相对路径，上传流程先提交证据图片并取得云端地址，再把 Markdown 中的图片链接替换为远程地址，最后上传日记 Markdown。同名条目幂等跳过，不覆盖知识库已有内容。

### 第四阶段：后续 AI Agent 扩展方向

- **网盘适配器**：在 `adapters/` 下为新网盘实现同类接口，保持鉴权、目录遍历、播放流下载、媒体探测和抽帧职责一致；
- **长效鉴权**：持续优化会话续期和凭证失效检测；Cookie 或 Token 过期时只返回非敏感错误，不阻断本地日记生成；
- **日记归纳能力**：日记正文由大模型基于证据线索生成；后续可接入知识图谱或 GraphRAG 类能力，增强人物、活动和时间线之间的关联；
- **新增导出端**：在 `exporters/` 下实现统一的 Markdown 与图片引用输入，再生成目标格式；长周期报告仍需遵守禁止内嵌图片的规则。
