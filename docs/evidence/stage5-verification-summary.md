# NoteFlow v0.3.0 第 5 阶段局部测试汇总（Linux 容器）

- 日期：2026-12-21（Asia/Shanghai）
- 分支：`test/v0.3-integration`
- 基线：`6c8f82ffbaaa8512a93a856c0e6de3f5dad64eb8`（P0）
- 合并顺序：HTML `bb698d9` → 材料 `340e9e2` → 远端 `f3081d4`（`origin/release/0.3.0`）
- 运行环境：Python 3.13.5（`/tmp/noteflow-venv`，依赖来自 `requirements.txt` + pytest + playwright）、Linux 6.18.5、Google Chrome 157.0.8103.38（headless）
- 红线：未改产品代码、未推 `main`、未建 tag/Release、未 force、未 rebase、未改历史提交日期

## 命令、退出码与日志

| 场景 | 命令（核心） | 退出码 | 结果 | 日志 |
|---|---|---|---|---|
| 全量 pytest | `python -m pytest -q` | 0 | 121 passed, 2 skipped, 0 failed（基线 106 + 新增 15） | `stage5-pytest.log` |
| storage 并发 10 次 | `for i in 1..10: python -m pytest tests/test_storage.py -q` | 0（10/10） | 每轮 14 passed，含 8 线程并发写 | `stage5-storage-concurrency.log` |
| 一键演示 | `python demo.py --mock --clean` | 0 | 2 页成功、0 失败；清单 `confidence=unsupported`、`app_version=0.3.0` | `stage5-demo-mock.log` |
| CLI 去重 | `main.py --once --mock` 连跑两次 | 0 / 0 | 第一次处理 1、第二次 sha256 一致跳过 1；vault 文件摘要不变 | `stage5-cli-once-dedupe.log` |
| PDF 双分支 | `tests/test_v02_stage5.py::PdfBranchTests` + CLI 端到端 | 0 | 文字层 PDF 走 text（205 字，无中间图）；整页图 PDF 走视觉（落盘 p001.jpg）；均 done | `stage5-pdf-branches.log` |
| 双链幂等 | `main.py --refresh-links` 连跑两次 | 0 / 0 | 第一次 3/3 篇有变化，第二次 0/3 篇有变化；文件摘要逐字节一致 | `stage5-refresh-links.log` |
| 重建 vault 四态 | `main.py --rebuild-vault ...` | 3 / 2 / 0 / 1 | 空目录=3；目录不存在=2；正常 2/2=0；全失败 0/2=1 并写 `failures.jsonl` | `stage5-rebuild-vault.log` |
| 边界场景 | CLI 重复投递 + `--max-pages 2` + 长文件名/长课程名测试 | 0 | 同内容换名复制去重；3 页 PDF 只产 2 页且清单 `partial`；长路径截断带 6 位哈希 | `stage5-boundary-cases.log` |
| HTML 验证 | `verify_demo_page.py`（静态无依赖 + headless Chrome 断网 `file://`） | 0 | 42/42 PASS（静态 7 + 浏览器 35）；控制台 0 条、pageerror 0 条、请求仅页面自身 1 个；6 步、坏链 4 拒 1 对照、四失败态通过 | `stage5-html-check.log` |
| 版本与隐私 | VERSION/README/脚本示例、敏感文件、bundle 跟踪、tag | 0 | 版本均 0.3.0；无 `.env`/`config.json`/真实样例/`artifacts/*.bundle`；跟踪 bundle=0；tag 仍为 v0.1.0–v0.1.2；`main=87b84c1` 未动 | `stage5-version-privacy.log` |
| 缺陷复现 | 长标题归档复现脚本 | 预期失败 | 见 `stage5-defects.log`（仅报告，未修产品代码） | `stage5-defects.log` |

## 新增测试（`tests/test_v03_stage5.py`，15 例）

1. `AtomicWriteExhaustionTests.test_replace_retry_exhaustion_reports_readable_error_and_cleans_temp` — replace 重试耗尽、原文件保留、临时文件清理
2. `ManifestCorruptionTests.test_read_manifest_handles_corrupt_non_dict_and_unknown_schema` — 损坏/非对象/未知 schema/错 source_id 清单
3. `ManifestCorruptionTests.test_manifest_write_returns_none_when_source_disappears` — 写清单前来源消失降级
4. `ManifestCorruptionTests.test_dedupe_content_index_skips_corrupt_and_misnamed_manifests` — 去重跳过损坏、错名、非 done 清单
5. `ManifestCorruptionTests.test_redelivery_same_bytes_after_touch_still_dedupes_and_changed_bytes_reprocesses` — 同内容改 mtime 仍去重，内容变化重跑
6. `ArchiveEdgeGuardTests.test_archive_note_does_not_overwrite_other_source_same_title` — 同课程同标题不同来源加序号不覆盖
7. `ArchiveEdgeGuardTests.test_index_refresh_preserves_user_files_in_vault` — 索引/总览刷新不碰用户手写文件
8. `ArchiveEdgeGuardTests.test_course_path_traversal_is_confined_to_vault` — 课程名 `../` 路径穿越收敛在 vault 内
9. `ArchiveEdgeGuardTests.test_long_ascii_title_is_truncated_and_archives` — 长文档页超长标题截断且标题完整
10. `ArchiveEdgeGuardTests.test_concurrent_same_title_archives_get_unique_files` — 8 线程并发同名归档不碰撞、索引 8 篇
11. `DedupeRaceTests.test_dedupe_scan_survives_concurrent_atomic_manifest_writes` — 清单原子写与去重扫描并发无半截 JSON
12. `EmptyPdfTests.test_corrupt_pdf_is_file_level_failure_and_exit_nonzero` — 零字节 PDF 文件级失败、退出 1
13. `ZeroByteImageTests.test_zero_byte_image_fails_preprocess_without_partial_note` — 零字节图片预处理失败、不留半篇
14. `DemoHtmlStaticRedlineTests.test_demo_html_static_redlines` — HTML 静态红线（无外链/无网络调用/无 Key/6 步/4 失败态/坏链预设）
15. `FailureLogResilienceTests.test_failure_log_write_failure_does_not_raise` — 失败留痕写入失败只告警不中断

## 发现的产品缺陷（只报告，未修改产品代码）

1. **长文件名 + 原子写临时名前缀超限**
   - 复现：单图归档（`document=""`），ASCII 标题长度 ≥ 239（如 `"A"*239`）；`sanitize_filename` 允许 240 字符，加 `.md` 后 242 字符；`storage.atomic_write_text` 的 `mkstemp(prefix=f".{target.name}.")` 生成约 256 字符临时名，超过 POSIX 255 字节 / Windows 255 UTF-16 单目录项上限。
   - 现象：`OSError: [Errno 36] File name too long`，归档失败（对照：238 字符可成功）。
   - 期望：临时文件名使用固定短前缀（如 `.nf-`），不继承完整目标文件名；或目标文件名预算预留 `.md` 与临时后缀。

2. **Linux/POSIX 下超长中文标题按 UTF-16 限长但超出 255 字节**
   - 复现：标题 `"超长中文标题"*17`（102 字符，UTF-8 306 字节）归档。
   - 现象：ext4 单文件名 255 字节上限触发 `OSError: [Errno 36] File name too long`；Windows 目标平台按 UTF-16 限长逻辑正常，但 Linux 容器/CI 会失败。
   - 期望：文件名限长同时考虑 UTF-8 字节上限（或按平台取 min），或对单图路径同样走 `build_note_path` 的路径截断分支。

## 未验证项

- Windows 实机：GUI/Tk、DPAPI、注册表、msvcrt、windnd、真实文件占用、PyInstaller 打包与 PowerShell 脚本执行。
- 真实多模态模型调用（全程 mock / 本地离线）。
- Chrome 以外的浏览器（Firefox / Safari / 移动端）与录屏/截图对齐。
- GitHub Releases API 读取未成功（接口返回非列表响应，受环境/限流影响）；tag 已用 `git ls-remote` 核对未变化，未创建 Release。
- 推送：按约束只尝试一次；若失败保留命令，不重试、不使用 token。
