"""写盘原子性测试：先测异常路径，再测并发与正常路径。

运行：
    python -m unittest tests.test_storage -v
"""

from __future__ import annotations

import hashlib
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from src import storage


class AtomicWriteTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _temp_files(self) -> list[str]:
        return sorted(p.name for p in self.root.iterdir() if p.name.endswith(storage.TEMP_SUFFIX))

    def test_write_creates_parent_and_content(self) -> None:
        target = self.root / "课程" / "笔记.md"
        storage.atomic_write_text(target, "正文\n")
        self.assertEqual(target.read_text(encoding="utf-8"), "正文\n")
        self.assertEqual(self._temp_files(), [])

    def test_replace_failure_keeps_original_and_cleans_temp(self) -> None:
        """模拟替换阶段失败：原文件必须保持旧内容，临时文件必须清理。"""
        target = self.root / "note.md"
        target.write_text("旧内容", encoding="utf-8")

        with mock.patch("src.storage.os.replace", side_effect=OSError("模拟替换失败")):
            with self.assertRaises(OSError):
                storage.atomic_write_text(target, "新内容")

        self.assertEqual(target.read_text(encoding="utf-8"), "旧内容")
        self.assertEqual(self._temp_files(), [])

    def test_fsync_failure_keeps_original_and_cleans_temp(self) -> None:
        """模拟写到一半磁盘出错（断电等价路径）：不得截断原文件。"""
        target = self.root / "note.md"
        target.write_text("旧内容", encoding="utf-8")

        with mock.patch("src.storage.os.fsync", side_effect=OSError("模拟断电")):
            with self.assertRaises(OSError):
                storage.atomic_write_text(target, "新内容")

        self.assertEqual(target.read_text(encoding="utf-8"), "旧内容")
        self.assertEqual(self._temp_files(), [])

    def test_keyboard_interrupt_mid_write_cleans_temp(self) -> None:
        """Ctrl+C / 进程中断也不能留下半截文件或临时文件。"""
        target = self.root / "note.md"
        target.write_text("旧内容", encoding="utf-8")

        with mock.patch("src.storage.os.fsync", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                storage.atomic_write_text(target, "新内容" * 1000)

        self.assertEqual(target.read_text(encoding="utf-8"), "旧内容")
        self.assertEqual(self._temp_files(), [])

    def test_success_fsyncs_parent_dir(self) -> None:
        target = self.root / "note.md"
        with mock.patch("src.storage._fsync_dir") as fsync_dir:
            storage.atomic_write_text(target, "内容")
        fsync_dir.assert_called_once_with(self.root)
        self.assertTrue(target.is_file())

    def test_concurrent_writes_end_with_complete_file(self) -> None:
        """并发写同一路径：最终内容必须等于某一次完整写入，不能是拼接/半截。"""
        target = self.root / "note.md"
        payloads = [f"线程{i}-" + ("内容" * 2000) for i in range(8)]
        barrier = threading.Barrier(len(payloads))
        errors: list[BaseException] = []

        def writer(text: str) -> None:
            try:
                barrier.wait(timeout=5)
                storage.atomic_write_text(target, text)
            except BaseException as exc:  # 线程里的异常带回主线程断言
                errors.append(exc)

        threads = [threading.Thread(target=writer, args=(text,)) for text in payloads]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)

        self.assertEqual(errors, [])
        self.assertIn(target.read_text(encoding="utf-8"), payloads)
        self.assertEqual(self._temp_files(), [])

    def test_atomic_write_json_roundtrip(self) -> None:
        target = self.root / "manifest.json"
        payload = {"schema": 2, "notes": ["a.md", "b.md"], "中文": True}
        storage.atomic_write_json(target, payload)
        self.assertEqual(json.loads(target.read_text(encoding="utf-8")), payload)
        self.assertEqual(self._temp_files(), [])

    def test_sha256_file_matches_hashlib(self) -> None:
        target = self.root / "blob.bin"
        data = b"noteflow-sha256" * 1000
        target.write_bytes(data)
        self.assertEqual(storage.sha256_file(target), hashlib.sha256(data).hexdigest())


class WriteGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_stale_generation_write_is_dropped(self) -> None:
        gate = storage.WriteGate()
        stale = gate.generation
        gate.bump()
        target = self.root / "note.md"

        self.assertFalse(gate.write_text(target, "旧任务内容", generation=stale))
        self.assertFalse(target.exists())

        self.assertTrue(gate.write_text(target, "新任务内容", generation=gate.generation))
        self.assertEqual(target.read_text(encoding="utf-8"), "新任务内容")

    def test_write_json_respects_generation(self) -> None:
        gate = storage.WriteGate()
        stale = gate.generation
        gate.bump()
        target = self.root / "state.json"

        self.assertFalse(gate.write_json(target, {"stale": True}, generation=stale))
        self.assertFalse(target.exists())
        self.assertTrue(gate.write_json(target, {"fresh": True}, generation=gate.generation))

    def test_generation_without_snapshot_always_writes(self) -> None:
        gate = storage.WriteGate()
        target = self.root / "note.md"
        self.assertTrue(gate.write_text(target, "无快照"))
        self.assertEqual(gate.generation, 0)


if __name__ == "__main__":
    unittest.main()
