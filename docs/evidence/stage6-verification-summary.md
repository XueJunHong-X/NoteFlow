# NoteFlow v0.3.0 第 6 阶段联调/CI 汇总（Linux 容器）

- 日期：2026-12-21（Asia/Shanghai）
- 分支：`release/0.3.0`（基线 `908fd17`，本阶段修复后 HEAD 见下方提交清单）
- 运行环境：Python 3.13.5（`/workspace/nf-stage6/.venv`，依赖来自 `requirements.txt` + pytest + playwright + pyyaml + actionlint-py）、Linux 6.18.5、Chrome `/opt/google/chrome/chrome`（headless）
- 红线：未推 `main`、未建 tag/Release、未 force、未 rebase、未改历史提交日期

## 本阶段修复的两个缺陷（阶段 5 已复现）

### 缺陷 1：临时文件名超长（`OSError [Errno 36]`）

- 根因：`storage.atomic_write_text` 用 `mkstemp(prefix=f".{target.name}.")`，目标名 242 字符
  （239 字符 ASCII 标题 + `.md`）时生成约 256 字符临时名，超过 POSIX 255 字节 / Windows 255 UTF-16 上限。
- 修复：`src/storage.py` 临时前缀改为固定短前缀 `.nf-`（`TEMP_PREFIX`），不继承目标文件名；
  原子写语义与 D1 的 `PermissionError` 退避重试不变。
- 测试：`tests/test_v03_stage6.py` `TempNamePrefixTests` / `AsciiTitlePairTests` ——
  238/239 字符对拍均归档成功、标题完整、无临时残留；239 字符标题加 `-2` 序号（245 字符）仍可写；
  mkstemp 前缀为固定短前缀。

### 缺陷 2：POSIX 超长中文标题（UTF-16 达标但 UTF-8 超限）

- 根因：`markdown_gen._fit_component` 只按 UTF-16 码元限长（240），`"超长中文标题"*17`
  （102 字符 / UTF-8 306 字节）在 ext4 上超过 255 字节单目录项上限。
- 修复：`src/markdown_gen.py` 同时按 UTF-16 码元（`MAX_FILENAME_LENGTH=240`）与 UTF-8 字节
  （`MAX_FILENAME_BYTES=240`，给 `.md` 与序号留余量）取 min 限长；截断预留 7 单位哈希预算并
  追加原名 6 位 SHA1 哈希防碰撞，且对重复 `sanitize_filename` 幂等（目录组件会被二次清洗）；
  截断只影响文件名，frontmatter 与正文标题始终完整保留。
- 测试：`LongChineseTitleTests` —— 306 字节中文标题、中英混合超长标题均归档成功且标题完整；
  幂等与哈希结尾断言；共享长前缀的两个不同标题落到不同文件。

## 命令、退出码与日志

| 场景 | 命令（核心） | 退出码 | 结果 | 日志 |
|---|---|---|---|---|
| 全量 pytest | `python -m pytest -q` | 0 | 129 passed, 2 skipped, 0 failed（基线 121 + 新增 8） | `stage6-pytest.log` |
| storage 并发 10 次 | `for i in 1..10: python -m pytest tests/test_storage.py -q` | 0（10/10） | 每轮 14 passed，含 8 线程并发写 | `stage6-storage-concurrency.log` |
| 一键演示 | `python demo.py --mock --clean` | 0 | 2 页成功 0 失败；课程索引、课程总览、Mermaid 思维导图（内嵌笔记）生成 | `stage6-demo-mock.log` |
| 双链幂等 | `main.py --refresh-links` 连跑两次 | 0 / 0 | 第一次 2/2 篇有变化，第二次 0/2 篇；两次后 vault 摘要逐字节一致 | `stage6-refresh-links.log` |
| 失败降级 | 坏 PNG + 零字节 PDF 混入正常批次，`--once --mock --max-pages 2` | 1（有失败符合预期） | 正常文件全部归档；`failures.jsonl` 2 条留痕（preprocess/load 阶段）；清单 failed 状态正确 | `stage6-boundary-cases.log` |
| `--max-pages` | 3 页 PDF + `--max-pages 2` | 0 | 只产 2 页，清单 `partial total=3 ok=2` | `stage6-boundary-cases.log` |
| 重复投递去重 | 相同文件二次 `--once`；同内容换名复制 | 0 | sha256 一致跳过（skip 2）；`renamed_copy.png` 被去重跳过 | `stage6-boundary-cases.log` |
| 重建 vault 四态 | `--rebuild-vault --rebuild-from ...` | 3 / 2 / 0 / 1 | 空目录=3；目录不存在=2；正常 2/2=0；全失败 0/2=1 且 `failures.jsonl` 留痕 | `stage6-rebuild-vault.log` |
| HTML 验证 | `docs/demo/verify_demo_page.py`（断网 `file://` headless Chrome） | 0 | 42/42 PASS：六步可点、坏链 4 拒 1 对照、四失败态、控制台 0 条、pageerror 0 条、非 file:// 请求 0 个 | `stage6-html-check.log` |
| CI 合法性 | `actionlint .github/workflows/ci.yml`（1.7.12）+ PyYAML 解析 | 0 | 0 问题；双平台矩阵解析正常 | `stage6-ci-ubuntu-replica.log` |
| CI Ubuntu 步骤复刻 | pytest + `demo.py --mock --clean` + `gui.py --selftest` | 0 / 0 / 0 | 与 GitHub Actions Ubuntu job 同命令全部通过 | `stage6-ci-ubuntu-replica.log` |
| 版本与隐私 | VERSION/README、敏感文件、bundle 跟踪、tag/分支 | 0 | 版本均 0.3.0；无 `.env`/`config.json`/Key；跟踪 bundle=0；tag v0.1.0–v0.1.2 未动；远端 `main=87b84c1` 未动 | `stage6-version-privacy.log` |

## CI 状态

- `.github/workflows/ci.yml` 通过 actionlint 1.7.12（0 输出）与 PyYAML 解析。
- Ubuntu job 步骤本机复刻通过：`pip install -r requirements.txt pytest`、`pytest -q`（129 passed, 2 skipped）、
  `demo.py --mock --clean --out <tmp>`（退出 0）、`gui.py --selftest`（退出 0，`ok: true`）。
- 未能本机复刻：`xvfb-run` GUI 窗口冒烟（容器无 X server / xvfb-run 不可用）。
- **Windows job 与 GitHub Actions 实跑：无 Windows 实机与推送凭据，待推送后由 Actions 页面确认。**

## 未验证项（与阶段 5 一致，另加本阶段新增）

- Windows 实机：GUI/Tk、DPAPI、注册表、msvcrt、windnd、真实文件占用、PyInstaller 打包。
- 真实多模态模型调用（全程 mock / 本地离线）。
- GitHub Actions 实跑（push 后确认）；Xvfb GUI 窗口冒烟。
- 推送：按约束只尝试一次；若失败保留 bundle 与命令，不重试、不使用 token。
