# NoteFlow · 手写笔记智能整理

> 把手写笔记丢进文件夹，它自己变成可检索、可关联、可渲染的电子笔记。

NoteFlow 是一个 Windows 桌面小工具（Python + tkinter 界面，PyInstaller 打包成 exe，
**不需要安装 Python、不需要打开浏览器、不需要登录任何网站**）。它监听你指定的文件夹，
对手写笔记图片 / PDF / GoodNotes 导出文件依次完成
**预处理 → 多模态识别 → 结构化 Markdown → 归档进 Obsidian vault**，
并在归档时自动刷新课程索引、课程总览、Mermaid 思维导图和跨笔记双向链接。

```
手写笔记图片 / 扫描 PDF / GoodNotes 导出
        │
        ▼
   ┌─────────┐   ┌──────────┐   ┌────────────────┐   ┌────────────────┐
   │ 预处理   │ → │ 多模态识别 │ → │ 结构化 Markdown│ → │ Obsidian vault │
   └─────────┘   └──────────┘   └────────────────┘   └────────────────┘
    转正/去阴影      文字+版面结构     标题/重点/公式/箭头     归档/索引/导图/双链
```

---

## 版本、在线演示与分支说明

- **当前最新版本：v0.3.1，也是本届参赛版本**。版本号唯一来源是仓库根 [`VERSION`](VERSION)（内容 `0.3.1`）；Windows 安装包见 [GitHub Release `v0.3.1`](../../releases/tag/v0.3.1)，发布分支为 [`release/0.3.1`](../../tree/release/0.3.1)。
- **GitHub Pages 演示播放页**：<https://xuejunhong-x.github.io/NoteFlow/>（浏览器直接打开，无需下载）。
- **单文件交互演示**：[`deliverables/demo-index.html`](deliverables/demo-index.html)（单文件内联 CSS/JS，双击即可离线打开；与仓库内 [`docs/demo/index.html`](docs/demo/index.html) 同源同步）。
- **分支说明**：`release/0.3.1` 承载 v0.3.1 的发布与参赛内容；该分支会合并回默认分支 `main`，合并后仓库首页展示的即为 v0.3.1 的 README。历史 release tag：v0.1.0 / v0.1.1 / v0.1.2。

---

## 评审 3 步验收（无需装 Python、无需 Key、断网可开）

1. **打开交互演示**：在线演示播放页见 <https://xuejunhong-x.github.io/NoteFlow/>；离线可用浏览器直接打开仓库中的 [`deliverables/demo-index.html`](deliverables/demo-index.html)（或同源的 [`docs/demo/index.html`](docs/demo/index.html)）。页面为单文件内联 CSS/JS，无外链、无 Key；演示数据来自本地离线运行 `python demo.py --mock --clean`，页面常驻「演示数据，来自本地离线运行」。
2. **走完 6 步**：导入示例 → 处理中 → 结构化 Markdown → 课程索引 → 双链 → 复习卡；再点一次「插入坏链」看系统拒绝并给出中文原因（端点不存在 / 大小写不匹配 / 路径越界 / 端点无意义），翻看 4 张失败态卡片（无 Key / 断网 / 扫描件模糊 / 超大文件）。
3. **对照截图与脚本**：逐张核对 [`docs/materials/screenshot-list.md`](docs/materials/screenshot-list.md)（S1–S7，其中 S3/S4 为已交付实拍，S1/S2/S5/S6/S7 如实标注「待 Windows 实机补拍」）、3 分钟脚本 [`docs/materials/video-script-3min.md`](docs/materials/video-script-3min.md)（178 秒）、分镜 [`docs/materials/storyboard.md`](docs/materials/storyboard.md)、结构化对比页 [`docs/materials/structured-vs-transcript.html`](docs/materials/structured-vs-transcript.html) 与产物校准 [`docs/materials/before-after-calibration.md`](docs/materials/before-after-calibration.md)。

> 交付报告：[`docs/交付/NoteFlow-v0.3.0-参赛交付报告.md`](docs/交付/NoteFlow-v0.3.0-参赛交付报告.md)；项目说明：[`docs/项目说明.md`](docs/项目说明.md)；提交核对总表：[`docs/提交清单/submission-checklist.md`](docs/提交清单/submission-checklist.md)；体验评审：[`docs/review/experience-review.md`](docs/review/experience-review.md)。

---

## 一、它解决什么问题

用 iPad、纸笔或拍照记的笔记，天然有三个硬伤：

1. **只能看，不能搜** —— 手写内容不在任何全文检索里；
2. **不能连** —— 这门课的「导数」和那门课的「微分方程」之间没有链接；
3. **整理成本高** —— 期末回头看，几百页手写笔记要么重抄一遍，要么放弃。

市面上的手写 OCR 大多只给一段「文字墙」，丢了标题层级、重点标记和箭头关系，整理价值有限。
NoteFlow 做的不是「转文字」，而是**转成一份结构完整、能直接放进知识库的笔记**：
识别时同时还原标题层级、荧光笔重点、箭头语义，输出即 Obsidian 可用的 Markdown。

先看 6 步离线交互演示：[`docs/demo/index.html`](docs/demo/index.html)（浏览器直接打开，单文件、无外链、无 Key）；
前后效果对比见 [`docs/before-after.html`](docs/before-after.html)（浏览器直接打开，纯静态单文件）。

---

## 二、下载并运行（免安装）

去 **[Releases](../../releases)** 下载 `NoteFlow-<版本>-win64.zip`。

当前版本：**v0.3.1**。版本号唯一来源是仓库根 [`VERSION`](VERSION)（内容 `0.3.1`）；
README 只展示当前版本，`build.ps1` 读取它写入包内 `VERSION.txt` / `latest.json`，
`scripts/release.ps1` 读取它校验 zip 名、包内文件与 README 声明，四处不再各自维护版本号。

**当前版本 v0.3.1**

| 项 | 值 |
|---|---|
| 版本源 | `VERSION` = `0.3.1` |
| Windows 安装包 | [`NoteFlow-v0.3.1-win64.zip`](../../releases/tag/v0.3.1)（87,568,242 字节 / 约 83.51 MiB，1,192 个条目；SHA-256 `733d09829318b0246dc0bde19a355cefbda747ba479676b127a2eed951073ec4`，来自 [Build Windows 运行 51759515867](https://github.com/XueJunHong-X/NoteFlow/actions/runs/51759515867)；v0.3.0 CI 构建包为 87,565,147 字节，SHA-256 见 `deliverables/SHA256SUMS.txt`） |
| 离线交互演示包 | `NoteFlow-v0.3.0-demo.zip`（67,337 字节，仅含单文件 `index.html`）SHA-256 `ec23a2d14d0a890387c80cfd45cb8b1ec6fcb3ca6bf559c6210a71ef8be73b56` |
| 交互演示页（仓库内） | [`docs/demo/index.html`](docs/demo/index.html)（140,042 字节，单文件内联 CSS/JS；工作树与 HEAD blob 一致，LF）SHA-256 `b6a8a11d8b6049953680aeed9c43c28311060365051a7ea350bbe641286dca90` |
| 对比页（仓库内） | [`docs/materials/structured-vs-transcript.html`](docs/materials/structured-vs-transcript.html) SHA-256 `751dfedcbad7c35402c09b2e99afd00e996e2dbef49152db5cde85515fb271a3` |
| 交付 bundle | `release-0.3.0-delivery.bundle`（含完整 `main` 与 `release/0.3.0`）；SHA-256 记录在交付回执与 `deliverables/SHA256SUMS.txt`（bundle 无法内嵌自身哈希） |

> 阶段 7 评审时的演示页基线 SHA-256 为 `0b9081fccc6ed8423f5a1aa703e8e7edc817fb2dc736009c5c1fc811d48f6ae3`；第 10 阶段按评审 m1 仅调整两处颜色令牌（`--muted #8A8172→#6E685B`、`--accent #2E6AFB→#1F55E0`，按钮 hover 同步改为 `#1846BD`），结构、文案与交互未变，`docs/demo/verify_demo_page.py` 复跑仍 **42/42 PASS**。完整证据与 SHA 清单见 [`docs/交付/NoteFlow-v0.3.0-参赛交付报告.md`](docs/交付/NoteFlow-v0.3.0-参赛交付报告.md)。

**历史版本（已发布，仅作回溯）**

| 版本 | 附件 | 大小 | SHA-256 |
|---|---|---|---|
| v0.1.2（pre-release） | `NoteFlow-v0.1.2-win64.zip` | 85,019,642 字节（81.1 MiB） | `8776f967bb4b22d4549292a027b95ad32716151de764ba2ad901a186edc68bb9` |
| v0.1.1 | `NoteFlow-v0.1.1-win64.zip` | 84,926,042 字节（81.0 MiB） | `d6660dbc7ef093e1206a4af961cb4e18f02f04f2faf1f111906b3864e1be5e6a` |

下载后可用 `Get-FileHash .\NoteFlow-<版本>-win64.zip -Algorithm SHA256` 核对完整性。

1. 解压 zip，得到一个 `NoteFlow` 文件夹（**不要只拷 exe**，`_internal` 是它的运行库）；
2. 双击 `NoteFlow.exe`；
3. 第一次打开没有 API Key，右上角模式开关显示「**离线示例**」，首屏会提示未配置 Key；
4. 点「**离线演示**」——用随包的 2 张合成样例图跑完整条链路，结束后笔记库、最近笔记与
   「在 Obsidian 中打开」都会指向这份演示产物（状态栏标识「演示产物 · 非真实识别」），
   产物写在 `output\sample-demo`，不会混进你的真实笔记；点路径条的「**返回我的笔记库**」
   或保存设置即可退出演示视图（无 Key 也适用），有 Key 时切回「真实识别」也会恢复真实 vault；
5. 处理自己的笔记：把文件/文件夹**直接拖进窗口**即可开始；也可以点「**选择文件**」或
   「**开始处理**」处理收件箱里已有的文件。

> 离线演示不调用任何接口，只是用内置的示例识别结果把链路跑给你看；
> **它不等于真实识别**，横幅与按钮上的文案会一直标明这一点。
>
> 注意：如果已配置 Key 但把模式开关拨到「离线示例」再处理**自己的文件**，当前实现仍会把
> 示例识别结果写进你配置的 vault，完成横幅与「本次任务」会标明「（离线示例，非真实识别）」。
> 彻底禁止离线模式写真实 vault 尚未实现，列入交付报告的「待用户确认」。

### 交付包结构

| 交付物 | 包内结构 | 说明 |
|---|---|---|
| 交互演示包 `NoteFlow-v0.3.0-demo.zip` | `index.html`（仅此一个文件，67,337 字节） | 解压后双击 `index.html` 即可；单文件内联 CSS/JS，无外链、无 Key、断网可开 |
| Windows 安装包 [`NoteFlow-v0.3.1-win64.zip`](../../releases/tag/v0.3.1)（已随 [Release v0.3.1](../../releases/tag/v0.3.1) 发布，源自 [CI 运行 51759515867](https://github.com/XueJunHong-X/NoteFlow/actions/runs/51759515867)） | `NoteFlow/NoteFlow.exe` + `NoteFlow/_internal/`（运行库、`docs/byok-guide.html` 等）+ `NoteFlow/VERSION.txt` | **必须整个 `NoteFlow` 文件夹一起拷**，不能只拷 exe；包内 `VERSION.txt` 与 `latest.json` 均由 `VERSION` 生成 |
| 源码交付（本仓库 `release/0.3.1`） | 见 [§十 目录结构](#十目录结构) 与 [`docs/`](docs/) | 含离线演示页、截图清单/视频脚本/对比页、证据日志、交付报告与提交清单 |

### 用真实识别（需要你自己的 API Key）

1. 点右上角「**设置**」，填 API Key（接口地址与模型名已有默认值）；
2. 点「**测试连接**」，看到「连接正常」；
3. 保存后把模式开关拨到「**真实识别**」，再拖入文件或点「开始处理」。

> 不知道怎么获取或填写 Key：设置页有「**说明书**」按钮，直接打开随包内置的离线说明书
> （压缩包内 `NoteFlow\_internal\docs\byok-guide.html`）；在仓库里也可以打开
> [`docs/byok-guide.html`](docs/byok-guide.html) 查看。

真实识别需要联网，并且会消耗模型额度：**每页一次调用，实测 6–35 秒/页**。
配置只保存在本机 `%APPDATA%\NoteFlow\config.json`，Windows 下 Key 经 DPAPI 按当前用户加密，不进仓库、不打进 exe；
界面上 Key 默认打码显示，投屏演示时不会泄露。

> 想用命令行而非桌面界面，也可以把 Key 写进仓库根目录的 `.env`（参考 `.env.example`）。
> 命令行模式读取环境变量 / `.env`，与界面配置互不干扰。

### 界面上的东西

| 区域 | 作用 |
|---|---|
| 拖入区 | 拖文件即开始处理（原文件不复制、不移动）；拖文件夹会把它设为收件箱 |
| 收件箱 / 笔记库 | 当前工作目录，可「更改」；「打开」直接跳过去 |
| 模式开关 | 「真实识别 / 离线示例」一眼可辨，无 Key 时自动回退离线 |
| 开始处理 / 停止处理 | 单次处理收件箱并给出进度；运行中可随时停止，已完成的页保留 |
| 开始监听 / 停止监听 | 常驻监听，往收件箱丢文件即处理 |
| 本次任务 | 进度条、当前文件、已完成页数、失败数与估算消耗 |
| 失败项 | 逐条列出失败文件/页与中文原因，支持「全部重试」 |
| 日志区 | 实时日志，可复制/清空，失败同时写入 `failures.jsonl` |
| 设置 | 收件箱、笔记库、API Key、接口地址、模型名，以及「测试连接」 |

首次启动会自动创建工作目录 `inbox`（收件箱）、`output`（中间产物）与 `vault`（Obsidian 笔记库）；
路径可以在「设置」里改，也可以用环境变量 `NOTEFLOW_WORKSPACE` 指定一个总目录。

### 首次启动与跨机器运行注意事项

- **必须整个文件夹一起拷**，不要单独拷 `NoteFlow.exe`；
- 目标机器需要 64 位 Windows 10 及以上，**不需要装 Python**；
- 首次启动会慢一些（1–3 秒，杀软在扫描新文件），后续正常；
- exe 未做代码签名，Windows SmartScreen 可能提示「未知发布者」，选择「更多信息 → 仍要运行」；
- 极少数机器缺少 VC++ 运行库时会提示缺少 `VCRUNTIME140.dll`，装一次
  Microsoft Visual C++ 2015-2022 Redistributable (x64) 即可；
- 真实识别需要能访问模型接口的网络；离线示例完全不需要网络。

### v0.3.0 P0 修复

- Windows 原子替换遇到文件占用时进行有限指数退避重试；耗尽后保留原文件并提示关闭占用程序；
- 新清单的 `pages[].confidence` 明确为 `unsupported`，mock 不再写固定 `0.5` 占位置信度；
- `--rebuild-vault` 区分空输入（退出码 3）、全部失败（1）和部分成功（0，附真实成功/总数）；
- 新增 Windows + Ubuntu CI、移除个人工作区/清理保护路径硬编码，并忽略 `artifacts/*.bundle`。

### v0.2.0 相对 v0.1.2 改了什么

- **三页签与复盘**：收件箱 / 复盘 / 笔记库共用同一套 Controller；复盘页提供月度 KPI、近 6 月趋势、课程分布、日历热力与 Top5，并支持 Markdown / HTML 导出。
- **数据可靠性**：写盘原子化、清单 schema 2（含页级记录与 `source_sha256`）、旧清单自动迁移、同内容换名复制去重、全失败判失败并返回非零退出码。
- **版本单一源**：版本号只写在 `VERSION`，`build.ps1` 与 `scripts/release.ps1` 都从这里读取并交叉校验。
- **离线示例标识**：无 Key 或离线示例模式下，状态栏常驻「离线示例模式 · 非真实识别」；演示运行中显示「离线演示中 · 非真实识别」，结束后显示「演示产物 · 非真实识别」，并继续提示「这不是真实识别」。

### v0.1.2 相对 v0.1.1 改了什么

- **纯 BYOK 说明书动线**：设置页新增「说明书」按钮，打开随包离线 HTML（`docs/byok-guide.html`）；Key 状态行显示末四位与验证时间；程序不内置、不代管任何 Key，也不把 Key 写进日志或打包产物。
- **清理本地缓存更可信**：先扫描后执行、五项校验；只清理受管收件箱，vault / 演示环境 / 参赛材料 / 程序状态文件全部拒绝；OneDrive 同步目录只允许释放，删除只走回收站；释放后重读文件属性、确认已脱水才统计字节，修复了旧版把逻辑大小当本地占用而虚报「释放 0 B」的问题。
- **界面修复**：设置页可滚动（100% / 125% 缩放下底部按钮不再被裁切）、导出对话框五个按钮样式统一、清理缓存窗口对齐、主界面按钮风格统一。

识别、结构化、归档、索引、双链、导图与导出逻辑未改动，打包方式不变；完整说明见 [v0.1.2 release 说明](../../releases/tag/v0.1.2)。

---

## 三、从源码运行（开发 / 命令行）

```powershell
# 需要 Python 3.10+（开发环境为 3.12）
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

python gui.py            # 桌面界面（和 exe 完全一样）
python demo.py           # 命令行一键演示：无 Key 自动走离线示例
python main.py --once    # 命令行单次处理
```

运行测试：

```powershell
python -m pytest -q
```

测试文件数量按当前检出分支的 `tests/test_*.py` 实际计数，不跨分支写死：`main`（v0.3.1 基线）为 **13 个**；`feat/goodnotes-compose` 因新增 `test_goodnotes_compose.py`、`test_naming.py` 为 **15 个**。阶段 0 的八项风险使用独立的预期失败用例标记，解除条件见各用例 docstring；它们计入测试项数，但不计入“已修复风险”。

### 命令行参数（仍然全部可用）

| 参数 | 作用 |
|---|---|
| `--watch-dir` / `--output-dir` / `--vault-dir` | 覆盖监听目录、输出目录、vault 目录 |
| `--once` | 处理一次后退出，不常驻 |
| `--mock` / `--dry-run` | 离线示例 / 仅拆页与预处理 |
| `--max-pages N` | 每个文档最多处理前 N 页（页数即成本） |
| `--process-existing` | 常驻监听启动时先扫一遍已有文件 |
| `--no-links` / `--refresh-links` | 本次不生成双链 / 按当前 vault 全量重算双链 |
| `--rebuild-vault` / `--rebuild-from` | 用已有 Markdown 重建 vault |
| `--use-onedrive` / `--detect-onedrive` | 写入 OneDrive 同步目录 / 只探测路径 |
| `--log-level` | DEBUG / INFO / WARNING |

exe 也保留了两个命令行入口：

```powershell
NoteFlow.exe --selftest                      # 无界面自检：离线跑完全链路并写报告
NoteFlow.exe --cli --once --mock --watch-dir "D:\我的笔记"
```

`--selftest` 会把结果写到工作区的 `output\selftest\selftest.json`（含页数、耗时、产物路径）。
`--cli` 会沿用桌面版 `config.json` 里的收件箱/输出/笔记库与接口配置，命令行参数优先级更高。

### demo.py 的额外参数

```powershell
python demo.py --mock                            # 强制离线
python demo.py --input 我的笔记\ --out output/x   # 换输入输出
python demo.py --clean                           # 先清空演示输出目录
python demo.py --max-pages 3                     # 每个文档只跑前 3 页（控成本）
```

---

## 四、构建 exe

```powershell
.\build.ps1              # 默认构建（--onedir + --windowed）
.\build.ps1 -SkipInstall # 依赖已装好时跳过 pip
.\build.ps1 -Console     # 临时排查启动问题：构建带控制台的版本
```

构建脚本做了这些事：

- 创建/复用 `.venv`，安装 `requirements.txt` 与 PyInstaller；
- 把 `tests\sample_images\*.png` 复制到一个临时暂存目录后打包 ——
  **只收合成样例图，`tests\sample_images\real\`（个人真实笔记）绝不进安装包**；
- 补齐运行时才 import 的隐藏依赖：`cv2`、`numpy`、`PIL.Image`、`fitz`/`pymupdf`、
  `watchdog.observers.winapi`、`requests` 以及 `src.*` 各模块；
- 打包后裁掉运行时用不到的体积：OpenCV 的视频编解码库、PyMuPDF 的版面/表格 ONNX 模型。

### 体积预期

| 构成 | 约 |
|---|---|
| OpenCV（静态图处理核心） | 110 MB |
| PyMuPDF（PDF 渲染） | 45 MB（裁掉 ONNX 后） |
| numpy + OpenBLAS | 40 MB |
| Tk / Python 运行时 / 其余依赖 | 其余 |
| **实测整目录** | **209.6 MB** |

体积大是「把图像、PDF、GUI 运行时全塞进一个目录」的必然代价。下表的整目录体积与压缩包体积来自历史版本实测：
v0.1.2 压缩包 81.1 MiB（85,019,642 字节），v0.1.1 压缩包 81.0 MiB（84,926,042 字节）；
v0.3.0 CI 构建包为 87,565,147 字节（SHA-256 见 `deliverables/SHA256SUMS.txt`）；当前版本 v0.3.1 的 Release 安装包为 87,568,242 字节（约 83.51 MiB，SHA-256 `733d09829318b0246dc0bde19a355cefbda747ba479676b127a2eed951073ec4`，见 [Release v0.3.1](../../releases/tag/v0.3.1)）。离线交互演示包 `NoteFlow-v0.3.0-demo.zip` 仅 67,337 字节，
因为它只含单文件文本 HTML，不包含 OpenCV/PyMuPDF/numpy/Tk 等桌面运行时。

---

## 五、支持的输入与真实限制

| 输入 | 处理方式 | 实际表现 |
|---|---|---|
| 图片（png/jpg/jpeg/bmp/webp） | 预处理后整页视觉识别 | 主力场景，中文连笔、数学符号、公式还原到符号级 |
| PDF | 按页栅格化；**有文字层且不是整页图**时优先抽文字，只整理版面 | 印刷体几乎全对；扫描件走视觉识别 |
| `.goodnotes` | 解压 zip 容器，取内嵌位图（课件截图/翻拍照） | **只能读到内嵌图片，读不到矢量笔迹** |

关于 `.goodnotes`，需要明确说明：

- GoodNotes 的笔迹是矢量对象（`notes/*.pb`），不是位图。NoteFlow 目前**没有渲染矢量笔迹**，
  所以它识别的是这个笔记本里插入的课件截图、拍下来的讲义，**不是你自己手写的那部分**；
- 如果一个 `.goodnotes` 里只有笔迹、没有任何位图，程序会明确报错并留痕，不会静默产出空笔记；
- **推荐做法**：在 GoodNotes 里 `分享 → 导出 PDF`，再把 PDF 丢进监听目录。这样手写笔迹会被栅格化，
  识别效果与拍照笔记一致。

其它已知限制：

- `.goodnotes` 的页序是「提取顺序」，不等于 GoodNotes 里的真实页码（frontmatter 中已用 `page_note` 标注）；
- 同尺寸的内嵌图变体未做去重，可能多出一页；
- 跨笔记双链只认字面（「高阶导数」不会自动连到「常用函数的 n 阶导数公式」），靠别名表补充；
- 版面语义仍是模型判断：极少数「解 / 例 / 注」类续写句可能被误判为标题（已做降级兜底），
  装饰性箭头可能被误读成概念关系（已做端点过滤）；
- **桌面版不是「完全离线可用」**：界面是离线的，但真实识别必须联网调用模型；
  没有网络/没有 Key 时只能用离线示例看链路。

---

## 六、输出结构

归档目录按**课程名**分组（学科只作为标签，不参与目录）：

```
<output>/
├── vault/                     ← Obsidian vault，直接用它打开
│   ├── 课程总览.md             ← 顶层索引，自动维护
│   ├── 高等数学/
│   │   ├── 高等数学 索引.md
│   │   └── 常用函数的n阶导数公式.md
│   └── 未分类/                 ← 推不出课程时的兜底，不影响落盘
├── notes/                     ← 默认重建输入目录；当前正常识别链路尚不写入（已知风险）
├── preprocessed/              ← 预处理后的图片（排查质量问题用）
├── pages/                     ← PDF / .goodnotes 拆页中间图
└── failures.jsonl             ← 失败留痕：一行一条 JSON
```

单篇笔记的样子：

````markdown
---
title: "Biology - Photosynthesis"
subject: "未分类"
course: "未分类"
source: "sample_note_01.png"
source_type: "image"
created: 2026-01-01T09:00:00
tags: ["Biology", "Photosynthesis"]
---

# Light reaction
Happens in the thylakoid membrane
**Produces ATP and NADPH**        ← 荧光笔/框选重点自动加粗

## 关联概念
- [[#Light reaction]] → Dark reaction (Calvin cycle)（推导）

## 思维导图
```mermaid
mindmap
  root((Biology - Photosynthesis))
    Light reaction
    Dark reaction （Calvin cycle）
    Exam tip
```
````

---

## 七、架构

```mermaid
flowchart TD
    G1[gui.py<br/>tkinter 界面] -->|单次处理 / 监听| B[watcher.py<br/>watchdog 监听 + 文件稳定检测]
    G1 -->|内置样例演示| C
    A[文件夹投递<br/>图片 / PDF / .goodnotes] --> B
    B --> C[loader.py<br/>拆页：PDF 栅格化 / goodnotes 解包]
    C -->|有文字层| D[recognizer.recognize_text]
    C -->|图片页| E[preprocessor.py<br/>EXIF 转正 · 去阴影 · 投影法纠偏 · CLAHE]
    E --> F[recognizer.recognize_image<br/>多模态模型 + 结构化 JSON 契约]
    F -.无 Key.-> M1[offline_samples.py<br/>内置示例结果]
    D --> G[organizer.archive_note<br/>唯一归档收口]
    F --> G
    M1 --> G
    G --> H[markdown_gen.py<br/>标题层级 · 重点 · LaTeX 公式]
    G --> I[linker.py<br/>概念提取 · 别名归一 · 打分 · 注入双链]
    G --> J[mindmap_gen.py<br/>Mermaid mindmap]
    G --> K[vault 写入 + 课程索引 + 课程总览]
    H --> K
    I --> K
    J --> K
    K --> L[(Obsidian vault)]
    B -.失败.-> N[failure_log.py<br/>failures.jsonl]
```

模块职责：

| 模块 | 职责 |
|---|---|
| `gui.py` | tkinter 桌面界面、线程与日志桥接、演示/单次/监听入口 |
| `demo.py` / `main.py` | 命令行演示入口 / 正式入口（监听、单次、重建、刷新双链） |
| `src/appconfig.py` | 桌面配置读写（`%APPDATA%\NoteFlow\config.json`） |
| `src/watcher.py` | 监听目录、文件稳定检测、去重 |
| `src/loader.py` | 图片 / PDF / `.goodnotes` 统一拆成「页」 |
| `src/preprocessor.py` | EXIF 转正、背景除法去阴影、投影法倾斜矫正、CLAHE |
| `src/recognizer.py` | 多模态调用、JSON 提取与容错、结构规整、兜底 |
| `src/offline_samples.py` | 离线示例识别结果（只给合成样例用） |
| `src/markdown_gen.py` | 结构 → Markdown（标题层级、重点、公式、关联概念） |
| `src/mindmap_gen.py` | 标题层级 → Mermaid mindmap，三种写入模式 |
| `src/linker.py` | 跨笔记双链：概念提取、归一、别名、打分、正文注入 |
| `src/organizer.py` | 归档收口、课程推断、索引与总览维护、vault 重建 |
| `src/failure_log.py` | 统一失败留痕 |

关键设计：**识别层不知道 vault 里有什么，渲染层不知道别的笔记**。所有「跨笔记」的事
都收口在 `organizer.archive_note`，所以界面、命令行、离线重建三条入口自动共享同一套逻辑。

---

## 八、环境变量与配置

桌面版的配置优先级：**界面保存的 config.json > 环境变量 / `.env` > 内置默认值**。
命令行模式则完全沿用环境变量（兼容原有用法）。

| 变量 | 默认值 | 说明 |
|---|---|---|
| `NOTEFLOW_API_KEY` | 空 | 多模态模型密钥；为空时只能 `--mock` / `--dry-run` |
| `NOTEFLOW_API_BASE` | 阿里云百炼 compatible-mode | OpenAI 兼容接口地址 |
| `NOTEFLOW_MODEL` | `qwen-vl-max` | 模型名；需支持图片输入的多模态模型 |
| `NOTEFLOW_WATCH_DIR` | `./inbox` | 监听目录（桌面版改用界面里的设置） |
| `NOTEFLOW_OUTPUT_DIR` | `./output` | 输出目录 |
| `NOTEFLOW_TIMEOUT` | `60` | 单次请求超时（秒） |
| `NOTEFLOW_MAX_RETRIES` | `2` | 限流 / 5xx 重试次数（指数退避） |
| `NOTEFLOW_WRITE_RETRIES` | `5` | 原子替换遇 `PermissionError` 后的额外重试次数 |
| `NOTEFLOW_WRITE_RETRY_BASE_DELAY` | `0.05` | 替换重试基础退避秒数（指数增长，上限 0.4 秒） |
| `NOTEFLOW_WRITE_RETRY_MAX_DELAY` | `0.4` | 替换重试最大退避秒数 |
| `NOTEFLOW_WRITE_RETRY_JITTER` | `on` | 替换重试退避是否加入随机抖动 |
| `NOTEFLOW_CLEANUP_PROTECTED_ROOTS` | 空 | 额外清理保护目录，多个路径用 `;`（Windows）或 `:`（Linux）分隔；vault/output 始终保护 |
| `NOTEFLOW_CONCURRENCY` | `2` | 识别并发数（1/2/4），限流时自动降级 |
| `NOTEFLOW_MAX_IMAGE_SIDE` | `1800` | 送模型前图片最长边 |
| `NOTEFLOW_JPEG_QUALITY` | `90` | 预处理输出的 JPEG 质量 |
| `NOTEFLOW_LOG_LEVEL` | `INFO` | 日志级别 |
| `NOTEFLOW_VAULT_DIR` | `<output>/vault` | vault 根目录（可指向已有 vault） |
| `NOTEFLOW_VAULT_LAYOUT` | `{course}` | 目录模板，支持 `{course}` `{subject}` `{document}` |
| `NOTEFLOW_VAULT_ONEDRIVE` | `off` | 设为 `on` 自动探测 OneDrive 并写入 `<OneDrive>/NoteFlow` |
| `NOTEFLOW_MINDMAP_MODE` | `inline` | `inline` 写进笔记 / `file` 独立文件 / `off` 关闭 |
| `NOTEFLOW_MOC` | `on` | 是否生成课程索引与课程总览 |
| `NOTEFLOW_PDF_TEXT_MIN_CHARS` | `40` | 文字层达到多少字才算「可读文本页」 |
| `NOTEFLOW_PDF_IMAGE_COVERAGE` | `0.2` | 页面图片覆盖率超过该值仍走视觉识别 |
| `NOTEFLOW_LINKS` | `on` | 是否启用跨笔记双链 |
| `NOTEFLOW_LINK_MIN_SCORE` | `3` | 链接最低权重，越高越保守 |
| `NOTEFLOW_LINK_MAX_PER_NOTE` | `4` | 单篇最多注入几条链接 |
| `NOTEFLOW_LINK_MIN_NOTES` | `3` | vault 少于该篇数不做跨笔记链接（冷启动保护） |

课程 → 学科的映射表在 [config.py](config.py) 的 `DEFAULT_SUBJECT_KEYWORDS`，
概念别名表在 `DEFAULT_CONCEPT_ALIASES`，都可以直接改。

桌面版配置文件（`%APPDATA%\NoteFlow\config.json`，**不要提交、不会打包**）：

```json
{
  "watch_dir": "...\\inbox",
  "output_dir": "...\\output",
  "vault_dir": "...\\vault",
  "api_base": "https://dashscope.aliyuncs.com/compatible-mode/v1",
  "model": "qwen3-vl-plus",
  "api_key_enc": "（DPAPI 加密后的密文，只在本机当前 Windows 用户下可解密）",
  "api_key_last4": "1234",
  "offline_mode": false
}
```

---

## 九、稳定性与成本

- **单点失败不中断**：单页识别失败、索引刷新失败、导图生成失败都只告警 + 写 `failures.jsonl`，
  后续文件继续处理；笔记落盘永远不会因为索引/导图失败而被阻塞。
- **JSON 契约 + 兜底**：识别要求严格 JSON；解析失败先自动追加一次纠错请求，
  仍失败则退化成「原文 + 待校对」，保证流水线不空转。
- **双链「有目标才成链」**：链接目标必须是 vault 里真实存在的笔记，找不到就保持纯文本，
  因此不会产生悬空链接；同时有三道闸（笔记总数阈值、权重阈值、单篇上限）防噪音。
- **成本可控**：PDF 按页计费，`--max-pages` 可截断；`--rebuild-vault`、`--refresh-links`、
  双链计算、索引与导图全部是**本地计算，0 次模型调用**；`--dry-run` 只跑预处理。

---

## 十、目录结构

```
.
├── gui.py                   # 薄入口：图形界面 / --selftest / --cli
├── demo.py                  # 命令行一键演示
├── main.py                  # 命令行正式入口：监听 / 单次 / 重建 / 刷新双链
├── build.ps1                # 一键打包（onedir + windowed）
├── config.py                # 配置、课程-学科映射、别名与停用词
├── requirements.txt
├── docs/                    # 项目说明、演示、材料与证据
│   ├── demo/index.html      # 单文件离线交互演示（评审 3 步验收入口）
│   ├── materials/           # 截图清单、视频脚本、分镜、对比页、S3/S4 实拍
│   ├── evidence/            # P0/P1、测试、联调日志与报告
│   ├── review/experience-review.md  # 第 7 阶段体验/材料评审
│   ├── 提交清单/submission-checklist.md
│   ├── 交付/NoteFlow-v0.3.0-参赛交付报告.md
│   ├── before-after.html
│   ├── byok-guide.html
│   └── 项目说明.md
├── src/
│   ├── appconfig.py         # 桌面配置（%APPDATA%\NoteFlow\config.json）
│   ├── controller.py        # 任务编排：线程、事件、失败收集、测试连接
│   ├── resources.py         # 开发态 / 打包态资源路径
│   ├── ui/                  # 界面层：只做展示与事件，不碰流水线
│   │   ├── theme.py         # 色板、字体、DPI 缩放、ttk 主题
│   │   ├── widgets.py       # 圆角卡片、按钮、拖入区、进度条、日志、失败项
│   │   ├── settings_dialog.py  # 设置弹窗（含测试连接）
│   │   └── app.py           # 主窗口布局与交互
│   ├── watcher.py           # 文件夹监听
│   ├── loader.py            # 图片 / PDF / .goodnotes 拆页
│   ├── preprocessor.py      # 去阴影、纠偏、增强
│   ├── recognizer.py        # 多模态识别 + 结构规整
│   ├── offline_samples.py   # 离线示例识别结果
│   ├── markdown_gen.py      # Markdown 渲染
│   ├── mindmap_gen.py       # Mermaid 思维导图
│   ├── linker.py            # 跨笔记双链
│   ├── organizer.py         # 归档、索引、总览、重建
│   ├── failure_log.py       # 失败留痕
│   └── onedrive.py          # OneDrive 目录探测与可写校验
└── tests/sample_images/     # 合成样例图（会打进 exe）
```

---

## 十一、素材与隐私

- 对外材料只使用 `tests/sample_images/` 下的**合成样例图**，它们也是 exe 里唯一的示例素材；
- `tests/sample_images/real/`（个人真实笔记）不进提交物、不进安装包（构建脚本只拷贝 `*.png`）；
- `.env`、`config.json`、`%APPDATA%\NoteFlow\config.json` 都不进仓库；
- 代码、文档、打包产物中不出现任何密钥；界面里 Key 默认打码。

### 数据流向（一眼看懂）

- **本机做的**：拆页、去阴影/纠偏、按课程归档、生成 Markdown / 索引 / 思维导图、写失败记录 `output\failures.jsonl`；
- **会上传的**：只在「真实识别模式」下，把**当前页的图片**（或 PDF 该页的文字）发送到**你自己配置的**云端多模态模型接口；
- **不会上传的**：API Key 以外的其他笔记、目录结构、使用记录；密钥只用于请求头鉴权；
- **落在哪**：笔记写到你在界面里选的 vault 目录，预处理图在 `output\preprocessed`、拆页图在 `output\pages`；
- **密钥存哪**：只存 `%APPDATA%\NoteFlow\config.json`，Windows 下用 DPAPI 按当前用户加密保存（换 Windows 账户或换机器无法解密）；也可用环境变量 / `.env`。不进仓库、不打进 exe；
- **离线示例模式**：全程本机，不发起任何网络请求。

---

## 十二、许可证

本项目采用 [MIT License](LICENSE) 开源。

Copyright (c) 2026 XueJunHong

你可以自由使用、修改、分发本项目的代码，包括商业用途，只需保留原始版权声明与许可声明。本软件按「现状」提供，不附带任何明示或暗示的担保。
