"""Controller generation 语义测试：切库/重跑后旧 worker 不写盘，重复文件跳过。

运行：
    python -m unittest tests.test_controller_generation -v
"""

from __future__ import annotations

import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from config import Settings
from src import manifest, storage
from src.controller import Controller

try:  # start_batch 会导入识别层，识别层依赖 requests；缺依赖时跳过而不是误报失败
    import requests  # noqa: F401

    _HAS_REQUESTS = True
except ImportError:
    _HAS_REQUESTS = False


class _FakeConfig:
    """只暴露 Controller 需要的配置字段，避免测试依赖 tkinter / AppConfig。"""

    def __init__(self, root: Path, vault: Path | None = None, api_key: str = "") -> None:
        self.watch_dir = str(root / "inbox")
        self.output_dir = str(root / "output")
        self.vault_dir = str(vault or root / "vault")
        self.api_key = api_key

    def to_settings(self, offline: bool = False) -> Settings:
        settings = Settings(
            watch_dir=Path(self.watch_dir),
            output_dir=Path(self.output_dir),
            api_key=self.api_key,
            api_base="http://127.0.0.1",
            model="test-model",
        )
        settings.vault_root = self.vault_dir
        return settings


@unittest.skipUnless(_HAS_REQUESTS, "未安装 requests，无法导入识别层（pip install -r requirements.txt）")
class ControllerGenerationTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.events: list[tuple[str, dict]] = []
        self.controller = Controller(lambda kind, payload: self.events.append((kind, payload)))
        self.controller.apply_config(_FakeConfig(self.root))
        (self.root / "inbox").mkdir(parents=True)

    def tearDown(self) -> None:
        self.controller.shutdown()
        self._tmp.cleanup()

    def _source(self, name: str, data: bytes | None = None) -> Path:
        path = self.root / "inbox" / name
        path.write_bytes(data if data is not None else f"fake-{name}".encode("utf-8"))
        return path

    def _wait_worker(self) -> None:
        worker = self.controller._worker
        self.assertIsNotNone(worker)
        assert worker is not None
        worker.join(timeout=10)
        self.assertFalse(worker.is_alive(), "批处理线程未在超时内结束")

    def test_generation_bumps_only_when_vault_changes(self) -> None:
        baseline = self.controller.generation
        self.controller.apply_config(_FakeConfig(self.root))  # 同一 vault：不变
        self.assertEqual(self.controller.generation, baseline)

        self.controller.apply_config(_FakeConfig(self.root, vault=self.root / "vault2"))
        self.assertEqual(self.controller.generation, baseline + 1)

    def test_stale_worker_stops_writing_after_generation_bump(self) -> None:
        """旧 worker 在第一个文件处理期间遇到切库，必须放弃剩余文件的写入。"""
        first = self._source("a.png")
        second = self._source("b.png")
        calls: list[Path] = []

        def fake_process(source, settings, **kwargs):
            calls.append(Path(source))
            self.controller.bump_generation()  # 模拟处理中切库
            return [self.root / "vault" / "a.md"]

        with mock.patch("main.process_source", side_effect=fake_process):
            self.assertTrue(self.controller.start_batch([first, second]))
            self._wait_worker()

        self.assertEqual(calls, [first])
        done = [payload for kind, payload in self.events if kind == "done"]
        self.assertEqual(len(done), 1)
        self.assertTrue(done[0].get("superseded"))
        self.assertEqual(done[0]["batch"]["generation"], 1)

    def test_done_source_with_same_sha_is_skipped(self) -> None:
        source = self._source("done.png", b"same-content")
        self.controller.apply_config(_FakeConfig(self.root, api_key="test-key"))
        settings = self.controller._config.to_settings()
        note = settings.vault_dir / "a.md"
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text("---\ntitle: 已完成 ---\n", encoding="utf-8")
        manifest.write_manifest(
            settings.output_dir,
            source,
            source_id=manifest.source_id_for(source),
            source_type="image",
            recognition_mode="real",
            pages_total=1,
            pages_ok=1,
            pages_failed=0,
            status="done",
            started_at="2026-12-18T10:00:00",
            vault_dir=str(settings.vault_dir),
            notes=[str(note)],
            source_sha256=storage.sha256_file(source),
        )

        with mock.patch("main.process_source") as process_source:
            self.assertTrue(self.controller.start_batch([source]))
            self._wait_worker()

        process_source.assert_not_called()
        done = [payload for kind, payload in self.events if kind == "done"]
        self.assertEqual(done[0]["skipped"], 1)
        self.assertEqual(done[0]["files"], 0)
        self.assertEqual(done[0]["files_failed"], 0)

    def test_mock_done_does_not_skip_real_controller_import(self) -> None:
        """GUI 经 Controller 的真实导入也不得被 mock-done 记录跳过。"""
        source = self._source("mock-done.png", b"mock-then-real")
        settings = self.controller._config.to_settings()
        note = settings.vault_dir / "mock.md"
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text("---\ntitle: mock ---\n", encoding="utf-8")
        manifest.write_manifest(
            settings.output_dir,
            source,
            source_id=manifest.source_id_for(source),
            source_type="image",
            recognition_mode="mock",
            pages_total=1,
            pages_ok=1,
            pages_failed=0,
            status="done",
            started_at="2026-12-18T10:00:00",
            vault_dir=str(settings.vault_dir),
            notes=[str(note)],
            source_sha256=storage.sha256_file(source),
        )
        self.controller.apply_config(_FakeConfig(self.root, api_key="test-key"))

        with mock.patch("main.process_source", return_value=[note]) as process_source:
            self.assertTrue(self.controller.start_batch([source]))
            self._wait_worker()

        process_source.assert_called_once()
        self.assertFalse(process_source.call_args.kwargs["mock"])

    def test_changed_content_is_not_skipped(self) -> None:
        """清单记录的是旧内容摘要时，即使还有清单也必须重新处理。"""
        source = self._source("changed.png", b"new-content")
        settings = self.controller._config.to_settings()
        manifest.write_manifest(
            settings.output_dir,
            source,
            source_id=manifest.source_id_for(source),
            source_type="image",
            recognition_mode="real",
            pages_total=1,
            pages_ok=1,
            pages_failed=0,
            status="done",
            started_at="2026-12-18T10:00:00",
            vault_dir=str(settings.vault_dir),
            notes=[str(settings.vault_dir / "a.md")],
            source_sha256="0" * 64,
        )

        calls: list[Path] = []

        def fake_process(path, settings, **kwargs):
            calls.append(Path(path))
            return []

        with mock.patch("main.process_source", side_effect=fake_process):
            self.assertTrue(self.controller.start_batch([source]))
            self._wait_worker()

        self.assertEqual(calls, [source])

    def test_batch_events_are_emitted(self) -> None:
        source = self._source("event.png")
        with mock.patch("main.process_source", return_value=[self.root / "vault" / "event.md"]):
            self.assertTrue(self.controller.start_batch([source]))
            self._wait_worker()

        kinds = [kind for kind, _payload in self.events]
        self.assertIn("file", kinds)
        self.assertIn("done", kinds)
        done = [payload for kind, payload in self.events if kind == "done"][0]
        self.assertEqual(done["files"], 1)
        self.assertFalse(done["superseded"])


if __name__ == "__main__":
    unittest.main()
