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
    finished_at: str | None = None,
) -> None:
    note_path = Path(vault_dir or settings.vault_dir) / "old.md"
    if pages_ok:
        note_path.parent.mkdir(parents=True, exist_ok=True)
        note_path.write_text("---\ntitle: old ---\n", encoding="utf-8")
    target = manifest.write_manifest(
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
        notes=[str(note_path)] if pages_ok else [],
        source_sha256=storage.sha256_file(source),
        model="test-model",
    )
    if target and finished_at:
        payload = json.loads(target.read_text(encoding="utf-8"))
        payload["finished_at"] = finished_at
        target.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


class Stage0RiskTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.settings = _settings(self.root)
        self.source = self.settings.watch_dir / "same.png"
        self.source.write_bytes(b"stage0-red-source")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_mock_done_manifest_does_not_skip_real_import(self) -> None:
        """风险 1（T1-2）：CLI 的 mock-done 记录不得阻断真实导入。"""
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

    def test_same_basename_from_different_sources_does_not_overwrite(self) -> None:
        """风险 2（T1-4）：source_id 不同的同名来源另存，第一篇正文不变。"""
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

    def test_rearchive_preserves_manual_edit_inside_generated_section(self) -> None:
        """风险 3（T1-4）：人工修改不被覆盖，新生成稿进入库外 pending。"""
        meta = {"source": "manual.png", "source_id": "manual-source", "course": "数学"}
        target = organizer.archive_note(_note(), meta, self.settings)
        original = target.read_text(encoding="utf-8")
        edited = original.replace("原始正文", "原始正文\n\n人工补充：不要在重新识别时丢掉我。")
        self.assertNotEqual(edited, original)
        target.write_text(edited, encoding="utf-8")

        with self.assertRaises(organizer.ManualEditConflict) as caught:
            organizer.archive_note(_note("阶段 0 标题", "重新识别的新正文"), meta, self.settings)

        self.assertIn("人工补充：不要在重新识别时丢掉我。", target.read_text(encoding="utf-8"))
        pending = caught.exception.pending
        self.assertTrue(pending.is_file())
        self.assertIn("重新识别的新正文", pending.read_text(encoding="utf-8"))
        self.assertNotIn("人工补充：不要在重新识别时丢掉我。", pending.read_text(encoding="utf-8"))
        with self.assertRaises(organizer.ManualEditConflict) as repeated:
            organizer.archive_note(_note("阶段 0 标题", "重新识别的新正文"), meta, self.settings)
        self.assertEqual(repeated.exception.pending, pending, "相同冲突不得重复生成副本")

    def test_unmodified_rearchive_updates_but_missing_history_is_deferred(self) -> None:
        """T1-4：未改受管稿可更新；缺历史记录的旧稿不覆盖，进入 pending。"""
        meta = {"source": "repeat.png", "source_id": "repeat-source", "course": "数学"}
        target = organizer.archive_note(_note(content="第一次识别"), meta, self.settings)
        organizer.archive_note(_note(content="第二次识别"), meta, self.settings)
        self.assertIn("第二次识别", target.read_text(encoding="utf-8"))

        legacy_meta = {"source": "legacy.png", "course": "数学"}
        legacy = organizer.archive_note(_note("旧稿", "旧正文"), legacy_meta, self.settings)
        registry_path = organizer._guard_registry_path(self.settings)
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        registry.pop(str(legacy.resolve()))
        registry_path.write_text(json.dumps(registry), encoding="utf-8")
        legacy.write_text(
            legacy.read_text(encoding="utf-8") + "\n旧稿人工补充\n", encoding="utf-8"
        )

        before = legacy.read_bytes()
        with self.assertRaises(organizer.ManualEditConflict):
            organizer.archive_note(_note("旧稿", "更新正文"), legacy_meta, self.settings)
        self.assertEqual(legacy.read_bytes(), before)
        pending = list((self.settings.output_dir / "pending").glob("旧稿-*.md"))
        self.assertEqual(len(pending), 1)
        self.assertIn("更新正文", pending[0].read_text(encoding="utf-8"))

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

    def test_watch_retries_partial_and_zero_output_results(self) -> None:
        """风险 4（T1-3）：partial / failed 不写已处理缓存，再次事件可重试。"""
        outcomes = {
            status: self._assert_watch_retry_for_status(status, pages_ok, pages_failed)
            for status, pages_ok, pages_failed in (("partial", 1, 1), ("failed", 0, 1))
        }
        self.assertEqual(outcomes, {"partial": True, "failed": True})

    def test_watch_retry_limit_stops_and_survives_restart(self) -> None:
        """T1-3：达到上限后不再入队，重试次数落盘且可发送可见通知。"""
        root = self.root / "retry-limit"
        root.mkdir()
        settings = _settings(root)
        settings.watch_retry_max_attempts = 2
        source = settings.watch_dir / "limited.png"
        source.write_bytes(b"limited-source")
        calls: list[Path] = []
        exhausted: list[tuple[Path, int]] = []

        def processor(path: Path) -> None:
            calls.append(path)

        folder = watcher.FolderWatcher(settings, processor=processor)
        folder.on_retry_exhausted = lambda path, attempts: exhausted.append((path, attempts))
        folder._worker.start()
        try:
            for _ in range(2):
                folder.submit(source)
                folder._queue.join()
            folder.submit(source)
            self.assertEqual(len(calls), 2, "第三次发现不得再次调用处理器")
            self.assertEqual(exhausted, [(source.resolve(), 2)])
        finally:
            folder.stop()

        restarted = watcher.FolderWatcher(settings, processor=processor)
        with mock.patch.object(restarted._queue, "put") as put:
            restarted.submit(source)
            put.assert_not_called()
        self.assertEqual(restarted._retry_registry.attempts(source), 2)

    def test_monthly_report_excludes_manifests_from_another_vault(self) -> None:
        """风险 5（M4 单库口径提前落地）：页数、处理天数、失败均不跨库。"""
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
            finished_at="2026-12-29T09:01:00",
        )

        data = report.build_monthly(
            current,
            "2026-12",
            manifest_dir=self.settings.output_dir / "manifests",
        )

        self.assertEqual(data["kpi"]["pages"], 1, "旧库的 7 页不得计入当前库")
        self.assertEqual(data["kpi"]["processing_days"], 1, "旧库处理天数不得计入当前库")
        self.assertEqual(data["recent_failures"], [], "旧库失败记录不得计入当前库")

    def test_index_overview_and_link_refresh_preserve_existing_user_content(self) -> None:
        """风险 6（T1-5）：未登记的索引/总览/用户笔记不得被自动覆盖。"""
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

    def test_dpapi_failure_is_not_saved_as_plaintext_with_encrypted_message(self) -> None:
        """风险 7（T1-1）：DPAPI 失败阻止保存，原配置不变且无成功提示。"""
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
            api_key_enc="",
            api_key_last4="",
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
            errors=[],
            _close=lambda: None,
        )
        messages = []
        dialog._error = lambda text: dialog.errors.append(str(text))
        config_path = app_dir / "config.json"
        app_dir.mkdir(parents=True, exist_ok=True)
        original_bytes = b'{"api_key": "old-setting"}\n'
        config_path.write_bytes(original_bytes)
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

        self.assertEqual(config_path.read_bytes(), original_bytes, "加密失败不得替换原配置")
        self.assertEqual(messages, [], "保存失败不得显示成功提示")
        self.assertEqual(len(dialog.errors), 1)
        self.assertIn("加密失败", dialog.errors[0])
        self.assertIn("仅在本次会话有效", dialog.errors[0])
        self.assertEqual(config.api_key, key, "当前会话应保留新 Key 供本次识别")
        self.assertEqual(config.api_key_enc, "")

    def test_non_windows_plaintext_requires_explicit_opt_in(self) -> None:
        """T1-1：非 Windows 默认拒绝明文；显式环境变量只用于一次性迁移。"""
        path = self.root / "appdata" / "config.json"
        config = appconfig.AppConfig(api_key="sk-secret")
        with (
            mock.patch.object(sys, "platform", "linux"),
            mock.patch.object(appconfig, "app_data_dir", return_value=path.parent),
            mock.patch.dict("os.environ", {}, clear=False),
        ):
            import os

            os.environ.pop("NOTEFLOW_ALLOW_PLAINTEXT_KEY", None)
            with self.assertRaises(appconfig.SecretStorageError):
                config.save()
            self.assertFalse(path.exists())

            os.environ["NOTEFLOW_ALLOW_PLAINTEXT_KEY"] = "1"
            config.save()
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["api_key"], "sk-secret")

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
