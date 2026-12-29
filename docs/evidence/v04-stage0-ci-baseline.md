# v0.4.0 阶段 0：止血与基线验证

日期：2026-12-29

分支：`fix/stage0-ci-baseline`

基线：`main@681cd26`（`origin/main` 同值）

范围：只处理 CI 诊断/方案、八个风险红测、README 与发布校验口径；未修改 `src/` 业务实现，未修改 `feat/goodnotes-compose`，未操作 tag / Release。

## 1. CI 两个失败的结论与最小修复方案

复现对象：`feat/goodnotes-compose@0a9e1457efa7f89cc97388def4b2468527f9a564`。

复现方式：将该提交导出到 `/tmp/noteflow-feat-check`，使用 Linux + Python 3.13.5、`requirements.txt` 与 pytest 运行。

原始结果：`AsciiTitlePairTests` 2 failed，失败断言分别为：

- `test_ascii_238_and_239_char_titles_both_archive`：POSIX 下仍要求 `target.stem == title`；
- `test_239_char_title_sequence_suffix_still_writable`：仍要求文件名是 `title-2.md`。

根因：`feat` 在 `src/organizer.py` 新增 `TITLE_STEM_MAX = 60`，标题模式先截断再加 6 位哈希；旧用例验证的是“238/239 字符不截断”和“239 字符 + `-2`”的历史精确文件名。实际文件均成功写入，正文完整标题断言没有失败。因此属于**新命名策略下的过期断言**，不是原子写回归，也不应回退 60 字符策略。

按任务边界，修复应在 `feat/goodnotes-compose` 上进行，本分支未改该分支一个字节。建议只修改 `tests/test_v03_stage6.py`：

```diff
@@ -145,7 +145,9 @@
                 # 标题完整性由下面的正文断言保证。
                 self.assertLessEqual(len(str(target)), organizer.PATH_TRUNCATE_THRESHOLD)
             else:
-                self.assertEqual(target.stem, title)
+                # feat 的标题命名策略统一把长 stem 截到 TITLE_STEM_MAX；
+                # 本用例仍验证原有的可写性、唯一性与正文标题完整性。
+                self.assertLessEqual(len(target.stem), organizer.TITLE_STEM_MAX + 7)
             self.assertIn(title, target.read_text(encoding="utf-8"), "标题需完整保留")
             targets[length] = target
         self.assertNotEqual(targets[238], targets[239])
@@ -153,12 +155,14 @@
         self.assertEqual(temps, [])

     def test_239_char_title_sequence_suffix_still_writable(self) -> None:
-        """239 字符标题被另一来源占用时加 -2 序号（245 字符）仍可写。"""
+        """239 字符标题被另一来源占用时加 -2 序号，截断与序号共存仍可写。"""
         title = "B" * 239
         first = _archive(self.root, title, "first.png")
         second = _archive(self.root, title, "second.png")
         self.assertTrue(first.is_file() and second.is_file())
         self.assertNotEqual(first, second, "同名不同来源必须落到不同文件")
         if not IS_WINDOWS:
-            self.assertEqual(second.name, f"{title}-2.md")
+            self.assertNotEqual(second.stem, first.stem)
+            self.assertTrue(second.stem.endswith("-2"))
+            self.assertLessEqual(len(second.stem), organizer.TITLE_STEM_MAX + 9)
         self.assertLessEqual(_utf8_bytes(second.name), 255, "序号后缀不得突破 POSIX 字节上限")
```

临时验证结果（只改 `/tmp` 导出副本，未提交、未推送）：

- `python -m pytest tests/test_v03_stage6.py -q` → **8 passed**；
- `python -m pytest -q` → **158 passed, 5 skipped, 0 failed**。

合入 `feat` 前仍应在 Windows CI 复跑；本方案的 Windows 路径预算分支未改。

## 2. 八个风险红测与解除条件

新增 `tests/test_v04_stage0_red.py`，共 8 个测试方法；监听方法内部覆盖 `partial` 与 `failed` 两种状态。全部使用 `@unittest.expectedFailure`，所以常规全量测试保持绿色。`--runxfail` 可显示真实失败原因；这些用例不是已修复证明。

| # | 风险 | 当前最小复现 | 解除条件 |
|---|---|---|---|
| 1 | mock-done 阻断真实导入 | 写 `recognition_mode=mock, status=done` 后以 real 执行 `_run_once`，`process_source` 调用次数为 0 | real 模式不复用 mock/dry-run 完成记录，或有明确的重新真实识别路径 |
| 2 | 同名不同内容覆盖 | 两个 `source` 都为 `same.png`、`source_id` 不同，标题相同；第二次返回同一路径 | 归档选名核对稳定来源身份；不同 `source_id` / 内容不得覆盖，首篇正文保留 |
| 3 | 人工补充丢失 | 在生成的“要点”小节内插入人工段落后同源重归档，段落消失 | 同源重归档保留用户正文增改，或提供可恢复的合并/备份机制 |
| 4 | 监听部分/零产出不重试 | 分别构造 `partial(1/1)` 与 `failed(0/1)`；watcher 都写注册表，再次 `submit` 不入队 | 只有完整 done 且产物有效才标记已处理；partial/failed/零产出可重新入队或由重试入口恢复 |
| 5 | 月报混库 | 当前 `current` vault + 属于 `old-vault` 的 7 页失败清单；报告显示 7 页并带入旧库失败 | 按 `manifest.vault_dir` / notes 路径过滤当前 vault；显式跨库 `--manifest-dir` 语义另行明确 |
| 6 | 索引/总览/双链无条件写 | 三个自动产物中放人工标记；归档与 `refresh_links` 后全部消失，未知 frontmatter 字段也丢失 | 保留人工内容/未知字段，或覆盖前明确备份并取得确认；已有 vault 不得被静默重写 |
| 7 | DPAPI 失败回退明文但 UI 称已加密 | 注入 `_dpapi_protect` 异常：配置落 `"api_key": "sk-stage0-secret"`，成功弹窗仍含“已加密保存” | 不静默落明文；阻止保存或明确选择降级，且持久化状态与 UI 文案一致 |
| 8 | `output/notes` 从不产出 | 完整 `process_source(mock=True)` 已归档 vault 笔记，但 `output/notes/*.md` 为 0 | 若保留重建来源契约则产出对应 Markdown；若废弃目录，则先改默认重建来源、产品契约与文档，再替换本测试 |

核验命令：

```bash
# 常规：8 xfailed，CI 绿
python -m pytest tests/test_v04_stage0_red.py -q -rs

# 查看当前真实失败原因：预期 8 failed，不能作为 CI 门禁命令
python -m pytest tests/test_v04_stage0_red.py -q --runxfail
```

风险 7 只注入 DPAPI 异常，不调用真实 Windows DPAPI；无 Tk 的 Linux 仅在该用例导入设置弹窗时使用导入期控件桩，不验证窗口。

## 3. 文档口径校正

由当前仓库实际文件计算，未使用估算：

- `docs/demo/index.html`：**140,042 字节**；SHA-256 `b6a8a11d8b6049953680aeed9c43c28311060365051a7ea350bbe641286dca90`。工作树原始字节与 `HEAD:docs/demo/index.html` blob 一致，均为 LF；旧值 `139,460 / 74f926ef…` 已替换。
- `deliverables/demo-index.html` 与上述文件字节、哈希一致。
- `deliverables/NoteFlow-v0.3.0-demo.zip`：67,337 字节；SHA-256 `ec23a2d14d0a890387c80cfd45cb8b1ec6fcb3ca6bf559c6210a71ef8be73b56`，与 README 一致。
- Windows Release zip 的 87,568,242 字节与 64 位 SHA-256 保持已核实值；本环境没有该附件，未重新计算其内容。
- `main` 原有 **13 个** `tests/test_*.py`；`feat/goodnotes-compose` 为 **15 个**。本分支新增阶段 0 文件后为 **14 个**。README 已改为按当前检出分支计数，不把 15 写成所有分支的固定值。
- `scripts/release.ps1` 改为按包含附件名的整行提取第一个字节数与 SHA-256，适配当前“大小与哈希在同一表格单元格”的布局；PowerShell 语法与真实 zip 校验仍需 Windows / `pwsh` 验证。

## 4. 本机验证与未覆盖项

环境：Linux，Python 3.13.5，临时 venv `/tmp/noteflow-stage0-venv`；依赖来自 `requirements.txt` + pytest。

基线（改动前）：

```text
python -m pytest -q
133 passed, 4 skipped, 0 failed
```

阶段 0 完成后：

```text
python -m pytest tests/test_v04_stage0_red.py -q -rs
8 xfailed

python -m pytest -q
133 passed, 4 skipped, 8 xfailed
```

`git diff --check` 通过。专项红测连续复跑 3 次，均为 `8 xfailed`；`unittest discover` 为 `Ran 145 tests`、`OK (skipped=4, expected failures=8)`。

离线入口实测：

```text
python demo.py --mock --clean --out /tmp/noteflow-stage0-demo
退出码 0；成功 2 页，失败 0 页；两篇 vault 笔记与索引/总览正常生成。

NOTEFLOW_WORKSPACE=/tmp/noteflow-stage0-gui python gui.py --selftest
退出码 0；JSON 为 "ok": true，生成 2 篇笔记。
```

`gui.py --selftest` 是逻辑自检，不是 Tk 窗口冒烟；本环境 import `tkinter` 会报 `ModuleNotFoundError`，因此没有宣称窗口测试通过。

以下 Windows 专有或桌面/打包项目在当前 Linux 容器无法真实验证：DPAPI 加解密与失败 UI 的真实窗口行为、`attrib` / Windows 文件属性与释放、`msvcrt` 文件锁、`windnd` 拖拽、注册表 / OneDrive 占用、Windows Tk 窗口与长路径、PowerShell 5 / `release.ps1` / `build.ps1`、PyInstaller onedir 包及 Release 附件。Linux 上的 Tk 窗口冒烟若受系统缺少 `tkinter` 限制，也不代表 Windows CI 结果。

## 5. 遗留

1. `feat/goodnotes-compose` 的两个过期断言需由该分支负责人应用上述最小补丁并经 Windows CI 复核；本分支不包含该修复。
2. 八个风险仍未修实现；后续每个风险修复时移除对应 `expectedFailure`，转为常规回归。
3. `output/notes` 是“恢复产出”还是“正式废弃并改重建入口”需要产品决策。
4. Release 附件实际哈希、PowerShell 发布脚本与 Windows 专有链路仍需 Windows 证据。
