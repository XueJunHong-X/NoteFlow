# NoteFlow v0.3.0 · P0-2 截图清单（7 张，对齐 3 分钟脚本）

- 基线：`release/0.3.0` @ `6c8f82ffbaaa8512a93a856c0e6de3f5dad64eb8`
- 配套文档：[video-script-3min.md](video-script-3min.md)（脚本）、[storyboard.md](storyboard.md)（逐镜分镜）、[before-after-calibration.md](before-after-calibration.md)（产物校准）
- 原则：**7 张截图与 7 个场景 S1–S7 一一对应**；只拍有内容的状态（不拍空态）；不出现第三方软件侧栏、机器绝对路径、真实笔记、API Key；Linux 无法实机拍摄的 tkinter GUI / Obsidian 画面一律标注 **「待 Windows 实机补拍/验收」**，本清单不以任何示意图冒充截图。

## 0. 状态总表

| 编号 | 计划文件名（`docs/materials/screenshots/`） | 时间码入–出（抓帧点） | 场景 | 画面主体 | 状态 |
|---|---|---|---|---|---|
| S1 | `S1-structured-note.png` | 00:20–00:28（00:24） | SC1 | Obsidian 打开真实产物：结构化章节 + 关联概念 `[[#...]]` + 思维导图 | **待 Windows 实机补拍/验收**（Linux 无 tkinter/Obsidian；产物内容已逐字核验） |
| S2 | `S2-double-links.png` | 00:36–00:50（00:43） | SC2 | 跨笔记双链 + 反向链接（预热库，≥3 篇） | **待 Windows 实机补拍/验收**（跨笔记行为已在 Linux 用真实流水线验证，画面未拍） |
| S3 | `S3-before-after.png` | 00:56–01:10（01:02） | SC3 | 浏览器整页：手写原图 vs 真实产物 Before/After | **Linux 已实拍**（Chromium 无头渲染真实页面，1920×3788）；Windows 可选复核 |
| S4 | `S4-structured-vs-transcript.png` | 01:10–01:38（01:18） | SC4 | 结构化 vs 纯转写同屏对比（P2-3） | **Linux 已实拍**（1920×2295，真实 HTML 渲染）；Windows 可选复核 |
| S5 | `S5-offline-demo-done.png` | 01:38–01:48（01:45） | SC5 | GUI 离线演示完成态：徽标「演示产物 · 非真实识别」+「返回我的笔记库」 | **待 Windows 实机补拍/验收** |
| S6 | `S6-failure-boundary.png` | 02:04–02:14（02:09） | SC6 | 失败留痕：失败行 + `failures.jsonl`（路径打码）+ 队列继续 | **待 Windows 实机补拍/验收**（失败 JSONL 数据格式已在 Linux 实测） |
| S7 | `S7-settings-privacy.png` | 02:28–02:38（02:33） | SC7 | 设置对话框：Key 掩码 + 演示目录 `D:\NoteFlowDemo\...` | **待 Windows 实机补拍/验收** |

> 已交付的两张 Linux 实拍 PNG 仅对应 **S3、S4**（浏览器渲染的 HTML 素材页，不是 NoteFlow GUI）。`screenshots/` 目录中不存在 S1/S2/S5/S6/S7 的图片文件——这是有意保留的缺口，等待 Windows 实机补拍，禁止用 HTML 仿绘或 AI 生图填补。

---

## 1. 逐张规格卡

### S1 · 结构化笔记定帧（SC1，00:20–00:28）

- **计划文件**：`docs/materials/screenshots/S1-structured-note.png`（PNG，1920×1080，100% 缩放）
- **画面内容**：Obsidian 阅读视图打开 `Biology - Photosynthesis.md`（离线演示真实产物），一屏内尽量同时包含：`# Light reaction` 等章节标题、加粗重点行、`## 关联概念` 中的 `[[#Light reaction]] → Dark reaction (Calvin cycle)（推导）`、以及 `## 思维导图` 的 Mermaid 渲染图。若一屏放不下，优先保证「关联概念」段完整，导图可在视频 1-5 镜用滚动展示，截图取关联概念段。
- **UI 状态**：Obsidian 已打开演示 vault（不是配置中的真实 vault）；左侧文件树只保留 `未分类` 目录与两篇笔记，关闭所有第三方插件面板；NoteFlow 窗口可不出现在本帧（操作过程在 1-2/1-3 镜录屏，不需要单独截图）。
- **旁白/字幕**：「关联关系变成可点的双链 `[[#Light reaction]]`」「同一页自动生成思维导图」；角标「演示数据 · 非真实识别」。
- **拍摄要点**：
  1. 先在 Windows 完成离线演示（见 SOP-B），产物在 `<output_dir>\sample-demo\vault\未分类\`（GUI 离线演示目录由 `controller.start_sample` 固定为 `<配置 output_dir>\sample-demo`）。
  2. 用 Obsidian「Open folder as vault」打开该 `vault` 目录；等待 Mermaid 渲染（Obsidian 原生支持）。
  3. 关闭右侧大纲/反链之外的所有侧栏；关闭行号、关闭实时预览中的编辑光标（切 Reading view，`Ctrl+E`）。
  4. 不显示 Obsidian 窗口标题中的完整磁盘路径；用演示目录 `D:\NoteFlowDemo\...`（SOP-A）保证路径本身不含用户名。
- **素材/产物校准**：对应真实产物 `output/demo/vault/未分类/Biology - Photosynthesis.md`（Linux 同次 `python demo.py --mock --clean` 生成；Windows GUI 生成的同名文件内容结构一致，`created` 时间戳与绝对路径不同）；输入图 `tests/sample_images/sample_note_01.png`。详见校准文档 C1。
- **验收标准**：能清楚看到至少一个 `[[#...]]` 双链样式与一个 Mermaid 导图节点；无用户名路径、无第三方侧栏、无真实笔记内容；图片来源登记为「Windows 实机截图」并记录拍摄 commit 与时间。
- **状态**：🔴 **待 Windows 实机补拍/验收**。

### S2 · 跨笔记双链 + 反向链接（SC2，00:36–00:50）

- **计划文件**：`docs/materials/screenshots/S2-double-links.png`
- **画面内容**：预热库（≥3 篇同课程合成笔记）中的「导数」笔记阅读视图：正文内 `[[极限]]` 为可点双链；右侧 Backlinks 面板显示「极限」「连续」等笔记的反向链接；如屏幕允许，底部或第二帧带局部 graph。**一张截图以正文双链 + 反向链接面板为准**，graph 由视频 2-3 镜展示。
- **UI 状态**：Obsidian Reading view；左文件树仅 `高等数学/` 与索引；右侧仅保留 Backlinks / Outline 原生面板，关闭第三方插件侧栏与图标栏多余标签；vault 为 `D:\NoteFlowDemo\vault-preheat`。
- **旁白/字幕**：「双链第二层：跨笔记关联（需 ≥3 篇、相关分 ≥3）」「本地词项计算，0 次额外模型调用」。
- **拍摄要点（预热库二选一，均须标注合成演示数据）**：
  - **方式一（首选，最真实）**：在 Windows 配置 BYOK Key，放入 3 张**自制合成**的同课程笔记图片/PDF（文件名按课程命名，如 `高等数学-导数.png`、`高等数学-极限.png`、`高等数学-连续.png`，内容用打印体或手写自制，不使用任何真实课堂笔记），通过收件箱真实识别归档，使同课程笔记 ≥3 篇且共享「极限/导数/连续」等词项。
  - **方式二（开发者合成预热库，零 Key）**：在仓库源码环境用项目自身流水线生成合成库（与 `tests/test_v02_stage6.py` 同一调用路径，数据为合成 payload），PowerShell 示例：

    ```powershell
    python -c "import tempfile,pathlib,sys; sys.path.insert(0,'.'); from config import Settings; from src import organizer; root=pathlib.Path(r'D:\NoteFlowDemo\preheat'); s=Settings(watch_dir=root/'inbox', output_dir=root/'output', api_key='', api_base='http://127.0.0.1', model='offline-sample'); s.vault_root=str(root/'vault'); s.ensure_dirs(); [organizer.archive_note({'title':t,'sections':[{'heading':'要点','level':1,'content':c,'highlights':[],'subsections':[]}],'arrows':[],'tags':['高等数学']}, {'source':t+'.png','source_type':'image','course':'高等数学','subject':'数学'}, s, filename_hint=t) for t,c in [('导数','极限是导数的基础。'),('极限','导数与极限紧密相关。'),('连续','极限与导数都离不开连续。')]]; print(s.vault_dir)"
    ```

    然后用 Obsidian 打开 `D:\NoteFlowDemo\preheat\vault\高等数学` 的上级 vault。视频与截图说明必须标注「合成演示库 · 由项目流水线生成」。
  - 拍摄前打开 `高等数学 索引.md` 确认至少 3 篇、正文确实出现 `[[极限]]` 等链接（阈值 `link_min_notes=3`、`link_min_score=3`，见 `config.py` 与 `src/linker.py`）。
- **素材/产物校准**：Linux 已用相同调用验证产物正文：`[[极限]]是导数的基础。`、`[[导数]]与极限紧密相关。`、`[[极限]]与[[导数]]都离不开连续。`，索引含 `[[导数]] [[极限]] [[连续]]`（Linux 侧在系统临时目录一次性生成验证，未入库）。详见校准文档 C2。
- **验收标准**：截图中的 `[[...]]` 必须来自真实生成的 `.md` 文件（可现场打开文件对照），不得是后期绘制；预热库笔记全部为自制/合成内容；路径无用户名。
- **状态**：🔴 **待 Windows 实机补拍/验收**（含 Obsidian 画面与预热库准备）。

### S3 · Before / After 对比页（SC3，00:56–01:10）

- **计划文件**：`docs/materials/screenshots/S3-before-after.png`（**已存在**，Linux 实拍整页 1920×3788，668 KB）
- **画面内容**：浏览器打开 [docs/before-after.html](../before-after.html)，第一组 `Biology - Photosynthesis` 对比卡完整入镜：左栏手写原图与预处理缩略图，右栏结构化渲染、关联概念与思维导图；页面顶部「NOTEFLOW · 前后对比」与「2 张合成样例图」统计可见。
- **UI 状态**：Chrome/Edge 全屏（F11）或无头整页截图；**地址栏不显示** `file:///C:/Users/...` 或 `/workspace/...` 完整路径（全屏后鼠标移开使地址栏自动隐藏；或直接使用已交付 PNG）；无浏览器收藏栏/插件图标栏（`Ctrl+Shift+B` 关闭书签栏，使用无痕/干净配置）。
- **旁白/字幕**：「Before：只能看，不能搜、不能连」「After：Markdown + 双链 + 导图 + 索引」「右侧逐字来自真实产物」。
- **拍摄要点（Windows 可选补拍）**：把仓库放到 `D:\NoteFlowDemo\NoteFlow`（路径无用户名），双击打开 `docs\before-after.html`，窗口 1920×1080、缩放 100%，滚动到第一组对比卡，抓 01:02 对应帧；整页长图可用 Chrome DevTools「Capture full size screenshot」。
- **素材/产物校准**：页面为仓库既有文件；两张样例图以 data URI 内嵌；两段 `<pre>` 原始 Markdown 已用脚本比对，与本次 `output/demo/vault` 真实产物**逐字一致（忽略 `created` 行）**。详见校准文档 C3。
- **验收标准**：页面离线打开无样式丢失；无外链请求；截图中不得出现真实笔记。
- **状态**：🟢 **Linux 已实拍交付**；Windows 实机复核/替换为可选（若替换，文件名不变并在 calibration 追加拍摄信息）。

### S4 · 结构化 vs 纯转写同屏对比（SC4，01:10–01:38，P2-3 主交付）

- **计划文件**：`docs/materials/screenshots/S4-structured-vs-transcript.png`（**已存在**，Linux 实拍整页 1920×2295，464 KB）；可直接用于视频 4-1 定帧，视频内推拉/滚动使用。
- **画面内容**：[structured-vs-transcript.html](structured-vs-transcript.html) 首屏：右上「演示数据 · 非真实笔记」徽标；标题「不是把手写变成文字墙，而是变成结构」；六标注条；主对比卡左为带行号的纯转写文字墙（底部「无标题层级/无重点标记/…」标签），右为结构化笔记卡（编号①–⑥、`[[#Light reaction]]`、导图）。
- **UI 状态**：同 S3 的干净浏览器要求；整页 PNG 已由 Chrome 157 无头模式（`--headless=new --force-device-scale-factor=1 --window-size=1920,2500`）真实渲染并自动裁去底部空白，非手绘、非 AI 图。
- **旁白/字幕**：「普通转写堆成文字墙，NoteFlow 输出结构契约」「① 层级 ② 重点 ③ 关系 ④ 双链 ⑤ 导图 ⑥ 元数据」。
- **拍摄要点（如需 Windows 补 1080p 首屏帧）**：打开 HTML → F11 → 缩放 100% → 滚到顶部 → 抓 01:18 帧；推荐直接使用仓库内整页 PNG 在剪辑软件做缓慢上移。
- **素材/产物校准**：结构化侧逐字读取 `output/demo/vault/未分类/Biology - Photosynthesis.md`（生成器内置断言：PRESETS 每行正文必须出现在产物中，否则构建失败）；转写侧由 `src/offline_samples.py` PRESETS 同一批字段展平，**页面已明确标注「示意形态 · 仓库不产出此文件」**；数据来源表内含两份 manifest 文件名、`recognition_mode=mock`、`model=offline-sample`、`confidence=unsupported` 与源文件 SHA 前缀。详见校准文档 C4。
- **验收标准**：断网双击可开；全文无 `http(s)://` 外链（已扫描为 0）；无 `/workspace`、`/home`、`C:\Users`、Key 字符串（已扫描通过）；「演示数据」字样出现 ≥3 处。
- **状态**：🟢 **Linux 已实拍交付**；Windows 复核可选。

### S5 · 离线演示完成态（SC5，01:38–01:48）

- **计划文件**：`docs/materials/screenshots/S5-offline-demo-done.png`
- **画面内容**：NoteFlow GUI 收件箱页离线演示刚结束：任务区显示 2/2 成功（样例为 2 张）、进度完成；底部状态栏左侧出现琥珀色常驻徽标 **「演示产物 · 非真实识别」**；右上角/路径条附近出现 **「返回我的笔记库」** 按钮；路径条若显示 `演示产物 · 非真实识别 · D:\NoteFlowDemo\...\sample-demo\vault` 可保留（该路径无用户名），若为 `%TEMP%` 真实路径则按 SOP-C 裁切/打码。
- **UI 状态（已对照代码核实的真实文案）**：
  - 页签为「收件箱 / 复盘 / 笔记库」（`PAGES` 常量），停留在「收件箱」；
  - 徽标三态：运行中「离线演示中 · 非真实识别」、完成且演示 vault 生效「演示产物 · 非真实识别」、纯离线配置「离线示例模式 · 非真实识别」（`_offline_badge_text()`）；
  - 「离线演示」按钮在主页操作区（`_run_sample`），「返回我的笔记库」按钮仅演示 vault 生效时 pack（`demo_exit_btn`）。
- **旁白/字幕**：「没有 Key？内置合成样例离线跑完整链路」「徽标常驻：演示产物 · 非真实识别，不会和真实库混淆」。
- **拍摄要点**：
  1. 启动 `NoteFlow.exe`（或 `python main.py`），先在设置把输出目录改为 `D:\NoteFlowDemo\output`（SOP-A）。
  2. 回到收件箱，单击「离线演示」；mock 运行约 1 秒内结束，**不要伪造长进度**；可录屏后对等待段正常剪辑（真实处理耗时以录屏为准，加速须挂角标）。
  3. 完成后静止 2 秒，确认徽标与「返回我的笔记库」均出现再抓帧（抓帧点 01:45）。
  4. 不拍「还没有配置 API Key」的警告弹窗作为主帧（那是阻断态，不是本镜目标；如录制过程出现，关闭即可）。
- **素材/产物校准**：对应 `<output_dir>/sample-demo/`（GUI）或 `output/demo/`（CLI `demo.py --mock`）；终端等价证据 `docs/evidence/demo-mock-linux.log` 与本次 Linux 运行（2 成功 0 失败、`confidence=unsupported` 提示）。
- **验收标准**：徽标文案与代码完全一致；画面中无真实笔记标题（只允许 `sample_note_01/02` 与 Biology/Calculus 合成标题）；无绝对用户路径。
- **状态**：🔴 **待 Windows 实机补拍/验收**（Linux 无 `tkinter`，`import tkinter` 已确认 ModuleNotFoundError；不得用终端截图替代本张 GUI 定帧，终端只能作标注过的 B-roll）。

### S6 · 失败边界留痕（SC6，02:04–02:14）

- **计划文件**：`docs/materials/screenshots/S6-failure-boundary.png`
- **画面内容**：建议双区构图（或视频中两帧合一）：左侧 NoteFlow 任务区显示 `broken.png` 失败行（阶段 `preprocess`、错误 `UnidentifiedImageError`），右侧用记事本/VS Code 打开 `failures.jsonl`，显示一行 JSON：`time / source / page / stage / error`；`source` 路径与编辑器标题栏必须打码或使用 `D:\NoteFlowDemo\inbox\broken.png`。队列中 `sample_note_01.png` 等后续文件显示成功。
- **UI 状态**：收件箱页；失败项进入应用内失败列表（复盘页有失败入口与「重试失败文件」按钮，属另一镜 6-4，本张以 JSONL 留痕为主）；不允许出现伪造的红色崩溃弹窗或软件退出（真实行为是单点失败只留痕、不中断）。
- **旁白/字幕**：「时间 · 来源 · 阶段 · 错误，逐行写入 failures.jsonl」「其余文件照常归档，整批不中断」。
- **拍摄要点**：
  1. 准备 `D:\NoteFlowDemo\inbox\broken.png`：新建文本文件写入 `this is not a real png` 后改名（Linux 已用同法复现，预处理抛出 `UnidentifiedImageError`，`failures.jsonl` 真实追加）。
  2. 同目录放一张正常样例；通过 GUI 处理（注意：处理**自有文件**前 GUI 会要求真实 Key；无 Key 时改用 CLI `python main.py --once --mock` 或 `python demo.py --mock --input ...` 复现并拍摄**终端**，但终端帧不得标为 GUI 截图）。
  3. 若需 GUI 失败面板画面，须在 Windows 配置 Key 后真实跑一次损坏文件；复盘页失败项与重试按钮按真实状态拍摄，不摆拍。
  4. `failures.jsonl` 默认在输出目录下；拍摄前把其中 `source` 字段的真实用户名路径替换为演示路径（重新在 `D:\NoteFlowDemo` 下跑即可自然满足），或后期打码。
- **素材/产物校准**：Linux 实测记录（路径已替换为 Windows 演示目录形态）：`{"time":"2026-12-21T01:39:28","source":"D:\\NoteFlowDemo\\inbox\\broken.png","page":1,"stage":"preprocess","error":"UnidentifiedImageError: cannot identify image file"}`；失败写入实现见 `src/failure_log.py`，清单状态契约见 `src/contracts.py`。实拍时 `source` 必须是 `D:\NoteFlowDemo\...` 或打码后的相对形态，不得出现真实机器路径。
- **验收标准**：失败信息真实可复现（提供所用坏文件构造方法）；打码不遮挡 `stage/error` 关键字段；画面同时体现「失败被隔离 + 队列继续」。
- **状态**：🔴 **待 Windows 实机补拍/验收**（GUI 失败面板）；JSONL 机制与文案 🟢 已在 Linux 实测。

### S7 · 设置与隐私边界（SC7，02:28–02:38）

- **计划文件**：`docs/materials/screenshots/S7-settings-privacy.png`
- **画面内容**：NoteFlow「设置」对话框：API Key 输入框显示掩码圆点（或占位提示，无明文）；收件箱目录、输出目录、笔记库（vault）目录三项均为 `D:\NoteFlowDemo\...` 形态；窗口中不出现 `.env` 原文、不出现任何 token 片段。
- **UI 状态**：设置对话框由 `src/ui/settings_dialog.py` 实现（含 Key 掩码与目录选择）；停留在常规/路径分区（具体分区名以实机为准，截图后在校准文档回填实际控件名）；不保存真实个人路径到截图。
- **旁白/字幕**：「Key 本地保存、输入掩码」「拍摄路径全部使用专用演示目录：无用户名、无个人文件」。
- **拍摄要点**：
  1. 拍摄前在 Windows 新建本地演示账户级目录 `D:\NoteFlowDemo\`（或任意非用户目录的短路径），下设 `inbox`、`output`、`vault`、`vault-preheat`。
  2. 在设置中把 `watch_dir`、`output_dir`、`vault_root` 指向上述目录并保存；确认主界面路径条刷新为演示路径。
  3. Key 框如已保存真实 Key，确认其以掩码显示后再拍；若掩码控件存在「显示」开关，保持关闭。
  4. 关闭设置后再录 SC7 后续边界字幕卡（字幕卡为后期制作，不需要截图）。
- **素材/产物校准**：配置统一走 `config.py` / Settings（P0-D5 已移除个人路径硬编码）；本张为纯 GUI 实拍，无对应产物文件；拍摄完成后该 Windows 本地 `config.json` 不提交仓库（`.gitignore` 已忽略 `config.json` 与 `.env*`）。
- **验收标准**：截图中 grep 不到真实用户名、token、`sk-` 字样；路径全部为演示目录；控件文案与 v0.3.0 一致。
- **状态**：🔴 **待 Windows 实机补拍/验收**。

---

## 2. Windows 实机拍摄 SOP（统一规范）

### A. 环境与目录（拍摄前 20 分钟）

1. 机器：Windows 10/11 实机；显示器分辨率 ≥1920×1080，系统缩放 **100%**（设置 → 系统 → 显示 → 缩放）；若屏幕为 2K/4K，可在 1920×1080 窗口化拍摄，保证交付图统一 1920 宽。
2. 应用：使用 `release/0.3.0` @ `6c8f82f` 由 `build.ps1` 打包的 onedir 产物（`dist\NoteFlow\NoteFlow.exe`），或源码方式 `python -m pip install -r requirements.txt` 后 `python main.py`；在验收记录中写明实际方式与 commit。
3. 专用演示目录（不含用户名、中文空格尽量少）：

   ```text
   D:\NoteFlowDemo\
     inbox\             # 收件箱：只放两张合成样例与（S6）坏文件
     output\            # output_dir（GUI 演示在 output\sample-demo）
     vault\             # vault_root（CLI 演示可用）
     vault-preheat\     # S2 预热库
   ```

4. 把仓库 `tests\sample_images\sample_note_01.png`、`sample_note_02.png` 复制到 `D:\NoteFlowDemo\inbox\`；这两张是仓库内置**合成英文样例**，可公开演示。
5. 安装 Obsidian（用于 S1/S2/S5 的 vault 画面）；提前用「Open folder as vault」分别打开 `output\sample-demo\vault`（跑完离线演示后出现）与 `vault-preheat`，确认 Mermaid 与双链渲染正常。
6. 关闭无关软件与通知（专注助手/勿扰）；隐藏任务栏（设置 → 个性化 → 任务栏 → 自动隐藏），或保证任务栏无个人文件名/IM 消息预览；桌面壁纸使用默认/纯色，避免个人照片入镜。

### B. 数据准备顺序（与拍摄顺序一致，减少返工）

1. 启动 NoteFlow → 设置：Key 保持空（离线演示不需要），路径指向 `D:\NoteFlowDemo\*` → 保存。
2. 收件箱 → 点「离线演示」→ 得到 `output\sample-demo\vault`（S5 在此刻拍）。
3. Obsidian 打开该 vault → 拍 S1（结构化笔记 + 锚点 + 导图）。
4. 准备 S2 预热库（方式一见 S2 卡片：Key + 3 张自制合成页；或方式二开发者合成命令），Obsidian 打开 `vault-preheat` → 拍 S2。
5. 构造 `inbox\broken.png` 坏文件；配置 Key 后在 GUI 实跑失败路径拍 S6（无 Key 则只拍 CLI 终端并明确标注，S6 的 GUI 帧继续保持「待补拍」）。
6. 回到设置页拍 S7（确认 Key 掩码；如无 Key，掩码框为空占位也可，字幕说明「Key 仅保存在本机」）。
7. S3/S4 可用仓库 `docs\before-after.html`、`docs\materials\structured-vs-transcript.html` 在 Windows 浏览器复核补拍；不补拍则直接使用已交付 Linux PNG。

### C. 去侧栏 / 去路径 / 去敏感信息检查（每张按此过一遍）

- [ ] 关闭微信/QQ/钉钉/WorkBuddy 等一切第三方悬浮窗与侧栏；Obsidian 只留原生文件树、Backlinks、Outline。
- [ ] 资源管理器/文件对话框若入镜，左侧「快速访问」与地址栏不得出现真实用户名；一律从 `D:\NoteFlowDemo` 进入。
- [ ] 截图与录屏中不出现 `C:\Users\<真实用户名>`、`/home/<...>`、`/workspace/...`；终端窗口标题、编辑器标题栏、Obsidian 窗口标题重点检查。
- [ ] 不出现真实笔记文件名/内容；只允许两张合成样例、自制预热库、坏文件。
- [ ] 不出现 API Key / token / `.env` 内容；设置页 Key 必须为掩码。
- [ ] 不拍空收件箱、空笔记库、空复盘页（S6 必须有真实失败项；若失败列表为空，先按 S6 步骤制造失败）。
- [ ] 后期打码只用于路径/用户名，**不得遮盖或改写产品文案、错误类型、双链文本、徽标**；不得用后期合成伪造 GUI 控件或链接。
- [ ] 每张截图在 `before-after-calibration.md` 回填：拍摄人、Windows 版本、缩放、commit SHA、产物目录、与仓库产物的对应关系、SHA-256。

### D. 交付与回填

1. 截图以计划文件名存入 `docs/materials/screenshots/`（PNG，建议同时保留 2x 原图，仓库内放 1920 宽版本）。
2. 在 [before-after-calibration.md](before-after-calibration.md) 的「实拍回填表」登记并更新本清单状态（🔴→🟢）。
3. 重新计算交付文件 SHA-256；若截图替换导致视频时间码微调，同步修改 `video-script-3min.md` 与 `storyboard.md`（总时长仍须 ≤180s）。
4. 提交到 `release/0.3.0`，不推 main、不建 tag。

## 3. 红线与反模式（评审重点）

1. **不得用示意图冒充 GUI 截图**：S1/S2/S5/S6/S7 在 Windows 实拍前保持「待补拍」；本任务交付的 S3/S4 是 HTML 真实渲染图，已明确标注为浏览器素材而非 GUI。
2. **不得把页内锚点冒充跨笔记双链**：2 篇 mock 只有 `[[#标题]]`；跨笔记 `[[笔记名]]` 必须来自 ≥3 篇预热库的真实产物。
3. **不得展示绝对本地路径**：manifest 中的 `/workspace/...`、终端日志里的沙箱路径只用于内部核验，截图/视频一律使用 `D:\NoteFlowDemo` 或打码。
4. **不得使用真实笔记**：全部为仓库合成样例或明确标注的自制/合成演示数据；对比页与视频角标保留「演示数据」。
5. **不得伪造能力**：不声称识别准确率、置信度数值（当前为 `unsupported`）、不把 mock 说成实时模型识别、不演示未在 v0.3.0 实现的界面功能（如内嵌 Markdown 渲染预览——笔记库页只有「最近归档」列表，结构化画面通过 Obsidian/浏览器呈现）。
