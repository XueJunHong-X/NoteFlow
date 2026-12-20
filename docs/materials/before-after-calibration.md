# NoteFlow v0.3.0 · Before/After 校准说明（截图 ↔ 真实产物文件）

- 基线：`release/0.3.0` @ `6c8f82ffbaaa8512a93a856c0e6de3f5dad64eb8`
- 校准日期：2026-12-21（Linux 沙箱，Python 3.13.5 + 仓库 `.venv` 依赖；Chromium 157 无头渲染）
- 目的：回答评审最关心的问题——**视频/截图/对比图里出现的每一份「After」内容，分别对应哪个真实文件、由什么命令产生、如何复核**；并明确哪些画面尚待 Windows 实机补拍。
- 总原则：所有结构化内容来自 `python demo.py --mock --clean` 的真实产物或项目自身流水线；转写侧是同一批字段的**示意展平**（已在画面标注）；不使用真实笔记、API Key 或机器绝对路径。

## 1. 校准总表

| 素材/截图 | 时间码 | 状态 | 对应的真实产物 / 数据源文件（仓库相对路径） | 产生方式 |
|---|---|---|---|---|
| **S1** `screenshots/S1-structured-note.png` | 00:20–00:28 | 🔴 待 Windows 实拍 | `output/demo/vault/未分类/Biology - Photosynthesis.md`（含 `# Light reaction`、`## 关联概念` 的 `[[#Light reaction]]`、`## 思维导图`）；输入 `tests/sample_images/sample_note_01.png` | `python demo.py --mock --clean` |
| **S2** `screenshots/S2-double-links.png` | 00:36–00:50 | 🔴 待 Windows 实拍 | 预热库 `高等数学/{导数,极限,连续}.md`（真实流水线生成，Linux 临时验证未入库）；规则代码 `src/linker.py`、阈值 `config.py: link_min_notes=3 / link_min_score=3` | `organizer.archive_note()` + `linker`（同 `tests/test_v02_stage6.py` 路径） |
| **S3** `screenshots/S3-before-after.png` | 00:56–01:10 | 🟢 Linux 已实拍 | 页面 `docs/before-after.html`；页面内嵌的两段 Markdown 与 `output/demo/vault/未分类/{Biology - Photosynthesis,Calculus - Limits}.md` **逐字一致（忽略 `created` 行）**；样例图 `tests/sample_images/sample_note_0{1,2}.png` 以 data URI 内嵌 | Chromium 无头整页渲染 `docs/before-after.html` |
| **S4** `screenshots/S4-structured-vs-transcript.png` 与 `structured-vs-transcript.html` | 01:10–01:38 | 🟢 Linux 已实拍 | 结构化侧：`output/demo/vault/未分类/Biology - Photosynthesis.md`、`Calculus - Limits.md`；元数据：`output/demo/manifests/d8f88f3f04eeedef.json`、`a7720f0f043e7e83.json`；转写侧：`src/offline_samples.py` 的 `PRESETS`（展平示意，非产物） | 本阶段生成器读取真实产物渲染（构建期断言正文逐行命中），Chromium 无头截图 |
| **S5** `screenshots/S5-offline-demo-done.png` | 01:38–01:48 | 🔴 待 Windows 实拍 | GUI 离线演示产物目录 `<output_dir>/sample-demo/vault/`（`src/controller.py::start_sample` 固定）；CLI 等价物 `output/demo/`；徽标逻辑 `src/ui/app.py::_offline_badge_text` | Windows 实机点「离线演示」 |
| **S6** `screenshots/S6-failure-boundary.png` | 02:04–02:14 | 🔴 待 Windows 实拍（JSONL 已实测） | 失败留痕 `failures.jsonl`（`src/failure_log.py`）；状态契约 `src/contracts.py`；实测坏文件为自制文本改名 `broken.png`（未入库） | 损坏输入 + 演示/CLI 运行 |
| **S7** `screenshots/S7-settings-privacy.png` | 02:28–02:38 | 🔴 待 Windows 实拍 | 无产物文件；对应 `src/ui/settings_dialog.py`（Key 掩码）与 `config.py`（路径配置）；本机 `config.json`/`.env` 不入库 | Windows 设置对话框实拍 |
| 辅助：课程总览/索引画面（SC5 镜 5-3、SC7 背景） | 01:48–01:56、02:38 后 | 🔴 Obsidian 待拍 | `output/demo/vault/课程总览.md`、`output/demo/vault/未分类/未分类 索引.md` | 同次 mock 运行自动维护 |

> `output/` 在 `.gitignore` 中（运行产物不提交），评审按第 2 节一条命令即可重建与本次完全同源的产物；截图与 HTML 中引用的是仓库相对路径，不含沙箱绝对路径。

## 2. 一键复现（干净 checkout 后）

```bash
python -m venv .venv
. .venv/Scripts/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python demo.py --mock --clean   # 离线、0 Key、0 费用；产出 output/demo/
```

产物树（2026-12-21 本次运行）：

```text
output/demo/
  manifests/
    d8f88f3f04eeedef.json       # sample_note_01.png，status=done
    a7720f0f043e7e83.json       # sample_note_02.png，status=done
  preprocessed/sample_note_01/sample_note_01.jpg
  preprocessed/sample_note_02/sample_note_02.jpg
  vault/
    课程总览.md                  # 1 门课程 / 2 篇笔记（课程名推断不出 → 未分类）
    未分类/
      未分类 索引.md             # 2 篇笔记 + 来源文件名
      Biology - Photosynthesis.md
      Calculus - Limits.md
```

终端汇总：**成功 2 页，失败 0 页，用时约 0.3s**；`recognition_mode=mock`、`model=offline-sample`、`pages[].confidence="unsupported"`（P0-D2 后的真实契约，不写 0.5 占位值）。

## 3. 关键校准记录

### C1 · S1 页内锚点是真实产物，不是后期合成

`Biology - Photosynthesis.md` 末尾真实包含：

```markdown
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
```

该锚点由 `src/linker.py` 依据识别 JSON 的 `arrows`（`from=Light reaction, to=Dark reaction (Calvin cycle), relation=推导`）注入；mock 仅 2 篇笔记，不满足跨笔记阈值，因此**只有页内锚点**。脚本 SC1/SC2 对此如实区分（见 `video-script-3min.md` 第 3 节方案 B）。

### C2 · S2 跨笔记双链行为已用真实流水线验证（画面待 Windows）

在 Linux 通过 `Settings + organizer.archive_note()`（与 `tests/test_v02_stage6.py` 相同调用路径）生成 3 篇「高等数学」合成笔记，归档后真实文件内容为：

- `导数.md`：`[[极限]]是导数的基础。`
- `极限.md`：`[[导数]]与极限紧密相关。`
- `连续.md`：`[[极限]]与[[导数]]都离不开连续。`
- `高等数学 索引.md`：`- [[导数]] · 导数.png`、`- [[极限]] · 极限.png`、`- [[连续]] · 连续.png`

阈值与逻辑：`config.py` 默认 `link_min_notes=3`、`link_min_score=3`；`src/linker.py` 在笔记数不足时直接返回、不注入跨笔记链接。验证库写在系统临时目录（未提交、不含真实笔记）；Windows 拍摄时按 `screenshot-list.md` S2 卡片的两种方式重建到 `D:\NoteFlowDemo\vault-preheat`。

### C3 · S3 页面数据与当前产物逐字一致

用脚本提取 `docs/before-after.html` 中两段 `<pre>` 内嵌 Markdown（HTML 反转义后），与当前 `output/demo/vault/未分类/*.md` 逐行比对：

- `Biology - Photosynthesis.md`：**一致**（忽略 frontmatter 的 `created` 时间戳行；页面内嵌的是早期运行时间 `2026-11-11T06:21:36`，本次运行为 `2026-12-21T01:27:43`，正文、双链、Mermaid 完全相同）。
- `Calculus - Limits.md`：**一致**（同上）。

S3 PNG 由 Chromium 157 无头模式对该真实页面整页渲染（1920 宽，自动裁去底部纯色空白），未修改页面任何文字。

### C4 · S4 对比图的数据链与「示意」边界

- 结构化侧：生成器直接读取两份真实 `.md` 与两份 manifest；并内置一致性断言——`PRESETS` 每个 section 的每一非空正文行必须出现在对应产物 Markdown 中，否则构建失败（本次通过）。
- 转写侧：把 `src/offline_samples.py::PRESETS` 的 `title → sections.heading/content → arrows` 按阅读顺序展平为带行号文字墙（Biology 12 行、Calculus 10 行），**不新增、不改写任何文字**；它模拟通用 OCR/转写的无结构输出形态，NoteFlow 本身不产出该文件，HTML 左右两栏标题与底部说明均明确标注「示意形态 · 仓库不产出此文件」。
- 元数据侧：页面「数据来源与复核方式」表列出两份 manifest 的仓库相对路径、`recognition_mode`、`model`、`confidence` 与源文件 SHA-256 前 16 位。
- 离线合规扫描：HTML 内 `src/href` 外部引用 **0** 个，`http(s)://` 字符串 **0** 个；机器绝对路径（`/workspace`、`/home/`、`C:\Users`）与 Key 特征串 **0** 处；「演示数据」字样 3 处。
- 渲染命令（在仓库根目录可复现，Chrome/Chromium 157 验证通过）：

  ```bash
  chrome --headless=new --no-sandbox --disable-gpu --hide-scrollbars \
    --force-device-scale-factor=1 --window-size=1920,2500 \
    --screenshot=S4-raw.png \
    docs/materials/structured-vs-transcript.html
  # 再用 Pillow 按背景色差裁去底部纯色空白，得到 screenshots/S4-structured-vs-transcript.png
  ```

  > HTML 由一次性构建过程读取上述真实产物后按模板生成（构建期断言正文逐行命中）；该过程脚本不纳入仓库维护面，HTML 本身是自包含交付物，评审无需构建脚本即可打开/复核。若后续重新运行 mock 改变了 `created` 时间戳，正文与链接结构不变；需要刷新页面时按第 1 节数据链重新读取产物即可。

### C5 · S5 GUI 离线演示的真实行为（代码校准）

- 入口：收件箱页「离线演示」按钮 → `App._run_sample`（`src/ui/app.py`）→ `Controller.start_sample`（`src/controller.py`）。
- 产物目录被显式重定向为 `<配置 output_dir>/sample-demo`，`vault_root=<that>/vault`，与用户真实库隔离。
- 底部徽标三态文案（与截图清单 S5 验收口径逐字一致）：
  - 运行中：`离线演示中 · 非真实识别`
  - 完成且演示 vault 生效：`演示产物 · 非真实识别`
  - 纯离线配置：`离线示例模式 · 非真实识别`
- 演示 vault 生效时出现 `返回我的笔记库` 按钮（`demo_exit_btn`），点击 `_exit_demo_view` 恢复配置库。
- 笔记库页（`_fill_library`）只有「最近归档」列表（最多 8/10 条），**没有内嵌 Markdown 渲染预览**；因此 S1 的结构化画面指定由 Obsidian 打开真实 `.md` 拍摄，避免在截图中虚构不存在的 GUI 预览区。

### C6 · S6 失败边界实测

构造内容为纯文本的 `broken.png` 与正常样例一起运行，真实写出：

```json
{"time": "2026-12-21T01:39:28", "source": "<演示输入目录>/broken.png", "page": 1, "stage": "preprocess", "error": "UnidentifiedImageError: cannot identify image file '<演示输入目录>/broken.png'"}
```

- 失败只追加到 `failures.jsonl` 并在清单/UI 标记，不抛出中断整批；后续文件继续处理（与 `docs/evidence/` 中既有 P0 证据一致）。
- 模型返回非法 JSON 的降级路径（纠错重试 1 次 → 降级为「原文 + 待校对」笔记、清单 `failed`）由代码与 `tests/test_v03_p0.py` 覆盖；视频 6-5 镜用**机制说明卡**呈现，未在 Linux 跑出该 GUI 画面前不提供截图。

### C7 · S7 隐私项

- P0-D5 已移除个人工作区硬编码（`appconfig.py`、`cleanup.py` 等）；Key 仅经设置框/`.env` 读取，`.gitignore` 忽略 `.env*`、`config.json`。
- 拍摄规范要求 Windows 使用 `D:\NoteFlowDemo\*` 专用目录并对 Key 掩码实拍；本仓库交付物中不含任何真实 Key（已扫描）。

## 4. 输入样例与交付素材哈希（本次）

| 文件（仓库相对路径） | SHA-256 |
|---|---|
| `tests/sample_images/sample_note_01.png` | `7a29ac6e9454705732369de765354a7edd8066e697bf9d61d7a9d615f05e4715` |
| `tests/sample_images/sample_note_02.png` | `8e750f7b3c19d5273772048a3675c999f7119b92553f3cfe0cd0c9d4c5d6c52d` |
| `docs/before-after.html` | `9a0e660bf36fdf809ea462588a0e40be398987ee7dc0b36bcc56b349050a5634` |
| `docs/materials/structured-vs-transcript.html` | `751dfedcbad7c35402c09b2e99afd00e996e2dbef49152db5cde85515fb271a3` |
| `docs/materials/screenshots/S3-before-after.png` | `a04ca5ccc3845ff182fe17c8d5a006c75bcd2489618d8cfe1a311a0b3ae4f4c0` |
| `docs/materials/screenshots/S4-structured-vs-transcript.png` | `4dbe0e7134ca98b4e1ce2d9c1cc88bc66f6f7d330b0ba281b6ff109a15b5bb8d` |

> 两张样例图的 SHA-256 与两份 manifest 的 `source_sha256` 字段完全一致，构成「输入图 → 清单 → 产物 → 对比页」的完整校验链。若重新生成 HTML/PNG，哈希会变化，以随交付报告给出的最新 SHA-256 清单为准。

## 5. Windows 实拍回填表（补拍后填写）

| 截图 | 实际文件名 | 拍摄机器/Windows 版本 | 缩放/分辨率 | 应用 commit/打包方式 | 对应产物目录 | 文件 SHA-256 | 拍摄人/日期 | 验收 |
|---|---|---|---|---|---|---|---|---|
| S1 |  |  |  |  | `...\sample-demo\vault` |  |  | ☐ |
| S2 |  |  |  |  | `D:\NoteFlowDemo\vault-preheat` |  |  | ☐ |
| S5 |  |  |  |  | `...\sample-demo` |  |  | ☐ |
| S6 |  |  |  |  | `failures.jsonl` |  |  | ☐ |
| S7 |  |  |  |  | 设置对话框 |  |  | ☐ |

回填要求：每张图必须能对照到真实 `.md`/JSONL/控件；若实际界面与本清单描述不一致（文案、布局、控件名），以 v0.3.0 实机为准更新三份材料并在本表记录差异，不得反向 P 图迁就脚本。

## 6. 红线扫描结论（提交前）

- 真实笔记：无。输入仅两张仓库合成样例 + 临时合成 payload。
- API Key/token：无；HTML/Markdown 未包含任何 `.env` 值。
- 机器绝对路径：交付的 HTML/MD/PNG 中不包含任何真实机器根路径与用户名段；本文档命令均为仓库相对路径，Linux 侧临时验证库/坏文件均以「系统临时目录」泛称，Windows 侧统一使用指定演示目录 `D:\NoteFlowDemo`。文中出现的 `<...>` 与 `C:\Users\...` 形式仅为拍摄排查时的占位模式说明。
- 伪造 GUI：无。Linux 产出的两张 PNG 均为浏览器对真实 HTML 的渲染；S1/S2/S5/S6/S7 全部明确标记「待 Windows 实机补拍/验收」。
- 数据标注：对比 HTML 含「演示数据」徽标与多处说明；截图清单与脚本均要求视频保留该角标。
