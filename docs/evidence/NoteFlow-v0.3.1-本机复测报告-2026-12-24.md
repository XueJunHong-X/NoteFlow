# NoteFlow v0.3.1 本机复测报告

**日期**：2026-12-24 ｜ **机器**：本机 `WIN-20230505OQW`（Windows 10 专业版 10.0.19045 build 19045，PowerShell 5.1，git 2.56.1.windows.1）
**被测版本**：Gitee `junhong-xue/NoteFlow` → 分支 `release/0.3.1` @ `8bbe6150f25492fa464a6cef6a3b4b94ba421567`（`VERSION` = `0.3.1`）
**结论**：**全绿，且长路径修复在严格条件下有效**。`pytest` 135 passed / 2 skipped，`gui.py --selftest` `ok: true`，`demo.py --mock` 退出码 0；关键的长路径用例 6/6 通过，本机 `LongPathsEnabled=0`（默认、未改动），不存在“开关开着把问题掩盖掉”的情况。

---

## 1. 源码同步

GitHub 直连在本机不可用，本轮只从 Gitee 拉取（私有仓库，令牌仅出现在 `git fetch` 的 URL 里，未写入任何仓库文件或日志）：

```powershell
git fetch https://gitee.com/junhong-xue/NoteFlow.git release/0.3.1
git checkout -B release/0.3.1 FETCH_HEAD
```

| 核对项 | 期望 | 实测 |
|---|---|---|
| `git rev-parse HEAD` | `8bbe6150f25492fa464a6cef6a3b4b94ba421567` | ✅ 一致 |
| `VERSION` | `0.3.1` | ✅ `0.3.1` |
| 工作树 | 干净 | ✅ `git status --porcelain` 为空 |

复用了上一轮 0.3.0 换机实验留下的工作副本与 `.venv`（Python 3.12.9，watchdog / opencv-python-headless / Pillow / numpy / requests / PyMuPDF 2.3 / Send2Trash / pytest 9.2.0 均在），未重建环境。

本次改动范围（`release/0.3.0..HEAD`）：4 个提交，`src/loader.py`、`src/organizer.py`、`src/preprocessor.py`、`src/manifest.py`、`src/recognizer.py`、`src/storage.py`、`main.py`、`demo.py`、`build.ps1`、CI 工作流，以及新增回归 `tests/test_v031_windows_paths.py`（216 行）。

---

## 2. 关键前提：本机长路径开关的实测状态

交接说明里提到“这台机器的 `LongPathsEnabled` 是开着的，上一轮 129 全绿是被它掩盖的”。实测**与该描述不符**，本机目前就是默认关闭状态，这反而让本轮结果更有说服力：

| 证据 | 结果 |
|---|---|
| `reg query "HKLM\SYSTEM\CurrentControlSet\Control\FileSystem" /v LongPathsEnabled` | `LongPathsEnabled  REG_DWORD  0x0`（**关闭**） |
| git 的绕行开关 `core.longpaths` | 未设置（不构成豁免） |
| 运行时探针：用普通路径逐级创建到 293 字符的目录 | `PLAIN_FAIL len=293 FileNotFoundError winerror=3` —— 普通 API 在 260 字符后确实不可达 |
| 仓库内回归自带断言 | `tests/test_v031_windows_paths.py:151-152` 在 `LongPathsEnabled=0` 时断言“普通路径不可达”，该用例通过 |

**因此没有改注册表、也没有重启**：本机已经是默认（关闭）环境，即验证长路径修复所需的严格条件。`\\?\` 扩展路径这条修复链路在本轮是被真实走到的，而不是被系统开关兜住。

---

## 3. 测试结果

| 命令 | 结果 | 证据 |
|---|---|---|
| `.venv\Scripts\python.exe -m pytest -q` | **135 passed, 2 skipped**（33.21s；连跑两次一致，第二次 24.76s） | `docs/evidence/pytest-v031-local.log` |
| `pytest tests/test_v031_windows_paths.py -v -rs` | **6 passed**（4.14s，无跳过） | `docs/evidence/pytest-v031-local-longpath-only.log` |
| `python gui.py --selftest` | 退出码 **0**，`ok: true`，`elapsed_sec: 1.99`，2 篇笔记落到 `~/Documents/NoteFlow/output/selftest/vault` | `docs/evidence/gui-selftest-v031-local.log` |
| `python demo.py --mock` | 退出码 **0**，2 篇笔记 + `未分类 索引.md` + `课程总览.md` | `docs/evidence/demo-mock-v031-local.log` |

### 3.1 长路径相关用例（v0.3.1 的修复重点）

| 用例 | 覆盖点 | 结果 |
|---|---|---|
| `DeepVaultBudgetTests::test_document_note_and_index_stay_within_budget_and_plain_path_accessible` | 深 vault（>170 字符）叠加 120 字符课程名 + 200 字符标题，笔记与课程索引都不得越过 `PATH_TRUNCATE_THRESHOLD`，且必须能被普通路径访问 | PASSED |
| `DeepVaultBudgetTests::test_single_image_note_in_deep_vault_stays_within_budget` | 单图笔记在深 vault 下的完整路径预算 | PASSED |
| `DeepVaultBudgetTests::test_posix_single_image_keeps_full_stem_without_full_path_budget` | POSIX 下不因 Windows 预算截断单图标题 | PASSED |
| `LongSourceFilePipelineTests::test_over_300_char_image_source_completes_with_manifest_and_digest` | 源图位于 >300 字符目录：判重摘要、`source_id`、mock 跑通、清单 `status=done` 与 `source_sha256` 全对；并断言普通路径不可达（证明走的是扩展路径） | PASSED |
| `LongSourceFilePipelineTests::test_over_280_char_pdf_source_completes_with_manifest_and_digest` | 源 PDF 位于 >280 字符目录：拆页、产出、清单摘要一致 | PASSED |
| `RebuildLogMessageTests::test_zero_failure_rebuild_does_not_reference_missing_failures_log` | 0 失败重建时不再引导用户去看不存在的 `failures.jsonl` | PASSED |

### 3.2 被跳过的 2 条

`tests/test_v02_stage5.py:208`、`:256`，原因均为「需要 POSIX 权限语义且非 root」，与 Windows / 长路径无关，属预期跳过。

---

## 4. 过程中的环境干扰项（非产品缺陷）

1. **沙箱写入受限导致 `gui.py --selftest` 首次挂起**：自检会写 `C:\Users\Administrator\Documents\NoteFlow\output\selftest`，首次在受限沙箱里执行时未立即返回（约 3 分钟后才结束），改为在沙箱外执行后 1.99s 返回 `ok: true`。这是执行环境限制，不是程序行为问题。
2. **git 全局身份为空**：仓库级身份已存在（`XueJunHong-X <502788095@qq.com>`），提交不受影响；未改全局配置。
3. **`git fetch` 末尾出现 `could not lock config file C:/Users/Administrator/.gitconfig` 警告**：同一沙箱写入限制导致 git 无法记录 provider 探测结果，属提示性告警，`FETCH_HEAD` 正常落地。

---

## 5. 复现命令

```powershell
git fetch https://gitee.com/junhong-xue/NoteFlow.git release/0.3.1
git checkout -B release/0.3.1 FETCH_HEAD
git rev-parse HEAD        # 8bbe6150f25492fa464a6cef6a3b4b94ba421567
Get-Content .\VERSION     # 0.3.1
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe gui.py --selftest
.venv\Scripts\python.exe demo.py --mock
```

---

## 6. 结论与遗留

- 0.3.1 在默认 `LongPathsEnabled=0` 的 Windows 10 实机上证通过；长路径预算、超长源文件读取、0 失败重建提示三处修复均有用例覆盖并实际通过。
- 仍需人工补的（未纳入本轮自动化）：真实 Obsidian / 编辑器 / 杀软长期占用下的 `PermissionError(13)` 现场恢复、`windnd` 拖拽与三页签交互人工点检、PyInstaller 打包与 `scripts/release.ps1` 全量包校验。
