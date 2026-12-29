"""v0.4.0 阶段 0：八个仍复现风险的最小红测（只固定契约，不修业务实现）。

这些用例当前都必须以 ``expectedFailure`` 结束，因此全量 pytest 仍为绿色；
它们不是新功能的验收测试，也不代表对应风险已被接受。每条用例的 docstring
都写明了解除条件。修复实现后，应去掉对应装饰器并把断言转为常规回归测试。

运行：
    python -m pytest tests/test_v04_stage0_red.py -q -rs
    python -m unittest tests.test_v04_stage0_red -v

核验红测本身（临时移除 expectedFailure 后）：
    python -m pytest tests/test_v04_stage0_red.py -q --runxfail

Windows 专有项不在本文件中调用真实 DPAPI；密钥用例只注入加密异常。
"""

from __future__ import annotations

import importlib
import json
import sys
import tempfile
import types
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from config import Settings
from src import appconfig, manifest, organizer, report, storage, watcher


def _load_settings_dialog():
    """导入设置弹窗；无 Tk 的最小 Linux 只在导入期使用控件桩，不验证渲染。"""
    try:
        import tkinter  # noqa: F401
    except ModuleNotFoundError as exc:
        if exc.name != "tkinter":
            raise

        class _Widget:
            pass

        tk_module = types.ModuleType("tkinter")
        tk_module.TclError = RuntimeError
        tk_module.__getattr__ = lambda _name: _Widget
        font_module = types.ModuleType("tkinter.font")
        font_module.__getattr__ = lambda _name: _Widget
        ttk_module = types.ModuleType("tkinter.ttk")
        ttk_module.__getattr__ = lambda _name: _Widget
        filedialog_module = types.ModuleType("tkinter.filedialog")
        filedialog_module.__getattr__ = lambda _name: _Widget
        messagebox_module = types.ModuleType("tkinter.messagebox")
        messagebox_module.showinfo = lambda *args, **kwargs: None
        messagebox_module.showerror = lambda *args, **kwargs: None
        messagebox_module.showwarning = lambda *args, **kwargs: None
        messagebox_module.askyesno = lambda *args, **kwargs: False
        tk_module.font = font_module
        tk_module.ttk = ttk_module
        tk_module.filedialog = filedialog_module
        tk_module.messagebox = messagebox_module
        with mock.patch.dict(
            sys.modules,
            {
                "tkinter": tk_module,
                "tkinter.font": font_module,
                "tkinter.ttk": ttk_module,
                "tkinter.filedialog": filedialog_module,
                "tkinter.messagebox": messagebox_module,
            },
        ):
            module = importlib.import_module("src.ui.settings_dialog")
        # 导入完成后移除 UI 模块，避免它持有临时模块对象并影响后续真实 Tk 测试。
        sys.modules.pop("src.ui.settings_dialog", None)
        return module
    return importlib.import_module("src.ui.settings_dialog")


def _settings(root: Path, *, moc: bool = False) -> Settings:
    settings = Settings(
        watch_dir=root / "inbox",
        output_dir=root / "output",
        api_key="test-key",
        api_base="http://127.0.0.1",
        model="test-model",
    )
    settings.vault_root = str(root / "vault")
    settings.recognize_concurrency = 1
    settings.link_enabled = False
    settings.mindmap_mode = "off"
    settings.moc_enabled = moc
    settings.ensure_dirs()
    return settings


def _note(title: str = "阶段 0 标题", content: str = "原始正文") -> dict:
    return {
        "title": title,
        "sections": [
            {
                "heading": "要点",
                "level": 1,
                "content": content,
                "highlights": [],
                "subsections": [],
            }
        ],
        "arrows": [],
        "tags": ["阶段0"],
    }


def _write_manifest(
    settings: Settings,
    source: Path,
    *,
    source_id: str,
    mode: str,
    status: str,
    pages_ok: int = 1,
    pages_failed: int = 0,
    vault_dir: Path | None = None,
) -> None:
    manifest.write_manifest(
        settings.output_dir,
        source,
        source_id=source_id,
        source_type=source.suffix.lstrip(".") or "image",
        recognition_mode=mode,
        pages_total=pages_ok + pages_failed,
        pages_ok=pages_ok,
        pages_failed=pages_failed,
        status=status,
        started_at="2026-12-29T09:00:00",
        vault_dir=str(vault_dir or settings.vault_dir),
        notes=[str(settings.vault_dir / "old.md")] if pages_ok else [],
        source_sha256=storage.sha256_file(source),
        model="test-model",
    )


class Stage0RiskTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.settings = _settings(self.root)
        self.source = self.settings.watch_dir / "same.png"
        self.source.write_bytes(b"stage0-red-source")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    @unittest.expectedFailure
    def test_mock_done_manifest_does_not_skip_real_import(self) -> None:
        """风险 1：mock-done 记录阻断真实导入。

        解除条件：CLI / Controller 的真实识别入口只复用与本次识别模式相符的
        done 结果（或明确提供“重新真实识别”路径）；mock / dry-run 的完成记录
        不得让 real 模式跳过。届时 ``_run_once`` 应调用一次 process_source。
        """
        source_id = manifest.source_id_for(self.source)
        _write_manifest(
            self.settings,
            self.source,
            source_id=source_id,
            mode="mock",
            status="done",
        )
        import main as cli

        with mock.patch.object(cli, "process_source", return_value=[self.source]) as process:
            cli._run_once(self.settings, mock=False, dry_run=False, max_pages=0)

        process.assert_called_once()

    @unittest.expectedFailure
    def test_same_basename_from_different_sources_does_not_overwrite(self) -> None:
        """风险 2：不同目录的同名来源、不同内容互相覆盖。

        main.py 对单图写入 frontmatter 的 source 只有文件名；source_id 才能区分
        两个真实来源。解除条件：归档目标选择同时核对稳定来源身份（必要时在
        frontmatter 保留 source_id），同名但 source_id / 内容不同必须另存，
        且第一篇正文保持原样。
        """
        first = organizer.archive_note(
            _note("同名笔记", "来自目录 A"),
            {
                "source": "same.png",
                "source_id": "source-a",
                "source_file": "same.png",
                "course": "数学",
            },
            self.settings,
        )
        second = organizer.archive_note(
            _note("同名笔记", "来自目录 B"),
            {
                "source": "same.png",
                "source_id": "source-b",
                "source_file": "same.png",
                "course": "数学",
            },
            self.settings,
        )

        self.assertNotEqual(first, second)
        self.assertIn("来自目录 A", first.read_text(encoding="utf-8"))
        self.assertIn("来自目录 B", second.read_text(encoding="utf-8"))

    @unittest.expectedFailure
    def test_rearchive_preserves_manual_edit_inside_generated_section(self) -> None:
        """风险 3：人工补充在同一来源重新归档时丢失。

        现实现只保留思维导图之后的 trailing_lines；本用例把人工段落补在生成
        小节内。解除条件：同来源重归档能保留用户对正文的手工增改，或在覆盖前
        提供可恢复的合并 / 备份机制，使该段落不丢失。
        """
        meta = {"source": "manual.png", "course": "数学"}
        target = organizer.archive_note(_note(), meta, self.settings)
        original = target.read_text(encoding="utf-8")
        edited = original.replace("原始正文", "原始正文\n\n人工补充：不要在重新识别时丢掉我。")
        self.assertNotEqual(edited, original)
        target.write_text(edited, encoding="utf-8")

        organizer.archive_note(_note(), meta, self.settings)

        self.assertIn("人工补充：不要在重新识别时丢掉我。", target.read_text(encoding="utf-8"))

    def _assert_watch_retry_for_status(self, status: str, pages_ok: int, pages_failed: int) -> bool:
        """跑一次真实 watcher worker；返回未变化文件再次 submit 后是否仍排队。"""
        root = self.root / status
        root.mkdir()
        settings = _settings(root)
        source = settings.watch_dir / "watch.png"
        source.write_bytes(b"watch-source")
        source_id = manifest.source_id_for(source)
        processed = threading.Event()

        def processor(path: Path) -> None:
            _write_manifest(
                settings,
                path,
                source_id=source_id,
                mode="real",
                status=status,
                pages_ok=pages_ok,
                pages_failed=pages_failed,
            )
            processed.set()

        folder = watcher.FolderWatcher(settings, processor=processor)
        folder._worker.start()
        try:
            folder.submit(source)
            self.assertTrue(processed.wait(5), f"{status}: 首次处理未完成")
            folder._queue.join()
            with mock.patch.object(folder._queue, "put", wraps=folder._queue.put) as put:
                folder.submit(source)
                queued_again = put.call_count == 1
            folder._queue.join()
            return queued_again
        finally:
            folder.stop()

    @unittest.expectedFailure
    def test_watch_retries_partial_and_zero_output_results(self) -> None:
        """风险 4：监听部分产出 / 零产出后，文件不变就不再重试。

        两种状态都执行：partial=1 成功 + 1 失败；failed=0 成功 + 1 失败。
        解除条件：只有完整 done（且笔记产物仍有效）才写“已处理”注册表；
        partial / failed / 零产出在再次发现同一文件或点击重试时必须可重新入队。
        """
        outcomes = {
            status: self._assert_watch_retry_for_status(status, pages_ok, pages_failed)
            for status, pages_ok, pages_failed in (("partial", 1, 1), ("failed", 0, 1))
        }
        self.assertEqual(outcomes, {"partial": True, "failed": True})

    @unittest.expectedFailure
    def test_monthly_report_excludes_manifests_from_another_vault(self) -> None:
        """风险 5：月报混库：当前 vault 计入了旧 vault 的页数和失败记录。

        解除条件：build_monthly / 界面数据源按 manifest.vault_dir 或 notes 路径
        过滤当前 vault；切换笔记库后，其他库的 pages_ok、processing_days、
        recent_failures 不得混入。显式 --manifest-dir 的跨库用途需另行明确。
        """
        current = self.root / "current-vault"
        current.mkdir()
        (current / "current.md").write_text(
            "---\n"
            'title: "当前库笔记"\n'
            'course: "当前课程"\n'
            "created: 2026-12-03T09:00:00\n"
            "---\n\n# 当前库笔记\n",
            encoding="utf-8",
        )
        source = self.settings.watch_dir / "old-vault.pdf"
        source.write_bytes(b"old-vault-source")
        old_vault = self.root / "old-vault"
        old_vault.mkdir()
        _write_manifest(
            self.settings,
            source,
            source_id="old-vault-source",
            mode="real",
            status="failed",
            pages_ok=7,
            pages_failed=2,
            vault_dir=old_vault,
        )

        data = report.build_monthly(
            current,
            "2026-12",
            manifest_dir=self.settings.output_dir / "manifests",
        )

        self.assertEqual(data["kpi"]["pages"], 1, "旧库的 7 页不得计入当前库")
        self.assertEqual(data["recent_failures"], [], "旧库失败记录不得计入当前库")

    @unittest.expectedFailure
    def test_index_overview_and_link_refresh_preserve_existing_user_content(self) -> None:
        """风险 6：索引 / 总览 / 双链刷新无条件覆盖已有 vault 内容。

        解除条件：指向已有 vault 时，自动索引与总览需识别并保留用户内容（或在
        覆盖前明确备份 / 取得确认）；全量双链刷新不得丢弃用户笔记的未知
        frontmatter 字段与手工内容。本用例的三个标记都必须保留。
        """
        course_dir = self.settings.vault_dir / "数学"
        course_dir.mkdir(parents=True)
        index = course_dir / "数学 索引.md"
        overview = self.settings.vault_dir / "课程总览.md"
        index.write_text(
            "---\ntitle: 数学索引\ntype: moc\ncourse: 数学\n---\n\n"
            "# 数学\n\nSTAGE0_MANUAL_INDEX\n",
            encoding="utf-8",
        )
        overview.write_text(
            "---\ntitle: 课程总览\ntype: moc\n---\n\n"
            "# 课程总览\n\nSTAGE0_MANUAL_OVERVIEW\n",
            encoding="utf-8",
        )
        self.settings.moc_enabled = True
        organizer.archive_note(_note("自动笔记"), {"source": "auto.png", "course": "数学"}, self.settings)

        manual = self.settings.vault_dir / "手工笔记.md"
        manual.write_text(
            "---\n"
            'title: "手工笔记"\n'
            'course: "数学"\n'
            'source: "user.md"\n'
            "custom_field: STAGE0_MANUAL_FRONTMATTER\n"
            "---\n\n# 手工笔记\n\n保留我的自定义字段。\n",
            encoding="utf-8",
        )
        self.settings.link_enabled = True
        self.settings.link_min_notes = 0
        organizer.refresh_links(self.settings)

        preserved = {
            "index": "STAGE0_MANUAL_INDEX" in index.read_text(encoding="utf-8"),
            "overview": "STAGE0_MANUAL_OVERVIEW" in overview.read_text(encoding="utf-8"),
            "links": "custom_field: STAGE0_MANUAL_FRONTMATTER"
            in manual.read_text(encoding="utf-8"),
        }
        self.assertEqual(preserved, {"index": True, "overview": True, "links": True})

    @unittest.expectedFailure
    def test_dpapi_failure_is_not_saved_as_plaintext_with_encrypted_message(self) -> None:
        """风险 7：DPAPI 失败回退明文，设置弹窗仍称“已加密保存”。

        解除条件：加密失败时不得静默落明文；应阻止保存、要求用户明确选择降级，
        并让持久化状态与 UI 文案一致。本用例同时检查磁盘没有 api_key 明文，
        且成功弹窗不得再声称已完成 DPAPI 加密。
        """
        app_dir = self.root / "appdata"
        key = "sk-stage0-secret"

        class Var:
            def __init__(self, value):
                self.value = value

            def get(self):
                return self.value

        config = SimpleNamespace(
            output_dir=str(self.settings.output_dir),
            api_key="",
            api_key_verified=False,
            api_key_verified_at="",
            offline_mode=False,
            recognize_concurrency=1,
            cleanup_enabled=False,
            cleanup_mode="release",
            cleanup_delete_allowed=False,
            cleanup_retention_days=7,
            welcome_dismissed=False,
        )
        dialog = SimpleNamespace(
            watch_var=Var(str(self.settings.watch_dir)),
            vault_var=Var(str(self.settings.vault_dir)),
            base_var=Var("http://127.0.0.1"),
            model_var=Var("test-model"),
            key_var=Var(key),
            concurrency_var=Var("1"),
            cleanup_enabled_var=Var(False),
            cleanup_mode_var=Var("release"),
            cleanup_delete_allowed_var=Var(False),
            cleanup_retention_var=Var("7"),
            _config=config,
            _tested_key=None,
            _initial_key="",
            _on_saved=None,
            _error=lambda text: self.fail(f"设置保存出现错误：{text}"),
            _close=lambda: None,
        )
        messages = []
        settings_dialog = _load_settings_dialog()

        with (
            mock.patch.object(appconfig, "app_data_dir", return_value=app_dir),
            mock.patch.object(sys, "platform", "win32"),
            mock.patch.object(appconfig, "_dpapi_protect", side_effect=OSError("injected DPAPI failure")),
            mock.patch.object(
                settings_dialog.messagebox,
                "showinfo",
                side_effect=lambda *a, **k: messages.append(k.get("detail", a[-1])),
            ),
            mock.patch.object(settings_dialog.SettingsDialog, "_close", return_value=None),
        ):
            settings_dialog.SettingsDialog._save(dialog)
            saved = json.loads((app_dir / "config.json").read_text(encoding="utf-8"))

        problems = []
        if saved.get("api_key") == key:
            problems.append("DPAPI 失败后静默保存了明文")
        if any("已加密保存" in str(message) for message in messages):
            problems.append("明文降级时 UI 仍声称已加密")
        self.assertEqual(problems, [], "；".join(problems))

    @unittest.expectedFailure
    def test_mock_pipeline_emits_markdown_to_output_notes(self) -> None:
        """风险 8：正常识别链路从不产出 output/notes。

        解除条件：若保留 output/notes 作为重建来源，main / demo / Controller 的
        正常处理链路应在该目录留下与页对应的 Markdown；若决定废弃该目录，则需
        先修改产品契约、--rebuild-vault 默认来源和文档，再把本测试替换为明确的
        “不产出”约定，而不是让默认重建入口继续指向空目录。
        """
        sample = Path(__file__).parent / "sample_images" / "sample_note_01.png"
        source = self.settings.watch_dir / sample.name
        source.write_bytes(sample.read_bytes())
        import main as cli

        outputs = cli.process_source(source, self.settings, mock=True)
        self.assertTrue(outputs, "前置条件：mock 链路应至少归档一篇笔记")

        notes = list(self.settings.notes_dir.glob("*.md"))
        self.assertTrue(notes, f"{self.settings.notes_dir} 应有 Markdown 中间产物，实际为空")


if __name__ == "__main__":
    unittest.main()
