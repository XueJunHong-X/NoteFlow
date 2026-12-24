# Windows 实机 / GitHub Actions 验证待补

日期：2026-12-21

本目录的 `pytest-linux.log`、`demo-mock-linux.log`、`cli-once-linux.log`、
`rebuild-vault-linux.log`、`storage-concurrency.log` 均为 Linux 容器实际执行结果，
不能替代 Windows 验证。

以下项目尚未在 Windows 实机或已完成的 GitHub Actions 运行中核验：

1. `PermissionError(13)` 的真实文件占用（Obsidian / 编辑器 / 杀毒软件）场景；
   当前仅有 Linux 上模拟 `os.replace` 抛出 `PermissionError` 的单元测试与并发测试。
2. Windows 长路径 `\\?\`、文件属性、DPAPI、`msvcrt`、`windnd`、注册表与托盘/通知行为。
3. `gui.py` 真实 Tk 窗口、拖放及三页签交互；Linux 容器缺少 tkinter，未完成本机窗口检查。
4. `.github/workflows/ci.yml` 的 YAML 已用 PyYAML 解析，但 GitHub 上的 Windows/Ubuntu
   实际运行状态待分支推送后补录；本地没有 GitHub Actions 运行结果。
5. `build.ps1` / `scripts/release.ps1` 的 PowerShell 语法、PyInstaller onedir 打包、
   包内 `VERSION.txt` / `latest.json` 与 zip 校验，未在 Windows 执行。

待补证据建议：Windows `python -m pytest -q`、`python demo.py --mock`、
`python gui.py --selftest`、CI 两个 job 的运行 URL 与结果，以及一次真实占用下的写盘恢复/失败截图或日志。

---

## 2026-12-24 v0.3.1 更新

本机（`LAPTOP-UTH23QQL`，Windows，Python 3.12.10，注册表 `LongPathsEnabled=0` 默认状态）已补做：
- `python -m pytest -q`：`135 passed, 2 skipped`（`pytest-v031-windows.log`）；`python -m unittest discover -s tests`：
  `Ran 137 tests, OK (skipped=2)`（`unittest-v031-windows.log`）。上述两项不含未跟踪、属于其他命名方案的本地残留 `tests/test_naming.py`。
- `python gui.py --selftest` 返回 `ok: true`（`gui-selftest-v031-windows.log`）；`python demo.py --mock` 成功 2 页、失败 0 页
  （`demo-mock-v031-windows.log`）。
- 路径预算与超长源图片/PDF 链路已在默认 `LongPathsEnabled=0` 下复现并加回归（`tests/test_v031_windows_paths.py`）；
  设置页右上角版本标签已用真实 Tk `SettingsDialog` 读取确认 `v0.3.1`（包内 `latest.json` 由 `build.ps1` 从同一 `VERSION` 生成）。

仍未在本机完成或仍需注意：
- `fix/windows-move` 随附的 5 份换机日志（`pytest-windows.log` 等）标注 `git: 10eb3ba` 基线、环境为 `WIN-20230505OQW`；
  该基线在本机默认 `LongPathsEnabled=0` 下复现出 3 个长路径用例失败（本分支已修复）。

  **2026-12-24 订正**：此前把上述失败归因为「原机器环境掩盖了长路径问题」是错的。本机注册表
  `LongPathsEnabled=0x0`（默认关闭）、`core.longpaths` 未设置、293 字符普通路径探针
  `FileNotFoundError winerror=3` 复现，与记录日志时是同一台机、同一开关状态——差异来自基线代码本身，
  不是开关差异。核验方法见 `NoteFlow-v0.3.1-本机复测报告-2026-12-24.md` §2，回归用例为
  `tests/test_v031_windows_paths.py`（6 passed，含 >300 字符源图 / >280 字符源 PDF）。
- 真实 Obsidian/编辑器/杀软长期占用文件的现场恢复、`windnd` 拖拽与三页签人工点击全流程未在本轮做人工操作；
  本机已做真实 Tk 根窗口与 `SettingsDialog` 实例化检查（`app_version()=0.3.1`）。
- 本轮未在本机重跑 PyInstaller 打包与 `scripts/release.ps1` 全量包校验；`latest.json` 的 `version`/`artifact` 生成值已按
  `VERSION=0.3.1` 复核，且 `build-windows.yml` 的 zip/artifact 名改为按 `VERSION` 动态拼接。
