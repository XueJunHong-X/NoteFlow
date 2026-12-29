# v0.4.0 M1 风险修复记录

日期：2026-12-29
分支：`m1/risk-fixes`
起点：`main@d2c1c2277397400f5058ff9a16b0cf730d26dd92`
范围：v0.4.0 计划 3.4 的 T1-1 至 T1-5；风险 8（`output/notes`）因产品决策未自行实施。

## 一、两份独立评审的四条核对结论

| 核对项 | 结论 | 代码证据与处理 |
|---|---|---|
| 1. 风险 5 使用真实时钟，2027-01 会 XPASS | **成立** | `write_manifest()` 以 `datetime.now()` 写 `finished_at`，原测试查询固定 `2026-12`；跨月后记录被月份过滤，可能意外通过。已给测试夹具增加显式 `finished_at="2026-12-29T09:01:00"`，并保留固定查询月份。 |
| 2. 风险 5 漏 `processing_days` 断言 | **成立** | 原测试只断言 `kpi.pages` 与 `recent_failures`。已增加 `kpi.processing_days == 1`；修复后旧库的 7 页、处理天数与失败记录均不得进入当前库。 |
| 3. 风险 1 只覆盖 CLI，未覆盖 Controller/GUI | **成立** | 原测试只调用 `main._run_once`；GUI 经 `Controller._batch_worker`，后者另有 `already_done` 跳过分支，`FolderWatcher.submit` 也有独立分支。已新增 `test_mock_done_does_not_skip_real_controller_import`，并让 CLI、Controller、watcher 共用 `manifest.completion_status()`。 |
| 4. m2 证据文档 hunk 行数标错 | **成立** | `docs/evidence/v04-stage0-ci-baseline.md` 第二个 hunk 原标 `@@ -153,14 +155,16 @@`；实际旧块 12 行、新块 14 行，已改为 `@@ -153,12 +155,14 @@`。 |

## 二、逐项实现与测试

### T1-2 统一完成判定（风险 1）

- `src/manifest.py` 新增 `completion_status()` / `can_skip()`：核对同目标 vault、识别模式、done、页数完整、页记录含笔记路径、来源 sha256 与笔记仍存在；同内容换名复制也复用严格判定。
- 旧 `already_done()` 保留为宽松历史查询，避免破坏既有清单工具；运行时三个入口不再使用它。
- `read_manifest(..., migrate=False)` 支持只读判定；旧 schema 1 在判定时只做内存迁移，不产生写回。
- `main._run_once`、`Controller._batch_worker`、`FolderWatcher.submit` 共用结论；mock/dry-run/partial/failed/缺产物记录不能跳过 real 导入。
- 风险 1 的 expectedFailure 已移除；Controller/GUI 同路径回归已补。

单项全量结果：**137 passed, 4 skipped, 7 xfailed, 0 failed**。

### T1-3 监听重试上限与可见失败（风险 4）

- `src/watcher.py` 新增 `RetryRegistry`，按路径 + mtime 记录尝试次数，持久化到 `output/.noteflow_watch_retries.json`；文件变化后自动重新计数。
- 只有完整完成才写原 processed 缓存；partial/failed/零产出不标记已处理，后续文件事件可重新入队。
- 默认同一文件版本最多自动尝试 3 次；`NOTEFLOW_WATCH_RETRY_MAX` 可调整，最小 1。
- 达到上限后停止自动入队并通过 Controller 发送 notice/failure；重启后计数仍有效。手动批量导入不受该自动重试上限限制。
- 新增 partial/failed 两种状态、上限停止、重启保留与通知测试。

单项全量结果：**139 passed, 4 skipped, 6 xfailed, 0 failed**。

### 同名不同内容（风险 2，归入 T1-4）

- `_same_source()` 优先比较 frontmatter 中稳定的 `source_id`；只有任一侧缺 ID 时才回退旧 `source` 文件名。
- 不同目录的同名来源即使 `source` 都是 `same.png`，也会走既有 `-2` 另存逻辑；`source_id` 已由 `markdown_gen` 持久化。
- 风险 2 已转常规回归。

单项全量结果：**140 passed, 4 skipped, 5 xfailed, 0 failed**。

### 月报混库（风险 5，提前采用 M4 单库口径）

- `src/report.py` 按 `manifest.vault_dir` 过滤；旧清单缺该字段时，仅当 notes 位于当前 vault 内才纳入。
- 页数、processing_days、趋势/日历、失败记录和置信度都使用过滤后的清单。
- 风险 5 已转常规回归，并修正真实时钟与 processing_days 断言。

单项全量结果：**141 passed, 4 skipped, 4 xfailed, 0 failed**。

### T1-4 原稿保护、最终摘要与 pending（风险 3）

- `output/.noteflow_managed_notes.json` 记录成功写入后的最终 Markdown sha256。
- 覆盖前必须同时满足：来源匹配（`_pick_target`）、存在受管摘要、当前字节哈希一致。**无历史摘要、摘要不符或旧稿不可读均不覆盖**，符合计划 3.4 验收第 321、326 行。
- 冲突原稿逐字节保留；新生成稿写到 vault 外 `output/pending/`，按目标路径与生成内容哈希命名，同一冲突重复重跑复用同一路径，不堆积副本。
- 检查后、原子替换前再次计算哈希；若并发修改则中止替换并保留 pending。
- `PageRecord.sha256` 与 `linker.NoteRecord.sha256` 已接入；归档成功后页记录写最终文件摘要。
- 新增 `main.py --open-pending`：列出并打开 pending 目录，不自动合并或删除。GUI 失败事件携带冲突原因；完整“打开原稿/新稿”交互属于 M3 待确认队列。
- pending 不在 vault 内，因此不进入索引、总览、双链、月报、vault 整库导出；output 根目录原本属于清理保护范围。
- 风险 3 已转常规回归，另覆盖未编辑同源更新、缺历史不覆盖、重复 pending 复用。

单项全量结果（风险 3 当时）：**143 passed, 4 skipped, 3 xfailed, 0 failed**；后续摘要与并发加固后的最终结果见文末。

### T1-5 索引/总览/双链受管写入（风险 6）

- 课程索引、课程总览和 `refresh_links` 在覆盖前检查受管摘要；未登记或被修改的文件不覆盖，自动稿写入 pending 并留痕。
- 单个冲突不阻断其他笔记；双链刷新保留原有单篇异常隔离。
- 增加显式 `--force`，仅与 `--refresh-links` 同用时允许重写未登记/已修改笔记；默认安全行为不变。
- 风险 6 已转常规回归。旧测试中直接构造“自动生成稿”的夹具已补受管基线；真实用户自写且未登记的索引/总览/笔记仍受保护。
- 说明：按计划，旧 vault 的首次默认 `--refresh-links` 不再无条件全量重写；需要旧行为时由用户显式 `--force`。

单项全量结果：**144 passed, 4 skipped, 2 xfailed, 0 failed**。

### T1-1 密钥保存（风险 7）

- Windows DPAPI 失败抛 `SecretStorageError`，不回退明文，不替换原 `config.json`，不显示“已加密保存”。
- 非 Windows 默认同样拒绝保存新明文 Key；仅显式设置 `NOTEFLOW_ALLOW_PLAINTEXT_KEY=1` 才允许一次性明文迁移，并有 warning。
- 安全保存失败后，新 Key 仅写入当前进程的配置对象，供本次识别使用；设置窗口明确提示“仅本次会话有效，重启后不保留”，不关闭窗口、不调用保存成功回调链。其他设置也不落盘。
- 保留已有 `api_key_enc` 与 last4，避免修改其他设置时丢失已保存密钥。
- 风险 7 已转常规回归；另覆盖非 Windows 默认拒绝与显式开关。

单项全量结果：**146 passed, 4 skipped, 1 xfailed, 0 failed**。

## 三、最终测试与未完成决策

最终 Linux / Python 3.13.5：

```text
python -m pytest -q
146 passed, 4 skipped, 1 xfailed
```

唯一 xfail：`test_mock_pipeline_emits_markdown_to_output_notes`，对应风险 8。按用户“需要产品决策就停下”的要求，**未选择恢复产出或正式废弃**。

需要用户决定：

- **方案 A（保留重建中间产物）**：正常 CLI / demo / Controller 在 `output/notes` 写与页对应的 Markdown，并明确与 vault 最终稿、pending 的关系。
- **方案 B（废弃目录）**：修改 `--rebuild-vault` 默认来源、README 与产品契约；离线重建改为显式 `--rebuild-from` 或其他已存在产物来源，并迁移/移除空目录承诺。

在决定前，未修改 `output/notes` 业务行为，也未把该红测改成“不产出即通过”。

## 四、剩余风险与未验证项

1. M1 计划还要求待确认项的完整打开原稿/新稿 UI、独立状态版本化及 M3 队列联动；本分支提供 pending 文件、失败原因和 CLI 目录入口，未提前实现 M3。
2. 旧的无摘要 vault 文件现在默认不会被归档或全量刷新覆盖，需在升级说明中告知 `--force` 与人工合并流程；这是计划要求的安全取舍。
3. 受管哈希登记是本机 JSON，不是加密防篡改机制；手工删除登记后会按“无历史”保护，而不是识别为受管。
4. 尚未在 Windows 实机验证 DPAPI 成功/失败、真实 Obsidian 占用、长路径、`msvcrt`、`attrib`、`windnd`、注册表/OneDrive、Tk 窗口与 PyInstaller 包。CI 的 Windows job 可验证其中自动化部分，但不能替代计划要求的实机记录。
5. 未操作 `feat/goodnotes-compose`、tag、Release；未合并 main、未推送、未发布。
