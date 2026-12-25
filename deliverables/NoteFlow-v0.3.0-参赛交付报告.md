# NoteFlow v0.3.0 · 参赛交付报告（第 10 阶段「交付」）

- **报告日期**：2026-12-21（Asia/Shanghai）
- **交付分支**：`release/0.3.0`
- **评审基线**：`5621f5230c472c5925426c10c6685252e72043f4`（第 7 阶段体验/材料评审）
- **第 10 阶段提交**：
  - `d4652c3` — `fix(demo): 调整演示页次要文字与主色对比度至 WCAG AA（评审 m1）`
  - 最终交付提交 = `release/0.3.0` HEAD（本报告所在提交；**报告不能内嵌包含自身的提交 SHA**，最终 SHA 与 bundle SHA 记录在共享盘交付回执 `delivery-receipt.txt` 与 `deliverables/SHA256SUMS.txt`）
- **未动基线**：`main` = `87b84c1a5cb99fc42bc89103524aa23f9ff90dff`；未新建 tag/Release；既有 `v0.1.2` tag（`99ac924`）与 `v0.1.0`–`v0.1.2` Release 未动
- **约束遵守**：未推 `main`、未建 tag/Release、未 force、未改历史/提交日期、未删除任何文件；未改产品逻辑（仅文档、README、材料、演示页 CSS 颜色令牌）

> ## ⚠️ 资格层风险：赛前建库，待主办方书面口径
>
> 仓库首次提交 `929460b` 与 v0.1.0 发布均在 **2026-11-15**，赛事开始为 **2026-11-18**。
> 「赛前已有项目的赛期内迭代」是否可参赛，**主办方书面口径未确认**；本阶段只披露、不处理：
> 未修改建库时间/提交日期/历史，未删 11-15 提交，未改 README 赛前/赛期事实表述，未提供任何规避资格审查的操作。
> 事实链与未确认项见 [`docs/v0.3-资格风险披露.md`](../v0.3-资格风险披露.md) 与 [`docs/提交清单/submission-checklist.md`](../提交清单/submission-checklist.md) 第 1 节。
> **材料齐全不等于资格通过**；请用户本人向主办方如实说明并取得书面/客服答复后再决定是否提交。

---

## 1. 交付概览

| 项 | 结果 |
|---|---|
| 分支 / 版本 | `release/0.3.0`；`VERSION=0.3.0`（README、项目说明、manifest、构建脚本一致） |
| 历史完整性 | 评审 bundle（完整历史）：`main` 14 提交、`release/0.3.0` 51 提交、首提交 `929460b`；本阶段追加 2 个提交 |
| 最终 bundle | `/trae/shared/agv2_b3ed7c6e2cfaf8adc256e587754ddb1149f9c64f/noteflow-v030/release-0.3.0-delivery.bundle`（含完整 `main` 与最终 `release/0.3.0`；SHA-256 见交付回执与 `deliverables/SHA256SUMS.txt`） |
| 交付副本 | `deliverables/`（报告、demo HTML、单文件 demo zip、截图清单、视频脚本、对比页、评审报告、提交清单、SHA256SUMS） |
| 体验评审 | **通过（无 blocker）**：0 blocker / 2 major / 4 minor；M1 本阶段已修，M2 待 Windows 实机 |
| 测试 | Linux：**129 passed / 2 skipped / 0 failed**；storage 并发 **10/10**；rebuild **3/2/0/1**；HTML **42/42** |
| 演示入口 | [`docs/demo/index.html`](../demo/index.html)（单文件离线，6 步可点，坏链拒绝 + 四失败态） |
| 材料 | 7 张截图清单 + 178 秒脚本 + 分镜 + 校准；**S3/S4 已实拍，S1/S2/S5/S6/S7 待 Windows 实拍** |
| 提交核对 | [`docs/提交清单/submission-checklist.md`](../提交清单/submission-checklist.md)（SHA-256 `5180ca3f0c754675ecc61c063dc8078b58b31b0cb872e92dbec39e73ed4f88f1`） |
| 推送 | 按约束尝试 1 次，无凭据失败；保留恢复命令（见 §11） |

---

## 2. P0 D1–D6 逐项证据

| ID | 改动文件 | 命令 / 日志 | 结果 |
|---|---|---|---|
| **D1** Windows 原子写 `PermissionError(13)` | `src/storage.py`（`WriteRetryPolicy`、`_replace_with_retry`，仅对 `os.replace` 的 `PermissionError` 额外重试 5 次、0.05–0.4s 指数退避+抖动；耗尽保留原文件并提示关闭占用程序）；`config.py`（`NOTEFLOW_WRITE_RETRIES` 等）；`main.py`/`demo.py`/`src/controller.py`/`src/organizer.py` 应用配置；`tests/test_storage.py` +3 例 | `python -m pytest tests/test_storage.py -q`；`for i in $(seq 1 10); do python -m pytest tests/test_storage.py -q; done`；日志 `docs/evidence/storage-concurrency.log`、`stage5-storage-concurrency.log`、`stage6-storage-concurrency.log` | 单文件 **14 passed**；**10/10 轮全绿**（含 8 线程并发写同一文件）。真实 Windows 文件占用待实机验收 |
| **D2** `pages[].confidence` 假字段 | `src/contracts.py`（`CONFIDENCE_UNSUPPORTED="unsupported"`，新记录默认 `unsupported`，历史数值/null 保留）；`main.py`/`demo.py`（mock 不再写 `0.5`，`model=offline-sample`）；`src/report.py`（只统计历史真实数值，排除历史 mock `0.5`）；`src/ui/review_view.py`（显示「不支持/暂无数据」）；`tests/test_v03_p0.py` | `python demo.py --mock --clean --out <tmp>` + 清单断言；日志 `docs/evidence/demo-mock-linux.log`、`manifest-confidence-linux.log` | 退出 0，2/2 页成功；两份 manifest：`app_version=0.3.0`、`recognition_mode=mock`、`model=offline-sample`、`pages[].confidence=unsupported` |
| **D3** `--rebuild-vault` 空目录 `0/0` | `src/organizer.py`（`RebuildResult`：区分空输入/全失败/部分成功）；`main.py`（中文提示与退出码）；`tests/test_v03_p0.py` | 四态 CLI 实跑；日志 `docs/evidence/rebuild-vault-linux.log`、`stage6-rebuild-vault.log` | 空目录 **3**（「未找到可重建的笔记」）/ 目录不存在 **2** / 正常 2 篇 **0**（2/2）/ 全失败 **1**（0/2，`failures.jsonl` 留痕）→ **3 / 2 / 0 / 1** |
| **D4** 无 CI | `.github/workflows/ci.yml`（`windows-latest` + `ubuntu-latest`，Python 3.12；`pytest`、`demo.py --mock`、`gui.py --selftest`、Tk 窗口冒烟：Windows 直跑 / Ubuntu `xvfb-run`） | `actionlint 1.7.12`（0 问题）、PyYAML 解析通过；Ubuntu 步骤本机复刻日志 `docs/evidence/stage6-ci-ubuntu-replica.log` | YAML 校验通过、Ubuntu 步骤复刻通过（129 passed / demo 退出 0 / selftest 退出 0）；**GitHub Actions 尚未实际运行**（无推送凭据），待推送后确认双平台绿色 |
| **D5** 个人路径硬编码 | `src/appconfig.py`（删 `PREFERRED_WORKSPACE`，默认 `~/Documents/NoteFlow`，保留 `NOTEFLOW_WORKSPACE`）；`src/cleanup.py`（删个人拒绝根）；`config.py`（`NOTEFLOW_CLEANUP_PROTECTED_ROOTS`）；`assets/icon/make_icon.py`（`NOTEFLOW_DEPLOY_ICON_DIR`） | `git grep` 个人字面量；日志 `docs/evidence/stage6-version-privacy.log` | 当前树无个人工作区/清理路径字面量；默认路径与环境变量覆盖有测试 |
| **D6** 误提交 bundle | `.gitignore` 新增 `artifacts/`、`*.bundle`（并保留 `!docs/evidence/*.log` 例外）；未重写任何历史 | `git ls-files \| grep -i bundle`；`git check-ignore -v artifacts/release.bundle test.bundle`；`docs/evidence/stage6-version-privacy.log` | 跟踪 bundle 数 **0**；忽略规则命中；历史未改 |

> 补充回归修复（阶段 5/6）：`bfe4e31` 临时文件固定短前缀 `.nf-` 修复超长目标名 `Errno 36`；`b0851ef` 文件名限长同时按 UTF-16 码元与 UTF-8 字节（`MAX_FILENAME_BYTES=240`）修复 POSIX 超长中文标题；`de4691e` 新增 8 例回归。

---

## 3. 交互演示（HTML）

- **路径**：仓库 [`docs/demo/index.html`](../demo/index.html)（单文件内联 CSS/JS，无外链、无 Key、断网可开，`file://` 直接打开）。
- **大小 / SHA-256**：139,460 字节；当前交付版 `74f926efbd06a77f9d8a58f78696dbf47bf23428742e999f4861fe113c13cb44`
  （阶段 7 评审基线为 `0b9081fccc6ed8423f5a1aa703e8e7edc817fb2dc736009c5c1fc811d48f6ae3`；本阶段按评审 m1 仅调整两处颜色令牌，结构/文案/交互未变）。
- **交付 zip**：`NoteFlow-v0.3.0-demo.zip`（67,337 字节，仅含单文件 `index.html`，SHA-256 `ec23a2d14d0a890387c80cfd45cb8b1ec6fcb3ca6bf559c6210a71ef8be73b56`）。
- **数据来源**：`python demo.py --mock --clean` 的真实离线产物（2 篇：`Biology - Photosynthesis`、`Calculus - Limits`），页面常驻「演示数据，来自本地离线运行」。
- **6 步**：导入示例 → 处理中（45 行真实日志重放 + 进度条）→ 结构化 Markdown（可切源码/切第 2 篇）→ 课程索引（2 篇笔记 + 课程总览）→ 双链（悬空链接 0 条 + 冷启动阈值说明）→ 复习卡（6 张可翻转）。
- **坏链拒绝**：4 个预设拒绝（端点不存在 / 大小写不匹配 / 路径越界 / 端点无意义）+ 1 个正确端点对照 + 自定义端点；点击到出结果 26–44ms（<1s），中文原因，不新增死链。
- **四失败态**：无 Key / 断网 / 扫描件模糊 / 超大文件，各含中文原因、下一步出口、「不丢已完成页」与真实退出码证据。
- **验证结果**：`CHROMIUM_PATH=/opt/google/chrome/chrome python docs/demo/verify_demo_page.py` → **42/42 PASS，0 失败**（静态 7 + 浏览器 35）；控制台 0 条、pageerror 0 条、非 `file://` 请求 0 个；本阶段 m1 修复后复跑仍 42/42。

---

## 4. 截图与 3 分钟脚本

- **7 张截图 ↔ 7 个场景**（[`docs/materials/screenshot-list.md`](../materials/screenshot-list.md)）：

| 截图 | 时间码（抓帧） | 场景 | 状态 |
|---|---|---|---|
| S1 结构化笔记 + 关联概念 + 导图 | 00:20–00:28（00:24） | SC1 | 🔴 待 Windows 实机补拍 |
| S2 跨笔记双链 + 反向链接 | 00:36–00:50（00:43） | SC2 | 🔴 待 Windows 实机补拍 |
| S3 Before/After | 00:56–01:10（01:02） | SC3 | 🟢 Linux 实拍（1920×3788，SHA-256 `a04ca5ccc3845ff182fe17c8d5a006c75bcd2489618d8cfe1a311a0b3ae4f4c0`） |
| S4 结构化 vs 纯转写 | 01:10–01:38（01:18） | SC4 | 🟢 Linux 实拍（1920×2295，SHA-256 `4dbe0e7134ca98b4e1ce2d9c1cc88bc66f6f7d330b0ba281b6ff109a15b5bb8d`） |
| S5 离线演示完成态 | 01:38–01:48（01:45） | SC5 | 🔴 待 Windows 实机补拍 |
| S6 失败留痕 | 02:04–02:14（02:09） | SC6 | 🔴 待 Windows 实机补拍 |
| S7 设置与隐私 | 02:28–02:38（02:33） | SC7 | 🔴 待 Windows 实机补拍 |

- **脚本**：[`docs/materials/video-script-3min.md`](../materials/video-script-3min.md)，片长 **178 秒（2 分 58 秒 ≤180s）**，7 场景时长 28+22+20+28+24+26+30=178s；前 30 秒完成「照片 → 结构化 → 双链」；静音可懂（32 条字幕点）；逐镜表 [`storyboard.md`](../materials/storyboard.md)；产物校准 [`before-after-calibration.md`](../materials/before-after-calibration.md)。
- **S3/S4 真实性**：均为 Chromium 对仓库真实 HTML（`docs/before-after.html`、`docs/materials/structured-vs-transcript.html`）的整页无头渲染，已标注「浏览器 HTML 渲染图，非 NoteFlow GUI」；无外链、无本地路径、无真实笔记、无空态。
- **S1/S2/S5/S6/S7**：Linux 无 tkinter/Obsidian，如实标注「待 Windows 实机补拍/验收」，**未用示意图/AI 图/终端截图冒充 GUI**；拍摄 SOP 见 `screenshot-list.md` 第 2 节。
- **成片**：尚未录制（需 Windows 实机按分镜录制 178 秒），已列入 §7 用户自办清单。

---

## 5. 测试与并发数字

| 项 | 数字 | 来源 |
|---|---|---|
| 全量测试（Linux，Python 3.13.5） | **129 passed, 2 skipped, 0 failed**（2 skipped 为既有 Windows 专用清理用例） | 本阶段复跑 `python -m pytest -q` → 2.53s；`docs/evidence/stage6-pytest.log` |
| 测试增长链 | 92（基线）→ 106（P0）→ 121（阶段 5）→ **129**（阶段 6），只增不减 | `p0-fix-report.md`、`stage5-pytest.log`、`stage6-pytest.log` |
| storage 并发 | **10/10** 轮全绿，每轮 14 passed（8 线程并发写同一文件） | `docs/evidence/stage6-storage-concurrency.log` |
| `--rebuild-vault` 四态 | 空目录 **3** / 不存在 **2** / 正常 **0**（2/2）/ 全失败 **1**（0/2） | `docs/evidence/stage6-rebuild-vault.log` |
| HTML 验证 | **42/42 PASS**（m1 修复后复跑） | `docs/demo/verify_demo_page.py`；`docs/evidence/stage6-html-check.log` |
| `demo.py --mock --clean` | 退出 0，2 成功 0 失败 | `docs/evidence/stage6-demo-mock.log` |
| `gui.py --selftest` | 退出 0，`ok: true`（逻辑自检，非真实窗口） | `docs/evidence/gui-selftest-linux.log` |
| `--refresh-links` | 第一次 2/2 有变化、第二次 0/2，摘要逐字节一致（幂等） | `docs/evidence/stage6-refresh-links.log` |

> 证据日志完整索引见 [`docs/项目说明.md`](../项目说明.md) §四；所有数字均为 Linux 容器结果，Windows 实机待验收。

---

## 6. 体验评审结论与问题闭环

**第 7 阶段评审结论**（[`docs/review/experience-review.md`](../review/experience-review.md)）：**通过，0 blocker / 2 major / 4 minor**；无需回退任何阶段。

| 编号 | 内容 | 第 10 阶段处理 |
|---|---|---|
| **M1** | `docs/demo/index.html` 未在 README/项目说明露出 | **已修**：README 首屏新增「评审 3 步验收」，§一 链接演示页；`docs/项目说明.md` §一/§五 链接演示页；演示入口单一可寻 |
| **M2** | S1/S2/S5/S6/S7 五张截图 + 3 分钟成片待 Windows | **保留待办**：材料如实标注待补拍，未伪造；见 §7 用户自办清单第 1、2 项 |
| **m1** | `--muted`/accent 链接对比度低于 AA | **已修**：`--muted #8A8172→#6E685B`（bg 5.0:1 / card 5.44:1）、`--accent #2E6AFB→#1F55E0`（bg 5.53:1 / card 6.02:1，白字 6.12:1）、hover `#1846BD`（白字 7.93:1）；未动结构，verify **42/42**；`page_template.html` 同步；演示页 SHA 由 `0b9081fc…6ae3` 变为 `74f926ef…cb44` |
| **m2** | 跟踪树含 stray `.attachments` 附件 | **未删**：删除类操作须先征得用户同意，保持现状并列为 minor 遗留 |
| **m3** | HTML 演示页未显式演示空态 | **保留遗留**：空态由 GUI `EmptyState` 承担，本阶段未改演示页结构 |
| **m4** | S4 标题一字差 | **已核对并更正**：实际 HTML 第 139 行与 S4 截图标题均为「不是把手写变成文字墙，而是变成结构」，`screenshot-list.md`/`storyboard.md` 引文已与页面一致；差异系评审引文漏一「而」字，已在评审文档 m4 追加核对补记（不改评审结论） |

---

## 7. 「用户自办清单」（执行方不能代办；以下状态均为**未完成 / 待用户执行**）

> 每项给出步骤、所需材料、验收标准与预计耗时；执行方未替用户勾选完成，也未编造 Session ID、视频链接、个人信息或官方答复。

### U1. 视频录制与上传（如官方指定 B站/抖音则按官方口径；未指定则待确认平台）

- **状态**：未完成（成片未录制；平台未确认；未上传）
- **步骤**：
  1. 核对官方规则中的视频时长范围（1–5 分钟）、发布平台、标题/简介与提交方式；
  2. 在 Windows 实机按 `docs/materials/screenshot-list.md` SOP 准备 `D:\NoteFlowDemo\` 与演示数据；
  3. 按 `docs/materials/storyboard.md` 录制 7 个场景（178 秒，前 30 秒完成全链路），S3/S4 可用已交付 Linux 实拍 PNG，S1/S2/S5/S6/S7 必须 Windows 实拍；
  4. 剪辑烧录字幕（32 条字幕点）、打码任何本地路径/用户名、检查无真实笔记/Key；
  5. 由用户本人账号上传到官方指定平台（如官方指定 B站/抖音则按官方口径；未指定则先向主办方确认），保存公开 URL。
- **所需材料**：`video-script-3min.md`、`storyboard.md`、`screenshot-list.md`、`before-after-calibration.md`、S3/S4 PNG、Windows 实机与 `NoteFlow.exe`（或源码运行）、Obsidian、演示目录与合成样例。
- **验收标准**：成片 ≤180 秒（目标 178 秒）且 ≥官方下限；画面与 v0.3.0 实际界面一致；静音可懂；无真实笔记/Key/用户名路径/第三方侧栏；S1/S2/S5/S6/S7 与清单逐项对应；公开 URL 可匿名访问并回填提交清单 §3.3。
- **预计耗时**：约 3–4 小时（环境准备 20 分钟 + 录制/补拍 1.5 小时 + 剪辑 1 小时 + 上传与回填 0.5 小时）。

### U2. Windows 换机 / 真机验收

- **状态**：未完成（Linux 容器无 tkinter/DPAPI，未在 Windows 实机运行）
- **步骤**：
  1. 在 Windows 10/11 实机取 `release/0.3.0`（clone 或从 `release-0.3.0-delivery.bundle` 恢复），确认 `VERSION=0.3.0`；
  2. 建 venv、`pip install -r requirements.txt pytest`，运行 `python -m pytest -q`、`python demo.py --mock --clean`、`python gui.py --selftest`；
  3. `.\build.ps1 -SkipInstall` 打包，核对 `dist\NoteFlow\VERSION.txt=0.3.0`，记录 zip 体积与 SHA-256 并回填 README；
  4. 按 `docs/项目说明.md` §5.3 走离线演示 3 步；核对徽标三态、30 秒横幅、返回笔记库、拖拽、Obsidian 唤起、1024/1180 布局、Key 掩码与 DPAPI 加密、真实文件占用下 D1 重试；
  5. 按 `docs/evidence/windows-validation-pending.md` 补录 Windows 日志与截图。
- **所需材料**：Windows 10/11 x64 实机、Python 3.12/3.13、仓库/交付 bundle、Obsidian、`tests/sample_images/` 合成样例、PowerShell。
- **验收标准**：Windows 上 `pytest` 0 failed（2 个 Windows 专用用例通过）、`demo.py --mock` 与 `gui.py --selftest` 退出 0；GUI 四态与三态徽标真实渲染正确；DPAPI 加解密可复现；`build.ps1` 产出 zip 且 `VERSION.txt=0.3.0`；README 体积/SHA-256 已回填（不再写「待 Windows 打包后填入」）。
- **预计耗时**：约 2–3 小时（含依赖安装与打包；首次打包视网络 20–40 分钟）。

### U3. Session ID 导出（≥3 个真实开发会话）

- **状态**：未完成（需用户从 TRAE 导出真实会话；不得编造）
- **步骤**：
  1. 在 TRAE 会话列表筛选至少 3 个真实开发会话（建议覆盖：P0 修复、交互演示页、测试/联调与材料）；
  2. 记录每个会话的 Session ID、日期/阶段、完成的工作内容与凭证（导出文件或截图）；
  3. 填入 `docs/提交清单/submission-checklist.md` §3.4 表格，并按官方要求提交（链接/截图/字段位置先核实）。
- **所需材料**：TRAE 客户端/账号、可导出的真实会话记录、提交清单 §3.4。
- **验收标准**：≥3 个真实、可核对的 Session ID；每个都有对应工作说明与凭证；与开发内容一致、无编造；已按官方要求位置提交。
- **预计耗时**：约 30–45 分钟。

### U4. 学校 / 专业 / 年级信息（及赛道标签确认）

- **状态**：未完成（需用户本人提供；执行方不代填、不编造）
- **步骤**：
  1. 确认学校、专业、年级的准确写法（与学籍/报名信息一致）；
  2. 确认赛道标签的官方名称（本次拟按「学习科研」准备，以官方选项为准）；
  3. 将三项信息写入社区帖子四段模板与报名/提交表单，保持三处一致。
- **所需材料**：用户本人学籍/报名信息、官方赛道分类说明、提交清单 §3.1/§3.3。
- **验收标准**：学校/专业/年级齐全且与报名、帖子、表单一致；赛道标签为官方正式名称；不含其他隐私信息。
- **预计耗时**：约 15–20 分钟。

### U5. 主办方资格书面确认（赛前建库 / 赛期内迭代）

- **状态**：未完成（**主办方口径未确认**；当前只披露，不处理）
- **步骤**：
  1. 通过官方咨询渠道，如实说明 NoteFlow 于 2026-11-15 建库并发布 v0.1.0、赛事 11-18 开始、赛期内继续迭代至 v0.3.0；
  2. 询问「赛前已有项目的赛期内迭代」是否可参赛，以及需要披露的粒度；
  3. 保存答复原文/工单号/截图，填入 `docs/提交清单/submission-checklist.md` §1.1 与 §7.1；
  4. 若答复要求「赛期内从 0 到 1」，由用户决定停止投入/转下一届；不得修改历史或伪造时间。
- **所需材料**：官方咨询入口与规则原文、仓库历史事实（`docs/v0.3-资格风险披露.md` §二）、截图/工单保存位置。
- **验收标准**：取得明确书面/客服口径并留档；提交清单 §1.1 表格填写完整；未出现「未确认却写成已通过」；未改动任何历史/日期。
- **预计耗时**：约 30–60 分钟（取决于主办方回复时效，可能需 1–2 天等待）。

### U6. 最终提交（含报名、社区帖子、回执）

- **状态**：未完成（需用户本人核对并点击提交；未保存回执）
- **步骤**：
  1. 核对官方最新规则、截止时刻（文档口径为 **2026-12-25**，具体时刻与时区以官方为准）与「三选一」交付形态；
  2. 选择交付形态：推荐「交互式 HTML Zip」提交 `NoteFlow-v0.3.0-demo.zip`（并填 SHA-256 `ec23a2d1…3b56`）；如选公开链接需另行部署并匿名验证；
  3. 按官方四段模板发布社区帖子（含学校/专业/年级、赛道标签、作品价值/机制/体验方式/有效链接），保存帖子 URL；
  4. 填报名/提交表单（交付物、视频 URL、Session 清单、SHA-256 等），逐项完成 `submission-checklist.md` §7.2 十项确认；
  5. 本人点击提交，保存成功页面/邮件/工单回执，提交后在未登录环境复开全部链接。
- **所需材料**：官方规则与入口、`submission-checklist.md`、交付报告、`deliverables/`（demo zip/报告/材料）、视频 URL、Session 清单、学校/专业/年级、资格答复凭证。
- **验收标准**：官方必填项完整；交付物可打开且 SHA-256 与 README/表单一致；视频/帖子/仓库链接可匿名访问；无 Key/隐私/真实笔记泄露；已保存提交回执；提交清单状态可据实标记为「已提交」。
- **预计耗时**：约 1–2 小时（含发帖、填表、复核；不含等待官方回复）。

---

## 8. 参赛材料核对（引用提交清单）

依据 [`docs/提交清单/submission-checklist.md`](../提交清单/submission-checklist.md)（SHA-256 `5180ca3f0c754675ecc61c063dc8078b58b31b0cb872e92dbec39e73ed4f88f1`，与共享盘原件一致）：

- **初赛截止**：**2026-12-25**（清单按 12-21 至 12-24 四个执行日 + 12-25 内部提交缓冲日倒排；**具体截止时刻/时区待官方确认**）。
- **评分权重**：初赛 **应用价值 30 / 创新 30 / 技术实现 20 / 交互审美 20**（合计 100；文档注明「按你提供」，提交前需对照官方原文；决赛「展示与表达」10 分不属上述四项）。
- **Session ID**：**≥3 个真实开发会话**，注明各自完成的工作，由用户从 TRAE 导出，不得编造。
- **交付形态**：三选一；文档只确认「公开链接或交互式 HTML Zip」两项，第三项待官方确认；本次已准备单文件交互 HTML Zip（`NoteFlow-v0.3.0-demo.zip`，仅含 `index.html`）。
- **关键截图**：官方转述为 **≥3 张**；内部目标 7 张（当前 S3/S4 已实拍，5 张待 Windows 实拍）。
- **视频**：官方转述 **1–5 分钟**；内部脚本 178 秒（3 分钟），待 Windows 录制与本人上传。
- **社区帖子**：转述为四段、含学校专业年级、赛道标签；官方四段模板待用户从官方渠道确认。
- **待官方确认项**（不得猜测）：官方规则原文与版本、报名/提交/社区入口、截止时刻、三选一完整选项、视频平台要求、四段模板正式段名。
- **清单状态**：仍为「待逐项核验、填写证据」，**不代表已提交或已通过资格审查**；所有「待用户填写/确认」项保持原样。

---

## 9. 交付物、路径与 SHA-256

### 9.1 共享盘交付物

| 文件 | 绝对路径 | SHA-256 |
|---|---|---|
| 最终交付 bundle（完整 `main` + 最终 `release/0.3.0`） | `/trae/shared/agv2_b3ed7c6e2cfaf8adc256e587754ddb1149f9c64f/noteflow-v030/release-0.3.0-delivery.bundle` | 见交付回执 `delivery-receipt.txt` 与 `deliverables/SHA256SUMS.txt`（bundle 无法内嵌自身哈希） |
| 交付回执 | `/trae/shared/agv2_b3ed7c6e2cfaf8adc256e587754ddb1149f9c64f/noteflow-v030/delivery-receipt.txt` | 见回执文件 |

### 9.2 工作区 `deliverables/`（可直接交付副本，绝对路径前缀 `/workspace/NoteFlow-2ft7mend/deliverables/`）

| 交付副本 | 说明 | SHA-256 |
|---|---|---|
| `NoteFlow-v0.3.0-参赛交付报告.md` | 本报告副本 | 见 `deliverables/SHA256SUMS.txt` |
| `demo-index.html` | `docs/demo/index.html` 副本（单文件交互演示） | `74f926efbd06a77f9d8a58f78696dbf47bf23428742e999f4861fe113c13cb44` |
| `NoteFlow-v0.3.0-demo.zip` | 仅含单文件 `index.html`（67,337 字节） | `ec23a2d14d0a890387c80cfd45cb8b1ec6fcb3ca6bf559c6210a71ef8be73b56` |
| `screenshot-list.md` | 截图清单副本 | 见 `deliverables/SHA256SUMS.txt` |
| `video-script-3min.md` | 178 秒视频脚本副本 | 见 `deliverables/SHA256SUMS.txt` |
| `structured-vs-transcript.html` | 结构化 vs 转写对比页副本 | `751dfedcbad7c35402c09b2e99afd00e996e2dbef49152db5cde85515fb271a3` |
| `experience-review.md` | 体验/材料评审报告副本（含 m4 核对补记） | 见 `deliverables/SHA256SUMS.txt` |
| `submission-checklist.md` | 提交清单副本（原件 SHA `5180ca3f…88f1`） | `5180ca3f0c754675ecc61c063dc8078b58b31b0cb872e92dbec39e73ed4f88f1` |
| `SHA256SUMS.txt` | 上述全部副本 + 最终 commit + 最终 bundle 的实际 SHA-256 | 见文件自身（外部回执同步记录） |

### 9.3 仓库内关键文件

| 文件 | 路径 | SHA-256 |
|---|---|---|
| 交互演示页 | [`docs/demo/index.html`](../demo/index.html) | `74f926efbd06a77f9d8a58f78696dbf47bf23428742e999f4861fe113c13cb44` |
| 结构化对比页 | [`docs/materials/structured-vs-transcript.html`](../materials/structured-vs-transcript.html) | `751dfedcbad7c35402c09b2e99afd00e996e2dbef49152db5cde85515fb271a3` |
| S3 实拍 | `docs/materials/screenshots/S3-before-after.png` | `a04ca5ccc3845ff182fe17c8d5a006c75bcd2489618d8cfe1a311a0b3ae4f4c0` |
| S4 实拍 | `docs/materials/screenshots/S4-structured-vs-transcript.png` | `4dbe0e7134ca98b4e1ce2d9c1cc88bc66f6f7d330b0ba281b6ff109a15b5bb8d` |
| 截图清单 | [`docs/materials/screenshot-list.md`](../materials/screenshot-list.md) | `725049dd79ac80c26b6b22a8d13f2bd900823a5359b98e481c587c1ed32ff8f5` |
| 视频脚本 | [`docs/materials/video-script-3min.md`](../materials/video-script-3min.md) | `7f6f86cc0f47301ead5286bacfc0a7c519514b5858df82b28c91e73955801273` |
| 提交清单 | [`docs/提交清单/submission-checklist.md`](../提交清单/submission-checklist.md) | `5180ca3f0c754675ecc61c063dc8078b58b31b0cb872e92dbec39e73ed4f88f1` |
| 项目说明 | [`docs/项目说明.md`](../项目说明.md) | 见 `deliverables/SHA256SUMS.txt` |
| Windows 安装包 | 尚未构建 | **待 Windows 打包后填入**（体积与 SHA-256 均不得编造） |

---

## 10. 剩余风险与未验证项

1. **Windows 实机未验证**：GUI/Tk 四态渲染与布局（1024/1180）、徽标三态、30 秒横幅、返回笔记库、拖拽（windnd）、Obsidian 唤起、DPAPI、长路径 `\\?\`、`msvcrt`、注册表、真实文件占用下的 `PermissionError(13)` 退避、PowerShell 脚本与 PyInstaller 打包。
2. **Windows 安装包未构建**：体积与 SHA-256 尚未产生，README 与提交清单均标「待 Windows 打包后填入」。
3. **真实多模态模型未验证**：全程 mock/离线，未使用 API Key、未产生费用；真实识别 6–35 秒/页为历史实测，本轮未复测。
4. **GitHub Actions 未实跑**：CI YAML 仅本地 actionlint/PyYAML 与 Ubuntu 步骤复刻通过，Windows/Ubuntu 双 job 真实运行待推送后确认。
5. **浏览器覆盖有限**：演示页仅在 headless Chromium 验证；Firefox / Safari / Edge / 移动端未逐一验证。
6. **材料未闭环（M2）**：S1/S2/S5/S6/S7 五张截图与 3 分钟成片待 Windows 实机；S3/S4 为浏览器 HTML 渲染，非 GUI。
7. **资格层风险**：赛前建库、主办方书面口径未确认；不影响本轮代码与材料真实性，但可能构成初筛资格闸门。
8. **遗留 minor**：m2 `.attachments` stray 附件未删除（需用户同意）；m3 HTML 演示页未演示空态。
9. **行为边界**：已配置 Key 但切离线示例处理自有文件时仍写配置 vault（界面已标注非真实识别）；是否彻底禁止待用户确认。
10. **发布策略未定**：未创建 v0.3.0 tag/Release；是否发布及如何发布由用户按最终策略决定（不推 main、不 force）。
11. **v0.2.1 体验遗留**：P2-1 笔记库计数含索引/总览、P2-3 版本号对比度、P2-4 费用估算不刷新、P2-5 复盘页无加载态、P3-a–e；本阶段未改产品逻辑。

---

## 11. 推送与恢复命令

- **推送尝试**：按约束仅尝试 1 次（无凭据，退出 128，未重试、未使用 token、未推 main）：
  ```bash
  GIT_TERMINAL_PROMPT=0 git push origin release/0.3.0
  # fatal: could not read Username for 'https://github.com': terminal prompts disabled
  ```
- **有凭据后推送**（先确认远端 `release/0.3.0` 未前进；不 force、不推 main、不建 tag/Release）：
  ```bash
  git clone --branch release/0.3.0 /trae/shared/agv2_b3ed7c6e2cfaf8adc256e587754ddb1149f9c64f/noteflow-v030/release-0.3.0-delivery.bundle NoteFlow-delivery
  cd NoteFlow-delivery
  git remote set-url origin https://github.com/XueJunHong-X/NoteFlow.git
  git push origin release/0.3.0
  ```
- 推送后在 GitHub Actions 确认双平台 job 结果，并把 CI URL/结果回填 `docs/evidence/windows-validation-pending.md` 与提交清单。

---

*本报告为第 10 阶段「交付」产物：只做文档、README、材料整理与最终 bundle，未改产品逻辑；所有未完成事项如实标注，未伪造 SHA、截图、测试、Session ID 或官方链接。*
