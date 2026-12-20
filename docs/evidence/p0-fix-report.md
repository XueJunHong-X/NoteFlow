# NoteFlow v0.3.0 P0 阻塞修复报告

- 执行日期：2026-12-21
- 分支：`release/0.3.0`
- 基线：`1c3d3c1fddea83b2e4ab31a01dcf2c1d2f624f9d`（其父为 `a507d069d0e2a3a27133553118527a0d86efc7a9`）
- 最终历史中的主体修复提交：`36801843e64d361d9f01536ad97a62eeb403f2c0`（代码、测试、运行证据与本报告初版）。`7928af0…` 是补入报告前的本地临时 SHA，amend 后不在最终历史中。
- 最终 HEAD：以 `release/0.3.0` 分支 ref 和外部交付回执为准（报告文件不能内嵌包含自身的提交 SHA）。
- 提交主题：`fix(v0.3): 修复 P0 写入、契约、重建与交付阻塞`
- 历史：未 rebase，未改动 `1c3d3c1` 及更早提交的日期，未删除 11–15 的提交；原 `main` 与 v0.1.x tag/Release 未动。本地新提交在交付前补入本报告时曾 amend 一次，未推送，也未触及任何旧提交；此后的交付说明使用新提交追加。
- 工作区：提交后仅用户上传的 `.attachments/` 未跟踪；`.venv/`、`output/` 均被忽略，未提交。

## 总结

| 项 | 结论 | 实际证据 |
|---|---|---|
| D1 Windows 原子写 PermissionError(13) | 已实现有限指数退避、可选抖动、中文耗尽错误；原文件保留、临时文件清理 | `tests/test_storage.py` 新增 3 例；`pytest-linux.log`；`storage-concurrency.log` 连跑 10 次 |
| D2 `pages[].confidence` | 选择明确不支持：新记录 `"unsupported"`；历史数值/null 保留；mock 不再写 0.5 | `contracts.py`、`main.py`、`demo.py`、`report.py`、`review_view.py`；两份 demo 与 CLI 清单断言通过 |
| D3 `--rebuild-vault` 空目录 0/0 | 区分空输入、全部失败、部分成功；退出码 3/1/0，目录不存在仍为 2 | `test_v03_p0.py`；`rebuild-vault-linux.log`：empty=3、2/2=0、0/2=1 |
| D4 CI | 新增 Windows + Ubuntu、Python 3.12 的 pytest、demo、GUI 逻辑与窗口冒烟 | `.github/workflows/ci.yml`；PyYAML 解析通过；GitHub 实际运行待推送后确认 |
| D5 个人路径硬编码 | 移除桌面默认工作区和清理黑名单个人路径；额外保护根改为环境变量；图标部署路径去硬编码 | `appconfig.py`、`cleanup.py`、`config.py`、`assets/icon/make_icon.py`；当前工作树 `git grep` 无相关个人字面量 |
| D6 误提交 bundle | 当前 release 树原本无跟踪 bundle；已补 `artifacts/`、`*.bundle`，未重写其他分支/历史 | `git ls-files` 基线与提交均为 0；`git check-ignore` 通过 |
| T2 全量回归 | **106 passed，2 skipped，0 failed**；基线 92 passed + 2 skipped，新增 14 例 | `docs/evidence/pytest-linux.log`；Python 3.13.5 / Linux |
| demo 与 CLI | `python demo.py --mock --clean` 退出 0，2 成功；CLI `--once --mock` 首次 1 成功、二次 sha256 去重跳过 | `demo-mock-linux.log`、`cli-once-linux.log`、`manifest-confidence-linux.log` |
| 版本统一 | `VERSION=0.3.0`；README、项目说明、构建/发布示例一致；清单 `app_version=0.3.0` | `manifest.APP_VERSION` 断言通过；无已跟踪 VERSION.txt，包内文件由 `build.ps1` 生成 |
| push | **未成功**：无 GitHub 用户名/凭据，exit 128；仅尝试一次，未使用 token、未推 main | 见下文推送命令 |
| bundle | `release-0.3.0-p0.bundle` 含 `main` 与 `release/0.3.0`，完整历史；最终 SHA 见外部交付回执 | 每次重建后均执行 `git bundle verify` 与实际 clone，核对 HEAD、VERSION、CI/证据文件 |

## 逐项文件清单与实现说明

### D1 原子写重试

文件：

- `src/storage.py`：新增 `WriteRetryPolicy`、进程级配置、`configure_write_retries_from_settings()`、`_replace_with_retry()`；`atomic_write_text()` 仅对 `os.replace` 阶段的 `PermissionError` 重试。
- `config.py`：新增 `write_replace_retries`、`write_retry_base_delay`、`write_retry_max_delay`、`write_retry_jitter` 与环境变量读取。
- `main.py`、`demo.py`、`src/controller.py`、`src/organizer.py`：在各自准备入口应用配置。
- `src/controller.py`：将“重试耗尽”的 PermissionError 转成明确的占用处理建议。
- `tests/test_storage.py`：新增“前 5 次失败第 6 次成功”“持续失败保留原文”“非 PermissionError 不重试”3 例；保留原有并发、fsync、JSON 测试。

默认：首次替换失败后最多额外重试 5 次；基础延迟 0.05 秒、上限 0.4 秒、启用抖动。耗尽后抛出带 errno 13、目标路径和关闭占用程序建议的 `PermissionError`，异常链保留原始错误。写临时文件、flush/fsync 错误仍立即失败，不改变其语义。

验证命令：

```bash
.venv/bin/python -m pytest tests/test_storage.py -q
for i in $(seq 1 10); do .venv/bin/python -m pytest tests/test_storage.py -q; done
```

结果：单文件 **14 passed**；连续 10 轮均 PASS（每轮含 8 线程并发写同一文件用例）。真实 Windows 文件占用未验证。

### D2 confidence 真实性

文件：

- `src/contracts.py`：新增 `CONFIDENCE_UNSUPPORTED`；`PageRecord.confidence` 默认 `"unsupported"`；反序列化保留历史数值、显式 `null` 和 `unsupported`。
- `main.py`：真实页、CLI mock 页、失败页都使用同一默认语义；CLI mock 的 `model` 改为 `offline-sample`，不再显示未调用的 `qwen-vl-max`。
- `demo.py`：删除 `MOCK_CONFIDENCE=0.5`；新页明确 `unsupported`，终端提示不再声称有占位数值。
- `src/report.py`：历史真实数值仍计算；历史 mock 清单的 0.5 不进入均值；新增 `confidence_status=available/unsupported/no_data`，按所选月份统计。
- `src/ui/review_view.py`、`docs/项目说明.md`、`README.md`：显示/说明“不支持”和“暂无数据”。
- `tests/test_v03_p0.py`：默认值、旧 null、数值、unsupported、manifest 落盘、历史 mock 排除共 6 个相关断言场景。

没有声称模型支持置信度，也没有伪造真实识别数值。旧清单不迁移、不改写。

验证命令与结果：

```bash
.venv/bin/python demo.py --mock --clean --out /tmp/noteflow-p0-demo
.venv/bin/python - <<'PY'
# 读取 /tmp/noteflow-p0-demo/manifests/*.json 并断言：
# app_version=0.3.0, recognition_mode=mock,
# pages[].confidence=unsupported, pages[].model=offline-sample
PY
```

结果：demo 2/2 页成功；两份清单及 CLI mock 清单断言全部 PASS。

### D3 rebuild-vault

文件：

- `src/organizer.py`：新增 `RebuildResult(list[Path])`，保留列表兼容性并携带 `total/failed/updated/empty_input/all_failed`；输入只扫描一次，空目录与全失败分别记录不同日志。
- `main.py`：按结果返回退出码并输出中文提示；部分成功给出成功/总数和失败明细。
- `tests/test_v03_p0.py`：空输入、目录不存在、2/2 成功、全失败、1/2 部分失败及 CLI 返回码。

退出码：

| 场景 | 退出码 |
|---|---:|
| 至少一篇成功（允许部分失败） | 0 |
| 有输入但全部失败 | 1 |
| 来源目录存在但没有 Markdown | 3 |
| 来源目录不存在 | 2 |

验证结果：

```text
empty:      EMPTY_EXIT=3，含“未找到可重建的笔记”
two notes:  TWO_EXIT=0，2/2 篇成功
all failed: ALL_FAILED_EXIT=1，0/2 篇成功，failures.jsonl 有明细
```

全失败场景通过 mock `archive_note` 注入 OSError；真实损坏文件的端到端失败未单独构造，但原异常处理路径未改变。

### D4 CI

新增 `.github/workflows/ci.yml`：

- `windows-latest` / Python 3.12；
- `ubuntu-latest` / Python 3.12；
- 两平台均安装 `requirements.txt` + pytest，运行 `python -m pytest -q`；
- 运行 `python demo.py --mock --clean`；
- 运行 `python gui.py --selftest`（业务逻辑自检，不导入 tkinter）；
- Windows 直接创建/更新/销毁真实 Tk 主窗口；Ubuntu 安装 Xvfb 后执行同一窗口冒烟。

本地只用 PyYAML 验证了 YAML 解析与矩阵；未在 GitHub Actions 实际运行，不能声称 CI 已通过。

### D5 路径去个人化

文件：

- `src/appconfig.py`：删除 `PREFERRED_WORKSPACE` 个人 D 盘常量；桌面默认改为 `~/Documents/NoteFlow`；保留 `NOTEFLOW_WORKSPACE`，并兼容旧 `NOTEFLOW_PREFERRED_WORKSPACE`；失效旧路径回退到用户目录，`repaired` 中文提示包含环境变量/设置入口。
- `src/cleanup.py`：删除固定的 `D:\NoteFlow-Demo`、`E:\NoteFlow-参赛材料` 拒绝根；真实 vault/output/cleanup 目录仍自动保护。
- `config.py`：新增 `NOTEFLOW_CLEANUP_PROTECTED_ROOTS`，按 `os.pathsep` 解析额外保护目录。
- `assets/icon/make_icon.py`：删除固定部署目录；只有设置 `NOTEFLOW_DEPLOY_ICON_DIR` 才复制图标。
- `docs/v0.3-*.md`：仅脱敏基线证据中的个人字面量，不改历史提交。

验证：默认路径、环境变量覆盖、保护根进入 `_deny_roots()`、`to_settings()` 保留写重试环境变量均有测试；当前工作树 `git grep` 无 `Trae Work`、`files/efficiency`、`NoteFlow-Demo`、`NoteFlow-参赛材料` 字面量（历史提交未改写）。

### D6 bundle 与 .gitignore

- `release/0.3.0` 基线和提交树中 `git ls-files` 的 bundle 数量均为 0，因此没有执行 `git rm`，也没有重写其他分支或历史。
- `.gitignore` 新增 `artifacts/`、`*.bundle`；`git check-ignore -v artifacts/release.bundle test.bundle` 均命中。
- 为交付测试证据，增加 `*.log` 与 `!docs/evidence/*.log` 的精确例外。

### 版本统一

- `VERSION`：`0.3.0`。
- `README.md`：当前版本、版本源表格、zip 示例与 v0.3 P0 说明。
- `docs/项目说明.md`：当前版本、分支、confidence 与 rebuild 口径。
- `build.ps1`、`scripts/release.ps1`：显式版本示例改为 0.3.0；脚本实际仍从 `VERSION` 读取/校验。
- 仓库没有已跟踪的 `VERSION.txt`；`build.ps1` 在打包时生成 `NoteFlow/VERSION.txt`，未在 Windows 实跑。
- `src/manifest.py` 的 `APP_VERSION` 动态读取 `VERSION`，实测为 0.3.0。
- 历史阶段报告与旧测试 fixture 中的 0.2.x 未作为当前版本声明改写；未创建 tag/Release。

## 完整测试数字

基线（提交前）：

```text
92 passed, 2 skipped in 1.93s
```

修复后最终：

```text
106 passed, 2 skipped, 0 failed in 1.96s
```

新增 14 例：storage 3 例 + `tests/test_v03_p0.py` 11 个测试方法；没有删除原有测试。2 个 skip 是既有 Windows 专用清理用例，不是本轮新增跳过。

其他命令：

- `python -m compileall ...`：PASS。
- `git diff --cached --check` / 提交前 `git diff --check`：PASS。
- CI YAML PyYAML：PASS。
- `gui.py --selftest`：Linux 退出 0，2 篇 mock 笔记成功；不是真实窗口验证。
- `demo.py --mock`：退出 0。
- CLI `--once --mock`：两次均退出 0，第二次跳过 1 个未变化文件。

## push 状态与后续命令

实际尝试：

```bash
GIT_TERMINAL_PROMPT=0 git push origin release/0.3.0
```

结果：

```text
exit 128
fatal: could not read Username for 'https://github.com': terminal prompts disabled
```

未重试、未使用聊天中的 token、未推 main。有凭据的执行者可在自己的终端运行：

```bash
git push origin release/0.3.0
```

若从 bundle 恢复（建议显式指定分支，因为源 bundle 未设置默认 HEAD）：

```bash
git clone --branch release/0.3.0 release-0.3.0-p0.bundle NoteFlow-p0
cd NoteFlow-p0
git remote set-url origin https://github.com/XueJunHong-X/NoteFlow.git
git push origin release/0.3.0
```

不要强推，不要推 main，不要创建 tag/Release。

### bundle 制作与校验记录

当前工作仓库是 shallow clone。第一次直接从该仓库创建的 bundle 虽通过
`git bundle verify`，实际 clone 时却缺少 `main` 的父对象 `2954a567…`，因此已删除重建，
没有作为交付物保留。随后以原始完整 `release-0.3.0.bundle` 克隆出完整临时仓库，
仅 fetch 本次 `release/0.3.0` 新提交并重新打包。

最终结果（以外部交付回执中的最终 HEAD/SHA-256 为准）：

```text
refs/heads/main             87b84c1a5cb99fc42bc89103524aa23f9ff90dff
refs/heads/release/0.3.0    见外部交付回执
git bundle verify           可以，记录一个完整历史
git clone --branch ...      PASS，HEAD 与 VERSION=0.3.0、CI/证据文件均存在
```

## 未验证项 / 待补证据

1. Windows 真实文件占用（Obsidian/编辑器/杀软）与 errno 13 恢复；目前是 Linux 上 mock `os.replace`。
2. Windows 长路径、DPAPI、attrib、msvcrt、windnd、注册表、托盘/通知与真实 Tk 拖放。
3. GitHub Actions 两个平台的实际运行结果；CI YAML 只完成本地解析。
4. Windows PowerShell 语法、PyInstaller 打包、zip/`VERSION.txt`/`latest.json`/发布校验。
5. 真实付费模型返回与 API 错误路径；本轮没有使用 API Key，也没有产生模型费用。

待补位置：`docs/evidence/windows-validation-pending.md`。Windows 实机/CI 日志取得后应追加，不应把本报告的 Linux 数字解释为 Windows 已通过。
