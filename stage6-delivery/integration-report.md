# NoteFlow v0.3.0 第 6 阶段「联调/CI」集成报告

- 日期：2026-12-21（Asia/Shanghai）
- 分支：`release/0.3.0`（基线 `908fd17`）
- **最终 commit SHA：`032d74e774832f12fee61881734e4f10dea2d140`**（`032d74e`）
- 运行环境：Linux 6.18.5、Python 3.13.5（venv，依赖 `requirements.txt` + pytest/playwright/pyyaml/actionlint-py）、Chrome 157 headless（`/opt/google/chrome/chrome`）
- 红线遵守：未推 `main`、未建 tag/Release、未 force、未 rebase、未改历史提交日期

## 提交清单（基线 `908fd17` 之上，共 4 个）

| SHA | 说明 |
|---|---|
| `bfe4e31` | fix(storage): 原子写临时文件改用固定短前缀，修复超长目标名的 Errno 36 |
| `b0851ef` | fix(markdown): 文件名限长同时按 UTF-16 码元与 UTF-8 字节，修复 POSIX 超长中文标题 |
| `de4691e` | test(v0.3): 第 6 阶段缺陷回归 8 用例 + 联调/CI 证据日志 |
| `032d74e` | docs(evidence): 第 6 阶段推送尝试记录（无凭据失败，保留 bundle 与命令） |

## 两个缺陷的修复方式与测试

### 缺陷 1：临时文件名超长（阶段 5 复现 `OSError [Errno 36]`）

- 现象：单图归档 ASCII 标题 239 字符时，`storage.atomic_write_text` 用 `mkstemp(prefix=f".{target.name}.")`
  生成约 256 字符临时名，超过 POSIX 255 字节 / Windows 255 UTF-16 单目录项上限。
- 修复（`src/storage.py`）：临时前缀改为固定短前缀 `TEMP_PREFIX=".nf-"`，不再继承完整目标文件名；
  原子写语义（临时文件 + `os.replace` + fsync）与 D1 的 `PermissionError` 退避重试完全保留。
- 测试（`tests/test_v03_stage6.py`，全过）：
  - `test_atomic_write_temp_prefix_is_fixed_and_short`：mkstemp 前缀固定短小、不含目标名；
  - `test_atomic_write_survives_242_char_target_name`：242 字符目标名原子写成功、无临时残留；
  - `test_ascii_238_and_239_char_titles_both_archive`：**238/239 对拍**均归档成功、标题完整；
  - `test_239_char_title_sequence_suffix_still_writable`：同名加 `-2` 序号（245 字符）仍可写。

### 缺陷 2：POSIX 超长中文标题（UTF-16 达标但 UTF-8 字节超限）

- 现象：`"超长中文标题"*17`（102 字符 / UTF-8 306 字节）按 UTF-16 限到 240 码元内，
  但超过 ext4 255 字节单目录项上限，Linux 归档触发 Errno 36。
- 修复（`src/markdown_gen.py`）：`_fit_component` 同时按两个上限取 min 限长——
  Windows UTF-16 码元（`MAX_FILENAME_LENGTH=240`）与 POSIX UTF-8 字节（新增 `MAX_FILENAME_BYTES=240`，
  给 `.md` 与序号留余量）；截断预留 7 单位哈希预算并追加原名 6 位 SHA1 哈希防碰撞；
  对重复 `sanitize_filename` 幂等（目录组件会被二次清洗）；截断只影响文件名，
  frontmatter 与正文标题始终完整保留。
- 测试（`tests/test_v03_stage6.py`，全过）：
  - `test_306_byte_chinese_title_archives_with_full_title`：306 字节中文标题归档成功、文件名 ≤ 240 字节、标题完整；
  - `test_mixed_cjk_ascii_title_archives`：中英混合超长标题（>306 字节）成功；
  - `test_fit_component_is_idempotent_and_hash_marked`：幂等 + 6 位十六进制哈希结尾（中文/ASCII 均验证）；
  - `test_distinct_long_titles_sharing_prefix_get_distinct_files`：共享长前缀的不同标题不互相覆盖。
- 连带回归：`tests/test_v02_stage6.py::CourseIndexPathTests`（D-4 超长课程名索引哈希截断）在修复过程中
  一度失效，已通过「截断预留哈希预算」方案修复并通过。

## 联调与验证结果（全部有日志，位于仓库 `docs/evidence/stage6-*` 与共享盘 `stage6-logs/`）

| 场景 | 结果 |
|---|---|
| `python demo.py --mock --clean` | 退出 0；2 页成功 0 失败；课程索引、课程总览、Mermaid 思维导图（内嵌笔记）生成 |
| `--refresh-links` 两次 | 第一次 2/2 篇有变化、第二次 0/2 篇；两次后 vault 摘要逐字节一致（幂等） |
| 失败降级（坏 PNG + 零字节 PDF 混入正常批次） | 正常文件全部归档；`failures.jsonl` 2 条留痕（preprocess/load）；清单 failed 状态正确 |
| `--max-pages 2`（3 页 PDF） | 只产 2 页，清单 `partial total=3 ok=2` |
| 重复投递去重 | 同文件二次 `--once` sha256 跳过；同内容换名复制 `renamed_copy.png` 被去重 |
| `--rebuild-vault` 四态 | 空目录=退出 3；目录不存在=2；正常 2/2=0；全失败 0/2=1 且留痕 |
| 全量 `pytest -q` | **129 passed, 2 skipped, 0 failed**（基线 121 + 新增 8，≥121 达标） |
| storage 并发 10 次 | **10/10 轮全绿**，每轮 14 passed（含 8 线程并发写） |
| HTML 抽查（断网 `file://` headless Chrome） | **42/42 PASS**：六步可点、坏链 4 拒 1 对照（30–42ms）、四失败态、控制台 0 条、pageerror 0 条、无网络请求 |
| 版本与仓库状态 | VERSION=0.3.0 与 README 一致；无 `.env`/`config.json`/Key；跟踪 bundle 数 0；tag v0.1.0–v0.1.2 未动；远端 `main=87b84c1` 未动 |

## CI 状态

- `.github/workflows/ci.yml`：**actionlint 1.7.12 通过（0 问题）**，PyYAML 解析正常（双平台矩阵：windows-latest / ubuntu-latest，Python 3.12）。
- Ubuntu job 步骤本机复刻通过：`pip install -r requirements.txt pytest`、`pytest -q`（129 passed）、
  `demo.py --mock --clean --out <tmp>`（退出 0）、`gui.py --selftest`（退出 0，`ok: true`）。
- 未能完成并如实记录：
  - Xvfb GUI 窗口冒烟：容器无 X server / `xvfb-run` 不可用，未复刻；
  - Windows job 与 GitHub Actions 实跑：**无 Windows 实机与推送凭据，待推送后由 Actions 页面确认**。

## 推送

- 按约束只尝试 1 次：`git push https://github.com/XueJunHong-X/NoteFlow.git release/0.3.0`
  → 失败（`could not read Username for 'https://github.com'`，退出 128，无凭据）。
- 未重试、未使用 token。恢复推送命令（有凭据后执行）：

```bash
git fetch /path/to/release-0.3.0-final.bundle 'refs/heads/*:refs/remotes/final/*'
git checkout -B release/0.3.0 refs/remotes/final/release/0.3.0
git push https://github.com/XueJunHong-X/NoteFlow.git release/0.3.0
# 或在已有仓库：git push origin release/0.3.0
```

## 交付物与 SHA-256（共享盘 `/trae/shared/agv2_b3ed7c6e2cfaf8adc256e587754ddb1149f9c64f/noteflow-v030/`）

| 文件 | SHA-256 |
|---|---|
| `release-0.3.0-final.bundle`（含 main=87b84c1 与 release/0.3.0=032d74e，`git bundle verify` 完整历史） | `1c5cce65ce49cf86402bd22148b0b54546de08ba98c0dc493eb17c93db75e36d` |
| `stage6-logs/stage6-pytest.log` | `b251d10501c0b2c4489f145f7006dfbba8c8b1236fd62e835364b1d0df59a533` |
| `stage6-logs/stage6-storage-concurrency.log` | `fa0e8deb1c49e1b32d5d9a40fe01f3f68fcefc8e7150823889aeec15b469dc76` |
| `stage6-logs/stage6-demo-mock.log` | `ecfd6372c4f0df5a80f8e78115786b25264e1ea2d5e449e67d558f42be73aad9` |
| `stage6-logs/stage6-refresh-links.log` | `a5dc980f276b5e1c92a0da3bacbb735bf93b7a133be025c52c566556883535ad` |
| `stage6-logs/stage6-boundary-cases.log` | `7bd98d97c1e8bdc6f8f31425a018298849600862357b53f6f62219f2285ecb2f` |
| `stage6-logs/stage6-rebuild-vault.log` | `33c8752cdf8c7ffae4ca5900f191615e2880d476e8a10b88f710e0ddd1373261` |
| `stage6-logs/stage6-html-check.log` | `3a8581c48007cdb7f1b547c18a058ac09d463c995011ae8a8cf9d5c52aa82a00` |
| `stage6-logs/stage6-ci-ubuntu-replica.log` | `dd812fdb81e778c10f646564d15abe99110598278b31e106574d8ece303a1ce1` |
| `stage6-logs/stage6-version-privacy.log` | `9392e58914a3c747eb1e106787ea102a868ce50952df44232fb7d50efa3a9078` |
| `stage6-logs/stage6-push-attempt.log` | `b57de95554acf12648cd2bbd8a795c11a5fe1c749c4e08e52ed362de7671e8da` |
| `stage6-logs/stage6-verification-summary.md` | `148f00511f2d5a1de68a75919dde4b59b8093a0631eccf4156f2a67b8dcbb7ec` |

## 未验证项

- Windows 实机：GUI/Tk、DPAPI、注册表、msvcrt、windnd、真实文件占用、PyInstaller 打包与 PowerShell 脚本。
- 真实多模态模型调用（全程 mock / 本地离线）。
- GitHub Actions 实跑（含 Windows job）：无凭据未推送，待推送后确认。
- Xvfb GUI 窗口冒烟（容器无 X server）。
- Chrome 以外的浏览器（Firefox / Safari / 移动端）。
