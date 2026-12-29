# NoteFlow PR #2 独立只读评审

- 评审日期：2026-12-29
- PR：[#2 v0.4.0 阶段 0：CI 基线诊断、八项风险红测与文档校正](https://github.com/XueJunHong-X/NoteFlow/pull/2)
- **评审时状态：PR 已合并。** 合并时间 2026-12-29 13:32:25 UTC（北京时间 21:32:25）。
- 原 PR head：`ead0205da45a2c146d2b9d1ee10974425204834b`
- 合并前 `main`：`681cd265838a26e2ee7096aaf613dfc574dc6b68`
- 合并后 `main` / squash 提交：`d2c1c2277397400f5058ff9a16b0cf730d26dd92`
- 评审方式：远端 ref 只取对象；在 `/tmp` 的 `git archive` 固定快照上运行测试。未修改 PR/业务代码，未推送、未合并、未在 PR 留言，也未操作 tag 或 Release。

## 一、结论

**需修改（后续跟进），但不是对已合并代码的回滚建议。**

PR 的范围控制、CI 根因判断、文档主要数字和实测测试数均基本属实；合并后的 `main` 与原 PR head 的 Git tree 完全相同，未发现夹带改动或业务实现变更。八项风险目前仍真实存在，本 PR 的价值是把它们固化为预期失败用例，而不是修复它们。

需要修改的是**部分红测的时效与验收契约**：

### 阻塞项（在把这些用例作为长期门禁或完整解除条件前必须处理）

1. **风险 5 会跨月失去复现力，并可能在 2027-01-01 后使当前 CI 出现 unexpected success。**  
   清单只固定 `started_at=2026-12-29`，`finished_at` 却由实现写成真实当前时间；月报优先使用 `finished_at`。模拟到 2027-01 后，未修实现的 `pages=1`、`recent_failures=[]`，两条正文断言均通过；unittest 实测为 `unexpectedSuccesses=1`。
2. **风险 5 漏断言 `processing_days`。**  
   解除条件明确包含该指标，测试只检查 `pages` 与 `recent_failures`。只修后两项即可转绿，而旧库日期仍会进入处理天数。
3. **风险 1 未覆盖其解除条件点名的 Controller/GUI 入口。**  
   测试只执行 `main._run_once`；`src/controller.py` 有独立的 `already_done` 跳过分支。只修 CLI 就能让测试转绿，不能证明真实 GUI 导入路径已恢复。

### 非阻塞但需澄清/补齐

- 风险 3、6、7 的部分“允许的替代解除路径”与原文件断言不兼容；其中风险 6 的“备份/确认”路径存在验证者分歧，见下表。
- 证据文档所附建议 diff 的第二段 hunk 行数不准确，严格 `git apply --check` 失败；`--recount` 可通过，详见第三节。
- 风险 5 缺少“当前库清单仍应计入”的正向控制；丢弃全部 manifest 的过度过滤实现也可能通过。
- 风险 4 未覆盖独立的 `Controller.retry_failures`；若产品允许“再次发现或点击重试”二选一，应收窄文字，若两个入口都要求恢复，则应补测试。

> 上述问题均针对**新增测试是否能准确验收风险**，不是 PR 新引入的八项生产缺陷，也不表示当前 133 个普通测试存在失败。

## 二、合并范围与提交差异

| 断言 | 证据 | 判定 |
|---|---|---|
| PR head 与远端 `refs/pull/2/head`、来源分支一致 | `git ls-remote`：三者均为 `ead0205da45a2c146d2b9d1ee10974425204834b`；GitHub PR `headRefOid` 相同 | 通过 |
| 合并后 `main` 只增加一个提交 | `681cd26..d2c1c22` 的 `git log` 仅 `d2c1c22`；GitHub 显示 `mergedAt=2026-12-29T13:32:25Z` | 通过 |
|  merge commit 的父提交 | `d2c1c22` 的 parents 只有 `681cd26`；subject 为 `test(stage0): ... (#2)`。这是 **squash 合并的单父提交**，不是双父 merge commit | 已记录 |
| 进入 `main` 的内容与 PR head 完全一致 | 两者 tree 均为 `a4cd69c3af970c9dbf6ca1e8b58ee9f7f8728ae3`；`git diff ead0205 d2c1c22` 为空 | 通过 |
| 改动文件集合 | `M README.md`；`A docs/evidence/v04-stage0-ci-baseline.md`；`M scripts/release.ps1`；`A tests/test_v04_stage0_red.py`。合计 629 insertions / 9 deletions | 通过 |
| 没有越界改动 | `git diff --name-only 681cd26 d2c1c22` 仅上述 4 项；`src/`、`.github/`、`VERSION`、`deliverables/`、`docs/materials/` 均无差异；未改 `feat/goodnotes-compose` | 通过 |
| 未操作 main/tag/Release 的评审边界 | 评审期间远端 `main` 仅因作者合并从 `681cd26` 前进到 `d2c1c22`；`feat/goodnotes-compose` 保持 `0a9e145`；tag 保持 `v0.3.1` | 通过 |

## 三、CI 根因与最小修复

复现对象为 `feat/goodnotes-compose@0a9e1457efa7f89cc97388def4b2468527f9a564`。

| 断言 | 证据（固定版本 file:line） | 判定 |
|---|---|---|
| 两个失败确实是 238/239 字符标题的旧文件名断言 | [tests/test_v03_stage6.py:136-164](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/tests/test_v03_stage6.py#L136-L164)：POSIX 分别要求 `target.stem == title` 和 `second.name == f"{title}-2.md"` | 成立 |
| feat 新增 60 字符标题截断 | [src/organizer.py:87-90](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/organizer.py#L87-L90) 定义 `TITLE_STEM_MAX=60`；[src/organizer.py:381-386](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/organizer.py#L381-L386) 在长标题时调用 `truncate_filename` | 成立 |
| 失败不是笔记未落盘或正文标题丢失 | 独立运行时探针：238/239 标题均 `exists=True`、`stem_len=60`、完整标题均出现在正文/frontmatter；两个路径不同。`src/storage.py` 与 `tests/test_v03_stage6.py` 在 `main..feat` 无差异 | 支持“过期断言”判断；未据此宣称 Windows 路径无问题 |
| 建议的长度/序号断言与实际输出相容 | 实测 238/239 的 `stem_len=60 <= 67`；239 标题重名时 first/second stem 长度为 60/62，second 以 `-2` 结尾，且 `62 <= 69`，两文件不同 | 建议补丁的方向成立 |
| 最小修复没有回退命名策略或掩盖原子写问题 | 建议只改测试断言，继续检查可写、互异、长度、`-2` 和正文完整标题；未改 `src/storage.py`，也未回退 `TITLE_STEM_MAX` | 成立；但该补丁**没有包含在 PR #2**，feat 仍需另行应用并跑 Windows CI |
| 自述 feat 全量“158 passed / 5 skipped / 0 failed” | 本次未在 feat 工作树落补丁，不能把事后数字列为独立实测。原始 feat 全量实测为 **156 passed / 5 skipped / 2 failed**；stage6 单文件为 **6 passed / 2 failed** | 根因与原始失败吻合；补丁后的全量数字未独立复跑 |
| 证据文档中的建议 diff 可直接应用 | [docs/evidence/v04-stage0-ci-baseline.md:38-55](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/docs/evidence/v04-stage0-ci-baseline.md#L38-L55) 第二段头为 `@@ -153,14 +155,16 @@`，实际 hunk 为旧 12 行/新 14 行。补齐标准 `diff/---/+++` 文件头后，严格 `git apply --check` 仍报“补丁在第 32 行损坏”；`git apply --recount --check` 通过 | **minor：hunk 行数不准确**。摘录本身也缺少标准文件头，不能作为完整 patch 文件直接应用；这不否定断言方向或作者曾在临时副本验证，但“完整 diff”的可执行性需修正 |

## 四、八项红测与解除条件

### 4.1 总体机制

- 8 个测试方法均有 `@unittest.expectedFailure`；监听方法内部执行 `partial` 与 `failed` 两种状态。
- `python -m pytest tests/test_v04_stage0_red.py -q --runxfail` 实测 **8 failed**，失败原因分别对应八项风险。
- 仓库没有 `pytest.ini`、`pyproject.toml`、`setup.cfg`、`tox.ini` 或 `xfail_strict` 配置，因此没有显式启用 pytest 的全局 strict xfail。
- 但对当前使用的 **unittest `expectedFailure`**：临时“修复后会通过”用例在 pytest 9.1.1 下实测为 `1 failed / Unexpected success`，`python -m unittest` 也为 `FAILED (unexpected successes=1)`。因此实现修好后若忘记移除装饰器，当前工具链会给出失败信号；修复时仍应按 docstring 移除装饰器并转为普通回归。
- 解除条件大多写明了触发场景和验收行为；例外与歧义如下。

### 4.2 逐项断言—证据—判定

| # | 风险与断言 | 证据（合并后 `d2c1c22`，行号同 PR head） | 判定 |
|---|---|---|---|
| 1 | mock-done 不得阻断真实导入；解除条件写“CLI / Controller” | [test:154-175](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/tests/test_v04_stage0_red.py#L154-L175) 只调用 `main._run_once`；[main.py:370-375](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/main.py#L370-L375) 与 [controller.py:377-381](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/src/controller.py#L377-L381) 分别跳过；[manifest.py:239-245](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/src/manifest.py#L239-L245) 不检查 `recognition_mode` | **当前复现通过；Controller 覆盖缺失（阻塞完整解除验收）**。只修 CLI 即可转绿，不能证明 GUI 已修。2/2 验证确认 |
| 2 | 不同来源、同名、不同内容不得覆盖 | [test:177-209](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/tests/test_v04_stage0_red.py#L177-L209)；[organizer.py:417-433](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/src/organizer.py#L417-L433) 只比较 frontmatter 的 `source` 文件名 | 对应准确；`--runxfail` 实测两次返回同一路径。解除条件要求核对 source_id/内容且保留首篇正文，清楚可执行 |
| 3 | 同源重归档保留人工补充，**或**提供可恢复合并/备份 | [test:211-228](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/tests/test_v04_stage0_red.py#L211-L228)；[organizer.py:460-470](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/src/organizer.py#L460-L470) 只接管思维导图后的 trailing lines | **替代路径不一致**：最终只检查原 `target` 中仍有人工段落，未查找/验证备份；合规的“备份后覆盖”不能按现状转绿。2/2 确认存在，严重度有 major/minor 分歧 |
| 4 | partial/failed/零产出应可重新入队，或由重试入口恢复 | [test:230-278](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/tests/test_v04_stage0_red.py#L230-L278)；[watcher.py:191-200](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/src/watcher.py#L191-L200) 不看处理状态一律 `mark`；[controller.py:650-665](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/src/controller.py#L650-L665) 另有 `retry_failures` | partial/failed 两种状态均真实复现；但只测 `submit`，未测点击重试。若“或”表示二选一，需明确；若两者都要求，则覆盖不足。2/2 确认 |
| 5a | 当前 vault 不得混入旧库的 pages、processing_days、recent_failures | 解除条件 [test:280-286](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/tests/test_v04_stage0_red.py#L280-L286)；断言 [test:313-320](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/tests/test_v04_stage0_red.py#L313-L320)；[report.py:428-440](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/src/report.py#L428-L440) 累加日期 | **漏断言 `processing_days`（阻塞）**。实测当前未修：`pages=7, processing_days=2, failures=1`；只过滤 pages/failures 后可为 `1, 2, 0`，现有断言仍转绿。2/2 确认 |
| 5b | 风险 5 应长期稳定地针对 2026-12 | [test:135](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/tests/test_v04_stage0_red.py#L135) 固定 started；[manifest.py:129-131](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/src/manifest.py#L129-L131) 写真实 finished；[report.py:284-305](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/src/report.py#L284-L305) 优先 finished 并按月过滤；页数回退在 [report.py:440-443](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/src/report.py#L440-L443) | **跨月失效（阻塞）**。把 finished 模拟为 2027-01-15 后，未修实现得到 `pages=1, processing_days=1, failures=[]`，测试体断言通过；unittest 结果为 unexpected success。应固定 finished 或动态使用目标月。2/2 确认 |
| 5c | 过滤不能误删当前库统计 | 夹具 [test:288-317](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/tests/test_v04_stage0_red.py#L288-L317) 只有 old-vault 清单，没有 current-vault 清单；[test:136-137](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/tests/test_v04_stage0_red.py#L136-L137) 的 notes 指向第三个路径 `<root>/vault/old.md` | **缺正向控制**。丢弃全部 manifests 也可经“一篇当前笔记=一页”回退得到 1、失败为空。`vault_dir=old-vault` 与 notes 都不属于 `current-vault`，所以两种排除谓词在该夹具下均能排除旧清单；此前“notes 会误留旧库”的怀疑经双验证排除。2/2 确认缺正向控制 |
| 6 | 索引/总览/双链保留人工内容，**或**备份/确认后覆盖 | [test:322-367](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/tests/test_v04_stage0_red.py#L322-L367)；[organizer.py:533-550](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/src/organizer.py#L533-L550) 与 [organizer.py:999-1018](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/src/organizer.py#L999-L1018) 自动重写 | 当前三个标记均丢失，复现准确。但只检查三个**原路径**文件，没有确认交互或备份断言。验证者 A 认为末句“三个标记都必须保留”已收窄为本路径，判替代路径矛盾不成立；验证者 B 认为“保留或备份/确认”的概括仍与断言冲突。**以 1/2 分歧保留为中置信度：至少不能把该测试当作备份/确认路径的验收。** |
| 7 | DPAPI 失败不得静默落明文且 UI 谎称已加密；允许阻止保存或明确选择降级 | [test:369-440](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/tests/test_v04_stage0_red.py#L369-L440)；[appconfig.py:362-388](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/src/appconfig.py#L362-L388)；[settings_dialog.py:614-632](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/src/ui/settings_dialog.py#L614-L632) | 当前明文与“已加密保存”均复现。第 374 行和 435-440 行已明确本用例不接受明文，故“显式降级也必须通过”不成立；但**阻止整次保存**会被第 415 行 `_error=self.fail` 或第 432-433 行不存在的 config.json 阻断，未被干净兼容。2/2 确认此部分，minor |
| 8 | 正常 mock/真实链路应产出 `output/notes`，或正式废弃并修改默认重建契约 | [test:442-460](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/tests/test_v04_stage0_red.py#L442-L460)；[main.py:317-349](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/main.py#L317-L349) 只把输出写入 manifest；README 输出结构已改为“默认重建输入目录；当前正常识别链路尚不写入” | 对应准确，实测 vault 有笔记而 `notes/*.md=0`。解除条件要求先做产品决策并同步 `--rebuild-vault` 来源、契约和文档，清楚；若选择“明确不产出”，需按 docstring 替换测试而不是去掉 xfail 后保留原断言 |

## 五、文档数字、发布脚本、版本与 tag

| 断言 | 重算/证据 | 判定 |
|---|---|---|
| README 演示页 140,042 字节 | `git show <rev>:docs/demo/index.html` 在 `681cd26`、`ead0205`、`d2c1c22` 均为 **140,042 bytes**；当前 Linux 工作树原始字节相同 | 通过 |
| README SHA-256 `b6a8a11d…dca90` | 上述 blob 与 Linux 工作树均为 `b6a8a11d8b6049953680aeed9c43c28311060365051a7ea350bbe641286dca90` | 通过 |
| CRLF 与 blob 口径 | 实际 blob/LF 含 **1,027 个 LF、0 个 CRLF**。若仅作口径换算，把全部 LF 转为 CRLF，则为 **141,069 字节**，SHA-256 `b1e6ef5aeab16275fea5d983bdb983a2212b4d4101253d35aa8fdbfbef053855`；这不是实测 Windows 工作树。仓库无 `.gitattributes`，Windows `core.autocrlf=true` 的检出可能得到不同工作树字节 | README 的“工作树与 HEAD blob 一致，LF”在本次 Linux/作者快照成立；作为所有 Windows 检出的普遍陈述需限定口径。Git blob 数值无误 |
| `deliverables/demo-index.html` 同源一致 | 与 `docs/demo/index.html` 的 blob 大小和 SHA-256 完全相同 | 通过 |
| v0.3.0 demo zip 67,337 / `ec23a2d1…3b56` | 实际读取为 **67,337 bytes**，SHA-256 `ec23a2d14d0a890387c80cfd45cb8b1ec6fcb3ca6bf559c6210a71ef8be73b56` | 通过 |
| 对比页哈希 | 实际为 22,045 bytes，SHA-256 `751dfedcbad7c35402c09b2e99afd00e996e2dbef49152db5cde85515fb271a3` | 与 README 一致 |
| Release zip 87,568,242 / `733d0982…3ec4` | 已从 GitHub Release 实际下载 `NoteFlow-v0.3.1-win64.zip` 并重算：**87,568,242 bytes**，SHA-256 `733d09829318b0246dc0bde19a355cefbda747ba479676b127a2eed951073ec4`；Release 非 draft/prerelease | 通过，不再只是沿用作者口径 |
| `release.ps1` 能匹配当前 README 行 | [scripts/release.ps1:63-80](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/scripts/release.ps1#L63-L80) 按附件名+SHA-256 选行，再取首个大小和 64 位哈希；当前仅 [README.md:72](https://github.com/XueJunHong-X/NoteFlow/blob/d2c1c2277397400f5058ff9a16b0cf730d26dd92/README.md#L72) 同时匹配。独立正则模拟得到 `87,568,242` 与上述 64 位哈希；旧的“`SHA-256 | `hash`` + `大小 |`”布局不再匹配当前行 | 静态/等价正则核对通过；**未实际运行 PowerShell 脚本或校验 zip 包内结构** |
| PowerShell 5.1 编码 | README 与脚本均为 UTF-8 无 BOM、LF。微软文档说明无 BOM 脚本在 Windows PowerShell 5.1 可能按 ANSI 解读；但脚本字面量与 `Get-Content` 读取的 README 走相同默认解码路径，不能据此断言“字节”正则失配 | 不列为已证实缺陷；仍需 Windows/PowerShell 实跑 |
| 测试文件计数 main 13 / feat 15 / PR 14 | `git ls-tree -r` 按 `tests/test_*.py` 计数：`681cd26`=13，`0a9e145`=15，`ead0205`=14，`d2c1c22`=14。feat 新增 `test_goodnotes_compose.py`、`test_naming.py` | 通过 |
| VERSION 与 main 基点 | `e909b14`、`681cd26`、`ead0205`、`d2c1c22` 的 `VERSION` 均为 `0.3.1`；合并前 main 确为 `681cd26` | 通过 |
| tag `v0.3.1 → e909b14` | 远端 ref 为附注 tag 对象 `647b97c8c09cf76de06ebcfc83309621d1d5bbdd`，peeled commit 为 `e909b14d1c27028de488fb28884c3dbaeba1221c`；`e909b14` 是 `681cd26` 的祖先 | 通过 |
| 历史交付材料中的旧演示页哈希 | `deliverables/SHA256SUMS.txt:13,22` 与若干 v0.3.0 历史报告仍记录 `74f926ef…` / `139,460`，但清单明确标注 release/0.3.0 历史快照 `60b76f2` | 不判为本次 README 修正失败；不应把历史快照数值误改成当前值 |

## 六、独立测试实测

环境：Linux，Python 3.13.5；独立 venv；按 `requirements.txt` 安装依赖，并安装 pytest 9.1.1。测试从固定提交的 `git archive` 快照执行。

| 快照/命令 | 实际结果 | 与 PR 自述比较 |
|---|---|---|
| 合并前 `main@681cd26`，`python -m pytest -q` | **133 passed, 4 skipped** in 2.80s | 与证据文档基线 133/4/0 一致 |
| PR head `ead0205`，`python -m pytest -q` | **133 passed, 4 skipped, 8 xfailed** in 5.52s | 与 **133 / 4 / 8** 完全一致 |
| 合并后 `main@d2c1c22`，`python -m pytest -q` | **133 passed, 4 skipped, 8 xfailed** in 4.37s | 与 PR 自述一致；合并未改变结果 |
| PR head，`python -m unittest discover -s tests -p 'test_*.py'` | **Ran 145 tests；OK (skipped=4, expected failures=8)** | 与自述一致；145=133+4+8 |
| PR head，`pytest tests/test_v04_stage0_red.py --runxfail` | **8 failed** | 八条红测当前均有真实失败，不是空测试或因导入错误而 xfail |
| `feat@0a9e145`，`pytest tests/test_v03_stage6.py -q` | **2 failed, 6 passed** | 与证据中的两个失败一致 |
| `feat@0a9e145`，全量 `pytest -q` | **2 failed, 156 passed, 5 skipped** in 2.81s | 与“补丁前两失败”一致；未应用建议补丁，故未复跑其 158 passed 事后结果 |
| 2027-01 时钟模拟，仅风险 5 | 未修实现出现 **1 unexpected success**；直接读取月报为 pages=1、failures=[] | 证明跨月后测试失去原复现力 |

4 个 skip 分别为：

- `tests/test_cleanup.py` 两个 Windows 文件属性/占用用例；
- `tests/test_v031_windows_paths.py` 两个仅 Windows 生效的扩展路径用例。

首次尝试在未安装项目依赖的环境运行时，曾因缺少 `pymupdf`、`watchdog` 在收集阶段出现 2 个 import errors；安装 `requirements.txt` 后得到上述结果。该次环境准备失败不计作 PR 测试失败。

GitHub Actions 另显示：PR head 的 Ubuntu/Windows Python 3.12 检查均成功；合并后 `main@d2c1c22` 的 CI run `52531491110` 也为 success。云端结果只作为旁证，不替代本地独立实测。

## 七、Linux 未验证项与残余风险

以下项目**本次未在真实 Windows 环境验证，不能写成通过**：

- 真实 DPAPI 加解密、DPAPI 失败时的原生设置窗口行为；本评审只注入 `_dpapi_protect` 异常。
- `attrib`、Windows 文件属性/占用与清理逻辑。
- `msvcrt` 文件锁、Windows 长路径及 `\\?\` 扩展路径。
- `windnd` 拖拽、注册表/OneDrive 检测与占用处理。
- Windows Tk 窗口、PowerShell 5 / `release.ps1` / `build.ps1`、PyInstaller onedir 打包及包内 `VERSION.txt`/`latest.json`/敏感文件检查。
- `release.ps1` 虽完成当前 README 行的静态与等价正则核对，但没有实际执行；下载 Release zip 只验证了外部附件大小和 SHA-256，没有解包核验全部内容。
- 未重新运行 `demo.py --mock`、GUI selftest、Tk 窗口冒烟或演示页浏览器 42 项检查；本次范围聚焦 PR 断言、文档与 pytest 实测。
- 未验证 GitHub Pages 线上页面，仅核对仓库内 HTML 文件。
- 八项业务风险的实现均未在本 PR 修复；`feat/goodnotes-compose` 的两个旧断言仍需在该分支另行处理并经 Windows CI 复核。

## 八、给后续处理的验收约束（不含实现补丁）

1. 风险 5 应固定清单日期或动态生成目标月，并同时覆盖 `pages`、`processing_days`、`recent_failures`；增加 current-vault 正向清单，防止“全部丢弃”也通过。
2. 风险 1 应明确 CLI 与 Controller 是否都在本轮验收范围；若都在，需要分别驱动两个入口，而不是只验证 `_run_once`。
3. 风险 3/4/6/7 应在 docstring 中选定唯一允许的恢复策略，或为“原位置保留”“可恢复备份”“用户确认后覆盖”“明确降级”“独立重试入口”分别建立可观察断言，避免文档允许多条路径而测试只接受其中一条。
4. 合并后的修复应走新的提交/PR；本次评审不修改分支、不替作者应用补丁。
