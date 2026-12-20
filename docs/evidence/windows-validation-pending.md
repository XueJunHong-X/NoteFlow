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
