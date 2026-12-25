# NoteFlow v0.3.0 · 体验/材料评审（第 7 阶段）

- **评审基线**：`release/0.3.0` @ `032d74e774832f12fee61881734e4f10dea2d140`（第 6 阶段最终联调提交，提交时间 `2026-12-21 02:14:15 +0800`）
- **bundle 校验**：`release-0.3.0-final.bundle` SHA-256 `1c5cce65ce49cf86402bd22148b0b54546de08ba98c0dc493eb17c93db75e36d`（与任务给定值一致）；`git bundle verify` 记录完整历史，含 `refs/heads/main` 与 `refs/heads/release/0.3.0` 两个引用
- **评审人**：体验评估专家（云端 AgentTeam 第 7 阶段）
- **评审日期**：2026-12-21（Asia/Shanghai）
- **独立复跑环境**：Python 3.13.5 + 全新 venv（`requirements.txt` + pytest + playwright + pyyaml），playwright Chromium 1228 无头，`file://` + `offline=True` 打开
- **约束遵守**：只新增本评审文档，未改任何产品代码、未推 main、未建 tag/Release、未 force、未改历史

---

## 0. 结论先行

| 项 | 判定 |
|---|---|
| **总体** | **通过（无 blocker）**。产品代码与材料真实性经独立复跑一致；遗留问题全部在材料/文档层（截图与成片待 Windows 实机、演示入口未在 README 露出），不影响代码正确性，交后续文档阶段与 Windows 实机阶段收尾。 |
| blocker | 0 |
| major | 2 |
| minor | 4 |
| 是否需回退某阶段 | 否。未发现需回退到既有阶段（P0/P1 代码修复、测试、演示页均独立复核通过）。 |

---

## 1. 评审项结论表

### 1.1 评审项 1 — 27 类 P0/P1 覆盖

| 项 | 结论 | 证据（独立复核） | 等级 |
|---|---|---|---|
| P0-1 单文件交互 HTML 主入口 | **通过** | `docs/demo/index.html`（139,460 字节，单文件内联 CSS/JS）。`verify_demo_page.py` 独立复跑 42/42 PASS：6 步全可点、`file://`+断网打开、控制台 0 条、pageerror 0 条、非 `file://` 请求 0 个、无外链、无 Key。数据来自 `demo.py --mock --clean` 真实产物，页面常驻「演示数据，来自本地离线运行」。 | — |
| P0-2 重拍 7 张截图并对齐脚本 | **部分通过** | 清单 `docs/materials/screenshot-list.md` + 脚本 `video-script-3min.md` + 分镜 `storyboard.md` 三者时间轴完全对齐（7 场景 ↔ 7 截图，178s 无重叠/空档）。但 `screenshots/` 实际仅交付 **S3、S4** 两张（Linux 实拍），S1/S2/S5/S6/S7 五张**待 Windows 实机补拍**（已如实标注）。 | **major（M2）** |
| P0-3 3 分钟录屏 | **部分通过** | 脚本（178s，前 30s 走完整链路）+ 逐镜分镜表齐备，静音可懂规范（32 条字幕点）满足；但**成片未交付**（需 Windows 实机录制，Linux 无 tkinter/Obsidian）。 | **major（M2）** |
| P1-1 坏链拒绝可见机制 | **通过** | 演示页 4 预设拒绝（端点不存在/大小写不匹配/路径越界/端点无意义）+ 1 对照接受 + 自定义端点；独立复跑 29–43ms 内出结果、含中文原因、不造死链。后端 `linker.build_plan`/`markdown_gen` 端点过滤真实存在，演练后 vault 悬空链接 0。 | — |
| P1-3 失败态演示（四种） | **通过** | 演示页 4 失败态卡片（无 Key/断网/扫描件模糊/超大文件），各含中文原因+出口+不丢已完成页；后端 `controller.friendly_error` + `failure_log` 真实映射。独立复跑 4 卡齐全。 | — |
| P2-1 交付手册化 | **部分通过** | README 有包结构（§十）、SHA-256（§二 历史版本）、体积解释（§四 209.6MB）；「评审 3 步验收」在 `docs/项目说明.md` §五（不在 README 内）；v0.3.0 包 SHA-256 未回填（尚未构建，README 已如实标注「待打包回填」）。 | **major（M1）+ minor（m4）** |
| P2-3 结构化≠转写对比图 | **通过** | `docs/materials/structured-vs-transcript.html`（单文件、0 外链、无本地路径）+ 实拍 `S4-structured-vs-transcript.png`（1920×2295，真实 Chromium 渲染）。左纯转写示意（页面标注「仓库不产出此文件」）、右真实产物逐字来自 mock 产物。 | — |
| P1-2 效果对比（3 位同学×5 份真实笔记） | **不在本轮范围** | — | — |
| P2-2 首屏视觉令牌 | **不在本轮范围** | 视觉令牌（暖纸底/深蓝主色/衬线标题/等宽数字）已在 `src/ui/theme.py` 落地，但未列入本轮评审清单，仅作旁证。 | — |

### 1.2 评审项 2 — UI 四态（空/加载/错误/极限）

| 态 | GUI（代码/文案） | HTML 演示页 | 结论 |
|---|---|---|---|
| 空态 | `src/ui/widgets.py:1050 EmptyState`（「还没有内容」+ 下一步动作，不空白）；`app.py` 「收件箱还是空的」「笔记库还是空的」 | 未显式演示（演示页固定 2 篇，空态属 GUI 运行时概念） | **通过（GUI 代码层）**；HTML 空态缺失记 minor（m3） |
| 加载态 | `widgets.py:1097 LoadingState`（「正在加载…」+ 细进度条）；`app.py` 进度/阶段行 | 第 2 步「处理中」真实重放 45 行日志 + 进度条 | **通过** |
| 错误态 | `widgets.py:1112 ErrorState`（红色提示 + 「重试」出口，超长报错折叠进 ExtremeText） | 4 失败态卡片，各含中文原因 + 下一步出口 | **通过** |
| 极限态 | `widgets.py:1006 ExtremeText`（超长错误/路径只读+滚动，不撑破布局）；超大文件/限流降级路径 | 超大文件失败卡 + 「降级」说明（不丢已完成页） | **通过** |

- **中文可读**：四态文案均为中文，错误中文原因、出口动作明确（重试/返回）。
- **错误有出口**：`ErrorState` 提供「重试」按钮；演示页每失败态给「下一步（出口）」。
- **极限态降级不中断**：`ExtremeText` 滚动收纳超长文本；单点失败只留痕不中断（`failure_log`）。
- **对比度（浏览器实测）**：正文 14.21:1、按钮白字/主色 4.59:1、警示 warn 4.81:1 / danger 5.61:1 / success 4.66:1 —— **正文/按钮/警示三类均 ≥ 4.5:1（AA）**。次要文字 `--muted` 3.47:1、accent 链接 4.15:1 低于正常文本 AA，记 minor（m1）。
- **GUI 渲染**：Linux 无 tkinter，四态**仅代码/文案静态核对通过**，控件实际渲染与布局**待 Windows 实机验收**。

### 1.3 评审项 3 — 演示页实测

独立复跑（未复用阶段 3 结论）：`CHROMIUM_PATH=<playwright chromium> python docs/demo/verify_demo_page.py` → **42/42 PASS，0 失败**。

| 子项 | 结果 |
|---|---|
| 6 步可走（导入示例/处理中/结构化 Markdown/课程索引/双链/复习卡） | PASS（逐一点击，每步标题/内容断言通过，第 6 步 6 张卡可翻转） |
| 坏链拒绝（端点不存在/大小写不匹配/路径越界/无意义） | PASS（4 拒 1 接受，29–43ms 出结果，中文原因，不造死链） |
| 四失败态 | PASS（4 卡齐全，各含中文原因/出口/不丢已完成页） |
| 断网 `file://` | PASS（`offline=True`，仅 1 个请求=页面文档自身） |
| 无 Key | PASS（静态扫描 0 处密钥片段） |
| 无外链 | PASS（静态 src/href 仅 1 处 `data:,`，JS 无 fetch/XHR/WebSocket） |
| 控制台 0 报错 | PASS（console 0 条，pageerror 0 条） |

### 1.4 评审项 4 — 截图/脚本一致性

| 检查 | 结论 |
|---|---|
| 7 张截图 ↔ 178s 脚本时间轴逐张对应 | **通过**：S1–S7 各含入点–出点–抓帧点；7 场景时长 28+22+20+28+24+26+30=178s，与脚本/分镜一致 |
| S3/S4 是否真实渲染 | **通过**：S3（1920×3788）/S4（1920×2295）为 Chromium 无头真实渲染整页图；核对 HTML 无外链、无本地路径（`/workspace`、`C:\Users`、`/home` 均 0 命中），内容为合成样例（Biology/Calculus），无第三方侧栏 |
| S1/S2/S5/S6/S7 是否如实标「待 Windows 实拍」 | **通过**：清单逐张标 🔴「待 Windows 实机补拍/验收」，并明示「禁止用 HTML 仿绘/AI 生图填补」 |
| 是否存在示意图冒充 GUI | **未发现**：S3/S4 明确标注为「浏览器 HTML 渲染图，非 NoteFlow GUI」；无空态图、无第三方侧栏、无本地路径 |
| 空态 | 未发现空态截图（S3/S4 均有内容） |

### 1.5 评审项 5 — 证据一致性（P0 六项 + T2 数字抽查）

| 声明 | 独立复核 | 结论 |
|---|---|---|
| 全量测试 **129 passed / 2 skipped** | `python -m pytest -q` → `129 passed, 2 skipped` | **一致**（数字链自洽：P0 106 → 阶段5 +15=121 → 阶段6 +8=129） |
| 并发用例 **10/10** | `tests/test_storage.py` 连跑 10 次，每次 `14 passed` | **一致** |
| HTML **42/42** | `verify_demo_page.py` 42 项全 PASS | **一致** |
| rebuild **四态** | 空目录=3 / 目录不存在=2 / 正常 2/2=0 / 全失败 0/2=1（用阻塞文件复现） | **一致** |
| `demo.py --mock` 产物 | 退出 0、2 篇、`app_version=0.3.0`、`recognition_mode=mock`、`model=offline-sample`、`confidence=unsupported` | **一致** |
| `gui.py --selftest` | 退出 0，`ok: true`，2 篇产物 | **一致** |
| P0 六项（D1–D6） | 见 `docs/evidence/p0-fix-report.md`：D1 退避重试、D2 confidence=unsupported、D3 退出码 3/1/0、D4 CI、D5 去个人路径、D6 .gitignore 忽略 bundle —— 均含实现落点与测试证据 | **一致** |

### 1.6 评审项 6 — 红线

| 红线 | 核查结果 |
|---|---|
| 无真实笔记 | 通过：仅 `tests/sample_images/sample_note_01/02.png`（合成英文样例）、`assets/icon` 图标、S3/S4 渲染图；`real/` 真实笔记目录不存在于提交树 |
| 无 Key / .env / config.json | 通过：`git ls-files` 仅 `.env.example`（模板）；`git grep -E 'sk-[A-Za-z0-9]{20,}'` 0 命中；`config.json` 0 命中 |
| main / tag / Release 未动 | 通过：`main` = `87b84c1`（= v0.1.2 基线，未变）；tag 仅 `v0.1.2`（`99ac924`→`87b84c1`）；release/0.3.0 无新建 tag/Release |
| 版本 0.3.0 | 通过：`VERSION`=`0.3.0`；README/项目说明/manifest `app_version` 一致 |
| 无跟踪 bundle | 通过：`git ls-files | grep -i bundle` = 0；`.gitignore` 覆盖 `artifacts/`、`*.bundle`、`.env`、`config.json`、`output/` |

> 卫生备注（非红线）：`.attachments/file_v_bm25mhpi0iz6-7ccab2c5/...md`（改进交接附件）被跟踪进 `release/0.3.0` 树 —— 属 stray 附件、非真实笔记/密钥，记 minor（m2）。

### 1.7 评审项 7 — 交付可用性

| 检查 | 结论 |
|---|---|
| README/项目说明 是否足以让陌生人评审 | **基本充分**：README（下载/运行/命令行/构建/体积/目录/隐私/诚实边界）+ `docs/项目说明.md`（技术方案/创新点/3 步验收/诚实边界）内容完整。**缺口**见 M1。 |
| 演示路径是否单一入口 | **否**：核心交互演示 `docs/demo/index.html`（P0-1 交付物）**未被 README.md 或 docs/项目说明.md 链接**（全仓仅 `docs/v0.3-不变量与分层清单.md`、`docs/v0.3-改动落点表.md` 两份内部审计文档引用）。README 只链接 `before-after.html`（静态对比页）与 `byok-guide.html`（说明书）。陌生评审按 README 无法找到 6 步交互入口。**major（M1）** |

---

## 2. 问题清单

### blocker（0）

无。未发现产品代码缺陷、数据伪造或红线违反。

### major（2）

- **M1 · 核心交互演示入口未在 README/项目说明 露出**（评审项 7 / P2-1）。`docs/demo/index.html` 功能完整（42/42）但未被任何面向评审的文档链接，陌生评审无法从 README 发现「零门槛 6 步演示」，违背 P0-1「陌生人 30 秒内看懂并点开」的初衷。**修复（交后续文档阶段）**：README 首屏/§一 增加 `docs/demo/index.html` 入口链接，并在项目说明 §五 前加一句「点此打开离线交互演示」。
- **M2 · P0-2/P0-3 材料未闭环（5 张截图 + 3 分钟成片待 Windows）**（评审项 1/4）。S1/S2/S5/S6/S7 五张截图与 3 分钟录屏成片均未交付，且 Linux 无法补拍（无 tkinter/Obsidian）。清单已如实标注「待 Windows 实机补拍」，非伪造、非缺陷，但距离「7 张截图 + 成片」的文档定义尚缺 5/7 与成片。**收尾（待 Windows 实机阶段）**：按 `screenshot-list.md` SOP 补拍并回填 `before-after-calibration.md`。

### minor（4）

- **m1 · 次要文字对比度不足**（评审项 2）。演示页 `--muted #8A8172` 3.47:1、accent 链接 `#2E6AFB` 4.15:1 低于正常文本 AA 4.5:1（用于 eyebrow/标签/链接等次要文字，正文/按钮/警示均达标）。可后置微调 muted 至 ≥ #767061。
- **m2 · 跟踪树含 stray 附件**（评审项 6）。`.attachments/.../NoteFlow-改进交接-云端AgentTeam-2026-12-21.md` 被提交进 release/0.3.0，非真实笔记/密钥，属仓库卫生问题，后续阶段可从树中移除（不重写历史）。
- **m3 · HTML 演示页未显式演示「空态」**（评审项 2）。空态由 GUI `EmptyState` 承担，演示页固定 2 篇未体现空收件箱/空笔记库场景；若要求演示页也覆盖四态，可加一个「空库」切换视图。
- **m4 · 文档措辞微差**（评审项 4）。S4 页标题实为「不是把手写变成文字墙，变成结构」，`screenshot-list.md` S4 描述为「…而是变成结构」，一字之差，不影响真伪，后续可统一。
  - 第 10 阶段（交付）核对补记：实际页面 `docs/materials/structured-vs-transcript.html` 第 139 行与 `S4-structured-vs-transcript.png` 渲染标题均为「不是把手写变成文字墙，而是变成结构」；`screenshot-list.md` 与 `storyboard.md` 的引文已与页面逐字一致，差异系本条引文漏一「而」字。材料无需改动，已按实际页面在此更正引文并留痕。

---

## 3. Linux 无法验证项（待 Windows 实机验收）

以下项目在 Linux 容器内无 tkinter/GUI/Obsidian/DPAPI，只能静态核对，**渲染与交互行为待 Windows 实机验收**：

1. **GUI 四态实际渲染**：`EmptyState`/`LoadingState`/`ErrorState`/`ExtremeText` 控件布局、字号、对比度、圆角在真实 Tk 窗口的呈现（代码与文案已静态核对通过）。
2. **五张 GUI/Obsidian 截图**：S1（结构化笔记+导图）、S2（跨笔记双链+反链）、S5（离线演示完成态徽标）、S6（失败留痕 JSONL）、S7（设置 Key 掩码）。
3. **3 分钟录屏成片**：需 Windows 实机按 `storyboard.md` 录制（SC1/SC2/SC5/SC6/SC7 的 GUI/Obsidian 镜头）。
4. **GUI 交互细节**：徽标三态切换、30 秒演示横幅、演示产物入口与「返回我的笔记库」、拖拽（windnd）、Obsidian 唤起、1024/1180 布局。
5. **Windows 专属机制**：DPAPI 密钥加密、`os.replace` 遇文件占用的真实 errno 13 退避、长路径（`_io_path`）、注册表、`msvcrt`。
6. **CI Windows job 与打包**：GitHub Actions 双平台实跑、`build.ps1` PyInstaller 打包、`VERSION.txt`/`latest.json` 生成（当前 CI YAML 仅本地 actionlint/PyYAML 校验，未实跑）。
7. **GUI 窗口冒烟**：Xvfb/Windows 真实 Tk 窗口创建（`gui.py --selftest` 业务逻辑已在 Linux 通过，非真实窗口）。

---

## 4. 独立复跑记录（本阶段实跑，非引用历史结论）

```text
# 环境：Python 3.13.5 + 全新 venv（requirements.txt + pytest + playwright + pyyaml）
# 浏览器：playwright chromium 1228（chrome-linux64/chrome）headless

python -m pytest -q
  -> 129 passed, 2 skipped in 2.65s

for i in $(seq 1 10); do python -m pytest tests/test_storage.py -q; done
  -> 10/10 次均为 14 passed

python docs/demo/verify_demo_page.py   # CHROMIUM_PATH=<playwright chrome>
  -> 42 项 PASS，0 失败（控制台 0、pageerror 0、非 file:// 请求 0）

# rebuild-vault 四态（独立构造）：
#   空目录 -> 退出码 3（「未找到可重建的笔记」）
#   目录不存在 -> 退出码 2
#   正常 2 篇 -> 退出码 0（2/2）
#   全失败（阻塞文件）-> 退出码 1（0/2，failures.jsonl 留痕）

python demo.py --mock --clean --out <tmp>
  -> 退出 0；2 份 manifest：app_version=0.3.0 / recognition_mode=mock /
     model=offline-sample / confidence=unsupported

python gui.py --selftest   # NOTEFLOW_WORKSPACE=<tmp>
  -> 退出 0；ok:true，2 篇产物

# 对比度（WCAG 相对亮度，浏览器取 computed color 复核）：
#   正文 ink/bg 14.21:1；按钮 白/accent 4.59:1；警示 warn 4.81:1、
#   danger 5.61:1、success 4.66:1（均 ≥4.5 AA）；muted 3.47:1、accent 链接 4.15:1

# 红线扫描：
#   git ls-files | grep -i bundle        -> 0
#   git ls-files | grep -E '\.env|config\.json' -> 仅 .env.example
#   git grep -E 'sk-[A-Za-z0-9]{20,}'     -> 0
#   git rev-parse main                    -> 87b84c1（未动）
#   cat VERSION                           -> 0.3.0
```

---

## 5. 回退结论

无需回退到任何既有阶段。第 3–6 阶段的代码修复、测试、演示页、材料脚本均经本阶段独立复跑复核一致；剩余 M1（README 入口链接）、M2（Windows 截图/成片）均属文档/材料层收尾，可在后续文档阶段与 Windows 实机阶段完成，不触及产品代码与历史。
