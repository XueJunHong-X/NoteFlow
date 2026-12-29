# NoteFlow PR #2 代码审查报告

- 审查日期：2026-12-29
- PR：[#2 fix/stage0-ci-baseline → main](https://github.com/XueJunHong-X/NoteFlow/pull/2)
- 标题：v0.4.0 阶段 0：CI 基线诊断、八项风险红测与文档校正
- 审查方式：只读审查；未改业务代码、未提交、未推送、未合并，未在 GitHub 提交 review 或评论。

## 结论

**有条件通过。** 改动范围、CI 根因判断、文档数值和当前测试结果均符合阶段 0 要求，但风险 5 红测的清单时间依赖真实时钟，跨月后会从预期失败变成 XPASS；建议合并前固定 `finished_at`，并一并补齐 `processing_days` 断言、修正 CI 补丁 hunk 行数。

- Blocker：0
- Major：1
- Minor：2
- Nit：0
- 审查发现均已经两路独立验证器复核；Major/Minor 均为 2/2 确认。一个关于 `notes` 路径会排斥合法修复的候选经复核为误报，未列入问题清单。

合并条件建议：至少修复 **M1**。**m1、m2** 是低成本的测试契约与方案文档修正，建议同批处理。修复后应重跑全量测试及 `--runxfail`，确认仍恰好 8 个因目标断言导致的失败；若调整风险 5 的日期或断言，还应模拟次月时钟验证不会 XPASS。

---

## 一、审查范围与固定版本

| 项 | 值 |
|---|---|
| PR head 实际 SHA | `ead0205da45a2c146d2b9d1ee10974425204834b` |
| 审查基线 / merge-base | `681cd265838a26e2ee7096aaf613dfc574dc6b68` |
| 远端 `main` | `681cd265838a26e2ee7096aaf613dfc574dc6b68`，未变化 |
| PR 提交数 | 1；父提交即上述 base |
| 提交时间 | author/committer 均为 `2026-12-29T21:06:42+08:00`，两者时间一致 |
| diff 规模 | 4 个文件，`629 insertions(+), 9 deletions(-)` |
| 本地干净测试 worktree | `/tmp/noteflow-pr2-ead0205`，detached at `ead0205`，测试前无源码改动 |
| feat 复核 worktree | `/tmp/noteflow-feat-0a9e145`，detached at `0a9e145`，仅用于只读复现 |

完整改动文件：

```text
M  README.md                               |  12 +-
A  docs/evidence/v04-stage0-ci-baseline.md | 144 ++++++++++
M  scripts/release.ps1                     |  18 +-
A  tests/test_v04_stage0_red.py            | 464 ++++++++++++++++++++++++++++++++
```

`git diff --name-status main...HEAD` 与上述一致；`.github/`、`src/`、`main.py`、`gui.py`、`config.py`、`demo.py`、`requirements.txt`、`VERSION`、构建/打包脚本均无改动。没有文件删除、重命名、可执行位或 submodule 变化。

> 行号口径：问题清单使用 PR head 的右侧（新版本）行号。报告中的 GitHub 链接固定到 head SHA，避免分支移动后漂移。

---

## 二、检查清单

| 检查项 | 结果 | 证据 / 说明 |
|---|---|---|
| 范围纪律：只改 CI/测试/文档 | **通过** | 仅 README、证据文档、发布校验脚本和新增红测；无业务实现改动。`scripts/release.ps1` 属于发布文档口径校验，未改构建或业务行为。 |
| 未触碰 `feat/goodnotes-compose` | **通过** | 远端仍为 `0a9e1457efa7f89cc97388def4b2468527f9a564`；其相对 main 的业务/测试改动不在本 PR diff 中。 |
| 无历史重写痕迹 | **通过（未发现）** | PR 单提交直接基于 main，author/committer 时间一致；PR timeline 未见 force-push 事件。仅凭当前 Git 对象不能 cryptographic 证明历史上从未强推，但未发现 rebase/改写证据。 |
| `main`、tag、Release 不变 | **通过** | `main=681cd26`；`v0.3.1` annotated tag object `647b97c8…` → commit `e909b14d…`；Release v0.3.1 创建/发布/更新时间均早于本 PR，目标仍为 main。 |
| 无敏感文件 | **通过** | diff 无真实笔记、`.env`、`config.json`、API Key 文件、图片/PDF、`artifacts/*.bundle`。红测中的 `sk-stage0-secret` 是明显的合成假 Key。 |
| CI 根因判断 | **通过** | 独立复现 feat `156 passed, 5 skipped, 2 failed`，正是 238/239 字符标题的旧精确文件名断言与 `TITLE_STEM_MAX=60` 冲突；正文完整标题断言通过。 |
| CI 修复最小且未越界 | **有条件通过** | 方案只改 feat 的两处测试断言，不动业务实现；本 PR 未直接修 feat，符合边界。补丁格式有 m2 所述 hunk 计数错误；修正计数后 `git apply --check` 通过。建议方案的“全量 158 passed”未由本次审查独立复跑。 |
| 八条红测与风险对应 | **通过** | 8 个测试方法逐条对应八项风险；风险 4 内部执行 `partial(1/1)` 与 `failed(0/1)`；每条 docstring 均有解除条件。 |
| xfail 原因真实、稳定 | **有条件通过** | 当前 8 条在 `--runxfail` 下均因目标断言失败，连续 3 次常规运行为 8 xfailed；但风险 5 存在 M1 的跨月不稳定性。 |
| CI 仍绿 | **通过** | 本地 `133 passed, 4 skipped, 8 xfailed`；PR head 的 GitHub Ubuntu/Windows 各两项 check 全 SUCCESS。 |
| README 演示页大小/哈希 | **通过** | 按 PR head blob 与工作树分别复算均为 140,042 字节、`b6a8a11d8b6049953680aeed9c43c28311060365051a7ea350bbe641286dca90`。 |
| `release.ps1` 对当前 README 的匹配 | **通过（等价脚本验证）** | 旧正则对 main 第 72 行/当前附件行返回不匹配；新行选择、大小和 64 位 SHA-256 提取均成功。无 `pwsh`，未实跑 PowerShell 脚本。 |
| 测试文件数 13/15/14 | **通过** | `git ls-tree` 实测 main 13、feat 15、PR head 14；README 表述与分支相符。 |
| VERSION 三处一致 | **通过** | README 第 25、63、71 行的当前版本及 `VERSION` 均为 `0.3.1`；运行时 `manifest.APP_VERSION` 也读取到 `0.3.1`。 |
| output/notes 文档口径 | **通过** | README 第 312 行改为“默认重建输入目录；当前正常识别链路尚不写入”，与 `main.py` 的重建默认来源及归档实现一致。 |
| PR 描述与代码一致 | **基本通过** | 三件事、8 条风险、解除条件、`133/4/8` 和遗留说明均能对应；但未披露 M1 的日期依赖，且所述 CI 建议补丁不能按原文直接 `git apply`，修正 hunk 头后可用。 |
| Windows / 桌面 / 打包 | **未验证** | Linux 无法真实验证 DPAPI、文件属性/锁、windnd、注册表/OneDrive、Windows Tk/长路径、PowerShell 5、PyInstaller 和真实 Release zip；GitHub Windows CI 的 pytest、demo、GUI selftest/window smoke 已只读确认成功。 |

### 不变量远端证据

```text
main                         681cd265838a26e2ee7096aaf613dfc574dc6b68
feat/goodnotes-compose       0a9e1457efa7f89cc97388def4b2468527f9a564
fix/stage0-ci-baseline       ead0205da45a2c146d2b9d1ee10974425204834b
tag v0.3.1 annotated object  647b97c8c09cf76de06ebcfc83309621d1d5bbdd
tag v0.3.1 peeled commit     e909b14d1c27028de488fb28884c3dbaeba1221c
```

Release v0.3.1 资产通过 GitHub API 只读核对：`NoteFlow-v0.3.1-win64.zip`，`size=87,568,242`，digest 为 `sha256:733d09829318b0246dc0bde19a355cefbda747ba479676b127a2eed951073ec4`，与 README 一致。本次未下载 87.6 MB 附件，因此这是 Release 元数据核对，不是本地重新计算文件哈希。

---

## 三、CI 修复专项

### 3.1 根因复核

在 `feat/goodnotes-compose@0a9e145` 的独立 worktree、同一隔离 Python 环境中运行全量测试：

```text
2 failed, 156 passed, 5 skipped in 2.97s
```

两个失败均位于 `tests/test_v03_stage6.py::AsciiTitlePairTests`：

1. 238/239 字符标题归档后，POSIX 旧断言要求 `target.stem == title`；实际文件名为约 60 字符前缀加 6 位哈希。
2. 239 字符标题第二次归档时，旧断言要求 `second.name == title + "-2.md"`；实际为截断 stem 再加 `-2`。

`src/organizer.py` 中 feat 新增：

```python
TITLE_STEM_MAX = 60
if not filename_hint and len(base) > TITLE_STEM_MAX:
    base = truncate_filename(base, TITLE_STEM_MAX)
```

失败前 `assertTrue(target.is_file())`、`assertNotEqual(first, second)` 已通过，正文完整标题断言位于失败行之后，因此定向失败本身尚未执行到它。审查另用只读 Python 调用实际归档并检查：238/239 两个标题均写入成功，完整标题均在正文中；第一/第二个 stem 长度分别为 60、62，第二个以 `-2` 结尾，文件名 UTF-8 字节数分别为 63、65。故“新命名策略下的过期断言，而非原子写回归”的判断有充分证据。

### 3.2 最小性与可执行方案

PR 没有直接修改 feat，而是在 `docs/evidence/v04-stage0-ci-baseline.md` 给出两处测试断言替换，符合“不顺手改业务实现、不动 feat”的边界。

- 第一处将 POSIX 完整 stem 相等改为 `len(target.stem) <= TITLE_STEM_MAX + 7`，保留下方完整正文标题、目标存在和唯一性断言。
- 第二处保留文件存在、路径不同、UTF-8 255 字节上限，并检查 stem 不同、以 `-2` 结尾及长度上限。
- 这些阈值在当前实际产物上成立；未改变 Windows 路径预算分支，也未要求回退 60 字符策略。
- **格式问题见 m2**：第二个 hunk 头计数错误，原文不能直接 `git apply`；改为正确计数后 `git apply --check` 返回 0。
- PR/描述所称“建议补丁临时验证：stage6 8 passed；全量 158 passed / 5 skipped / 0 failed”属于作者环境结果。本次为保持只读，未把补丁应用到 feat，因此未独立复跑这两个补丁后数字，标为**未独立验证**。

遗留动作：由 feat 分支负责人应用修正后的测试补丁，并在 feat 自己的 Ubuntu/Windows CI 上复核；本 PR 合并本身不会修复 feat 的 CI。

---

## 四、八条红测逐项核对

| # | 测试 / 风险 | 解除条件 | `--runxfail` 实际原因 | 评价 |
|---|---|---|---|---|
| 1 | `test_mock_done_manifest_does_not_skip_real_import`；mock-done 阻断真实导入 | 已写明：real 不复用 mock/dry-run done，或提供明确重识别路径；应调用一次 `process_source` | `Expected 'process_source' to have been called once. Called 0 times.` | 对应准确；`manifest.already_done` 不区分模式，复现成立。 |
| 2 | `test_same_basename_from_different_sources_does_not_overwrite`；同名不同内容覆盖 | 已写明：核对稳定 source_id/内容，不同来源另存并保留首篇正文 | 两次返回同一路径 `同名笔记.md` | 当前失败正确；`_pick_target` 只比较文件名字段 `source`，不同目录同名来源会互相视为同一来源。 |
| 3 | `test_rearchive_preserves_manual_edit_inside_generated_section`；人工补充丢失 | 已写明：保留正文增改，或覆盖前可恢复合并/备份 | 人工段落重归档后不存在 | 失败正确；现实现只保留思维导图后的 `trailing_lines`。 |
| 4 | `test_watch_retries_partial_and_zero_output_results`；部分/零产出不重试 | 已写明：仅完整 done 且产物有效才注册完成，partial/failed/零产出可重新入队 | `{'partial': False, 'failed': False} != {'partial': True, 'failed': True}` | 两种状态均实际执行；watcher 在 processor 后无条件 `registry.mark`，复现成立。 |
| 5 | `test_monthly_report_excludes_manifests_from_another_vault`；月报混库 | docstring 写明 pages、processing_days、recent_failures 按 vault 过滤 | `7 != 1 : 旧库的 7 页不得计入当前库` | 当前原因正确，但时间不稳定见 M1，处理天数漏断言见 m1。 |
| 6 | `test_index_overview_and_link_refresh_preserve_existing_user_content`；索引/总览/双链无条件写 | 已写明：保留用户内容/未知字段，或覆盖前备份/确认；三个标记均须保留 | `{'index': False, 'overview': False, 'links': False}` | 三个面均覆盖，失败原因正确。 |
| 7 | `test_dpapi_failure_is_not_saved_as_plaintext_with_encrypted_message`；明文回退但 UI 称已加密 | 已写明：不得静默落明文；阻止保存或明确降级，持久化状态与文案一致 | 同时出现“静默保存明文”和“UI 仍声称已加密” | 注入 `_dpapi_protect` 异常，走真实 `AppConfig.save` 与 `_save` 逻辑；未调用真实 DPAPI，窗口未验证。 |
| 8 | `test_mock_pipeline_emits_markdown_to_output_notes`；output/notes 从不产出 | 已写明：恢复产出，或先修改产品契约、默认重建来源和文档，再改为明确“不产出”约定 | `output/notes 应有 Markdown 中间产物，实际为空`；前置 vault 归档有输出 | 对应准确；也明确保留“废弃目录”的产品决策分支。 |

补充：

- 所有方法均使用 `@unittest.expectedFailure`，不是 skip，也没有用宽泛异常捕获把错误伪装成 xfail。
- 专项常规运行连续 3 次均为 `8 xfailed`。
- 风险 5 的时间依赖是稳定性缺陷，不改变“2026-12-29 当前确实复现混库”的事实。

---

## 五、文档与脚本复算

### 5.1 实测值

| 项目 | 仓库实际值 | PR 文档值 | 结果 |
|---|---|---|---|
| `docs/demo/index.html` PR head blob | 140,042 字节 | 140,042 | 一致 |
| 同上 SHA-256（blob 与工作树） | `b6a8a11d8b6049953680aeed9c43c28311060365051a7ea350bbe641286dca90` | 同左 | 一致 |
| `deliverables/demo-index.html` | 140,042 字节；同一 SHA-256 | 证据文档称同源一致 | 一致 |
| `deliverables/NoteFlow-v0.3.0-demo.zip` | 67,337 字节；`ec23a2d14d0a890387c80cfd45cb8b1ec6fcb3ca6bf559c6210a71ef8be73b56` | 同左 | 一致 |
| 测试文件数 main / feat / head | 13 / 15 / 14 | 13 / 15 / 14 | 一致 |
| `VERSION` | `0.3.1`（6 字节，含 LF） | `0.3.1` | 一致 |
| README 当前版本三处 | 第 25、63、71 行均为 `0.3.1` | `0.3.1` | 一致 |
| Release zip 大小 / digest | API：87,568,242；`733d0982…73ec4` | 同左 | 元数据一致；附件未下载复算 |

演示页复算使用 `git show <head>:docs/demo/index.html | wc -c/sha256sum` 与工作树 `wc -c/sha256sum` 双路径，二者一致，不存在 CRLF 工作树值与 blob/LF 值混用。

历史交付报告和历史证据中仍保留 `139,460 / 74f926ef…` 等旧快照；它们不是本次 README 当前值，未据此列为问题。`docs/项目说明.md` 明确是“v0.3.0 交付态”，其中 v0.3.0 也属于历史快照。

### 5.2 `release.ps1` 正则实跑（等价语义）

环境无 `pwsh`/`powershell`，因此用 Python 按脚本中的 .NET 正则语义对实际 UTF-8 README 执行等价匹配：

```text
附件信息所在行：PR head README 第 72 行（main 同为第 72 行；演示页在第 74 行）
旧 blockPattern：False
新 readmeLine 选择：True
新 sizeMatch：87,568,242
新 hashMatch：733d09829318b0246dc0bde19a355cefbda747ba479676b127a2eed951073ec4
hash 长度：64
README 当前版本声明：0.3.1
VERSION：0.3.1
```

旧正则要求 `SHA-256\s*\|\s*``hex```，而当前表格是“大小；SHA-256 `hex`） |”，且旧大小正则寻找不存在的 `大小 |` 列，因此根因判断正确。新逻辑按包含附件名和 `SHA-256` 的整行取值，能匹配当前布局；哈希失败时也会明确记为未登记并使校验失败。

**限制：** 这不是 PowerShell 运行时测试，未验证 Windows PowerShell 5 的字符串/数组行为、`Get-FileHash`、`Expand-Archive`、包内结构及退出码；需 Windows 或 `pwsh` 实跑。

---

## 六、问题清单

### Blocker

无。

### Major

#### M1. 风险 5 红测依赖真实当前日期，跨月后会意外 XPASS

- 位置：
  - [tests/test_v04_stage0_red.py:135](https://github.com/XueJunHong-X/NoteFlow/blob/ead0205da45a2c146d2b9d1ee10974425204834b/tests/test_v04_stage0_red.py#L135)（固定 `started_at`）
  - [tests/test_v04_stage0_red.py:313-320](https://github.com/XueJunHong-X/NoteFlow/blob/ead0205da45a2c146d2b9d1ee10974425204834b/tests/test_v04_stage0_red.py#L313-L320)（固定查询 `2026-12`）
- 相关实现：`src/manifest.py:130` 总是写入 `finished_at=datetime.now()`；`src/report.py:284-285` 优先读取 `finished_at`，页数、处理天数和失败记录均按查询月份过滤。
- 证据：
  - 当前真实时间为 2026-12-29，旧清单计入 2026-12，测试以 `7 != 1` 失败并被 xfail，符合预期。
  - 在独立临时进程中仅将 `src.manifest.datetime` 注入为 `2027-01-15`，再执行同一测试方法，测试体不再抛出 AssertionError：旧清单退出 2026-12 统计，页数回退到当前笔记的 1，`recent_failures=[]`。在 unittest 语义下这会成为 unexpected success；`--runxfail` 时则会显示该用例通过而非预期的 8 failed。
- 影响：该红测不能持续复现“月报混库”，且距 2027-01 仅数天；违反“稳定复现预期原因”的阶段 0 目标。默认未配置 `xfail_strict` 时，全量 pytest 可能只显示 XPASS 而不立即变红，因此更容易被忽略。
- 建议：只在测试侧固定时钟或清单日期。例如在 helper/该用例写入清单时 patch `src.manifest.datetime.now()` 为 `2026-12-29T09:00:00`，或写完后将测试 JSON 的 `finished_at` 也显式固定为同一日期；无需为此修改生产实现。修复后分别用 2026-12 和次月时钟验证：前者必须因混库断言失败，后者在冻结写入时钟后仍必须失败。

### Minor

#### m1. 风险 5 的解除条件包含 `processing_days`，但测试没有断言它

- 位置：[tests/test_v04_stage0_red.py:284-286](https://github.com/XueJunHong-X/NoteFlow/blob/ead0205da45a2c146d2b9d1ee10974425204834b/tests/test_v04_stage0_red.py#L284-L286)、[tests/test_v04_stage0_red.py:319-320](https://github.com/XueJunHong-X/NoteFlow/blob/ead0205da45a2c146d2b9d1ee10974425204834b/tests/test_v04_stage0_red.py#L319-L320)
- 证据：docstring 和证据文档第 74 行均要求 `pages_ok`、`processing_days`、`recent_failures` 不混入；实际只断言 `kpi.pages` 与 `recent_failures`。`src/report.py:428-432` 确实将所有当月清单日期加入 `processing_days`。当前笔记 created 为 2026-12-03，旧清单 started/finished 为 2026-12-29，因此正确过滤后 `processing_days` 应为 1，未过滤时为 2。
- 影响：未来若只修页数和失败记录，遗漏处理天数，移除 xfail 后测试仍可能转绿，解除条件未被完整验收。
- 建议：与 M1 一起固定清单时间，并增加：

```python
self.assertEqual(data["kpi"]["processing_days"], 1, "旧库处理天数不得计入当前库")
```

#### m2. CI 建议补丁第二个 hunk 的行数标错，原文无法直接应用

- 位置：[docs/evidence/v04-stage0-ci-baseline.md:38](https://github.com/XueJunHong-X/NoteFlow/blob/ead0205da45a2c146d2b9d1ee10974425204834b/docs/evidence/v04-stage0-ci-baseline.md#L38)
- 证据：原文为 `@@ -153,14 +155,16 @@`；对应 feat 文件实际旧 hunk 为 12 行，替换后新 hunk 为 14 行，起始行 153/155 正确。将文档 diff 加上标准 `---/+++` 文件头后，在 `feat@0a9e145` 执行 `git apply --check` 返回 128：`错误：补丁在第 31 行损坏`。加 `--recount`，或把头改为 `@@ -153,12 +155,14 @@` 后，`git apply --check` 返回 0。
- 影响：根因和替换逻辑正确，但后续负责人不能按文档原样直接应用补丁，削弱“可执行方案”的交付完整性；不影响 PR 代码运行。
- 建议：重新生成并粘贴可直接 `git apply` 的 diff，或修正上述 hunk 头；提交 feat 前仍应在 feat 分支复跑测试及 Windows CI。

### Nit

无。

---

## 七、测试命令与原始结果摘录

### 7.1 环境

- Linux，Python 3.13.5。
- 独立 venv：`/tmp/noteflow-pr2-venv`。
- 安装：`python -m pip install -r requirements.txt pytest`。
- pytest 9.1.1；依赖按 `requirements.txt` 安装。
- 测试 worktree：`/tmp/noteflow-pr2-ead0205`，HEAD 为 `ead0205`。

首次误用未安装项目依赖的宿主 Python，出现 `watchdog`、`pymupdf` 收集错误；该次结果已作废，未作为 PR 测试结论。下列数字全部来自安装依赖后的隔离 venv。

### 7.2 全量测试

命令：

```bash
cd /tmp/noteflow-pr2-ead0205
/tmp/noteflow-pr2-venv/bin/python -m pytest
```

原始摘要：

```text
tests/test_v04_stage0_red.py xxxxxxxx                                    [100%]

================== 133 passed, 4 skipped, 8 xfailed in 4.49s ===================
```

`python -m pytest -q` 同样得到：

```text
133 passed, 4 skipped, 8 xfailed in 4.42s
```

`unittest` 交叉验证：

```bash
/tmp/noteflow-pr2-venv/bin/python -m unittest discover -s tests -p 'test_*.py'
```

```text
Ran 145 tests in 3.772s

OK (skipped=4, expected failures=8)
```

### 7.3 八条红测 verbose

```bash
/tmp/noteflow-pr2-venv/bin/python -m pytest tests/test_v04_stage0_red.py -vv -rs
```

```text
collected 8 items

...test_dpapi_failure... XFAIL
...test_index_overview_and_link_refresh... XFAIL
...test_mock_done_manifest... XFAIL
...test_mock_pipeline... XFAIL
...test_monthly_report... XFAIL
...test_rearchive... XFAIL
...test_same_basename... XFAIL
...test_watch_retries... XFAIL

8 xfailed in 2.32s
```

`--runxfail` 结果为 `8 failed in 2.26s`，每个失败均对应第四节列出的目标断言，而不是 fixture 导入、文件缺失或权限异常。专项常规测试重复 3 次均为 `8 xfailed`。

### 7.4 feat CI 基线复现

```bash
cd /tmp/noteflow-feat-0a9e145
/tmp/noteflow-pr2-venv/bin/python -m pytest
```

```text
FAILED tests/test_v03_stage6.py::AsciiTitlePairTests::test_239_char_title_sequence_suffix_still_writable
FAILED tests/test_v03_stage6.py::AsciiTitlePairTests::test_ascii_238_and_239_char_titles_both_archive
2 failed, 156 passed, 5 skipped in 2.97s
```

### 7.5 GitHub Actions（只读）

PR head `ead0205` 的 run `52527578995` 及前一次 head/事件 run `52527153656` 均成功。当前 head run：

- Windows · Python 3.12：SUCCESS；日志 `135 passed, 2 skipped, 8 xfailed in 10.71s`。
- Ubuntu · Python 3.12：SUCCESS；日志 `133 passed, 4 skipped, 8 xfailed in 7.47s`。
- 两端 offline demo、GUI logic selftest 成功；Windows GUI window smoke 输出 `GUI_WINDOW_SMOKE=PASS`。

---

## 八、PR 描述核对与未验证项

### 已只读核对

- PR 仍为 OPEN，源/目标分支和 head SHA 与要求一致；描述明确“只做三件事、未改 src、未动 feat/tag/Release、保持 open 不合并”。
- 8 条风险及解除条件与测试/证据文档对应。
- `133 passed / 4 skipped / 8 xfailed` 与本地 Linux 和 GitHub Ubuntu 一致。
- `git diff --check` 无输出；本报告未发现 whitespace error。
- Release 保留旧大小/哈希的说明与 API 元数据一致。

### 未独立验证或受环境限制

1. **PowerShell / Windows 发布链：** 无 `pwsh`，未实跑 `release.ps1`、`build.ps1`；未验证 PowerShell 5、真实 zip、包内 `VERSION.txt`/`latest.json`、Expand-Archive、退出码和 Release 附件重算。
2. **Windows 专有行为：** 真实 DPAPI 加解密及失败 UI、`attrib`、`msvcrt` 文件锁、`windnd`、注册表/OneDrive、Windows Tk 窗口与长路径均未在本 Linux 环境操作。GitHub Windows CI 的自动测试和窗口 smoke 不等同于全部实机场景。
3. **feat 补丁后全量结果：** 未把建议补丁应用到 feat，故作者所述 stage6 `8 passed`、全量 `158 passed / 5 skipped / 0 failed` 未由本次独立复跑；只验证了基线失败、补丁可应用性和新断言的实际文件名值。
4. **Release 附件内容：** 未下载 87,568,242 字节 zip，未重新计算其 SHA-256；只核对了 Release API 的 size/digest 与 README。
5. **历史强推的绝对证明：** 未见 force-push/rebase 证据，main/tag/Release 当前值也未变，但无法仅靠当前对象证明远端历史上从未发生过被后续事件掩盖的强推。
6. **未执行作者额外声明的全部 smoke：** 本次未重复运行 `demo.py --mock --clean` 和 `gui.py --selftest`；这两项由 PR 描述、证据文档及 GitHub Actions 成功步骤支持，不将其写成本次本地实跑结果。

---

## 九、进度看板

| 阶段 0 事项 | 状态 | 说明 / 下一步 |
|---|---|---|
| 冻结 main 基线、确认 CI 失败 | **完成** | 已独立复现 feat 2 failed，并确认是长标题命名策略与旧断言冲突。 |
| 给出 feat 最小修复方案 | **基本完成** | 方案边界和断言合理；修正 m2 的 hunk 计数后交由 feat 负责人应用。 |
| 修复 feat CI | **待办，不属于本 PR 直接改动** | 需在 `feat/goodnotes-compose` 另行修改并经 Ubuntu/Windows CI；本 PR 合并不会改变 feat。 |
| 建立八条风险红测 | **完成，需稳定性修补** | 8 条均存在且当前因正确原因 xfail；M1 固定时间后才算长期稳定，m1 补齐处理天数契约。 |
| 文档口径校正 | **完成** | 演示页、测试计数、VERSION、output/notes 与 release 正则均已核对；m2 修正 CI 证据补丁格式。 |
| 八项业务风险修复 | **未开始 / 后续阶段** | 符合阶段 0 边界；后续逐项移除 expectedFailure 并转常规回归。 |
| `output/notes` 产品决策 | **阻塞决策** | 恢复 Markdown 产出，或正式废弃目录并调整 `--rebuild-vault` 默认来源、契约和文档。 |
| Windows/Release 实证 | **待 Windows 证据** | 实跑 PowerShell 发布校验、DPAPI/文件锁/长路径/打包等项目；必要时重算 Release 附件。 |
| PR 合并 | **未合并** | 保持 open；建议先处理 M1，再由维护者决定是否合并。 |

---

## 十、交付与复核信息

- 本报告原始路径：`/home/trae/noteflow-pr2-review/20261229/NoteFlow-PR2-代码审查-2026-12-29.md`
- 指定 `/workspace` 副本：`/workspace/NoteFlow-PR2-代码审查-2026-12-29.md`
- workspace 内预览副本：`deliverables/NoteFlow-PR2-代码审查-2026-12-29.md`
- 审查期间未对 `/workspace/NoteFlow-nt3kqdy0` 的受版本控制文件做任何编辑；主工作树仍在 `trae/agent-32bc76efaff26bc8` 分支，HEAD 为 `681cd26`。测试产生的缓存/`__pycache__` 不属于源码修改，未提交。
