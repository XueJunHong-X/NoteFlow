"""v0.3.0 第 5 阶段局部测试：异常路径、并发竞态与演示页静态红线。

覆盖：
- 写盘替换重试耗尽后的可读错误、原文件保留与临时文件清理
- 清单损坏 / 非对象 / 未知 schema / 错名 / 来源消失时的降级
- 内容摘要去重跳过损坏与错名清单；改 mtime、改内容后的重复投递判定
- 同名归档覆盖保护、索引刷新不碰用户文件、课程名路径穿越收敛在 vault 内
- 空 PDF、零字节图片的文件级/页级失败与退出码
- 超长 ASCII 标题截断归档、长中文标题的 Windows 单目录项上限
- 8 线程并发同名归档、清单原子写与去重扫描并发
- 交互演示 HTML 的静态红线（无外链、无网络调用、无 Key、四失败态、坏链预设）
- 失败留痕写入失败时不中断主流程

运行：
    python -m pytest tests/test_v03_stage5.py -q
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from config import Settings
from src import contracts, failure_log, manifest, organizer, storage

BASE_DIR = Path(__file__).resolve().parents[1]
SAMPLE_DIR = Path(__file__).resolve().parent / "sample_images"

_HAS_PIPELINE = all(
    importlib.util.find_spec(name) is not None
    for name in ("requests", "cv2", "numpy", "PIL")
)
_HAS_PDF = all(
    importlib.util.find_spec(name) is not None
    for name in ("pymupdf", "PIL", "numpy")
)


def _settings(root: Path, vault: Path | None = None) -> Settings:
    settings = Settings(
        watch_dir=root / "inbox",
        output_dir=root / "output",
        api_key="",
        api_base="http://127.0.0.1",
        model="test-model",
    )
    settings.vault_root = str(vault or root / "vault")
    settings.recognize_concurrency = 1
    settings.link_enabled = False
    settings.ensure_dirs()
    return settings


def _note_payload(title: str, content: str = "正文内容") -> dict:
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
        "tags": ["笔记"],
    }


def _failures(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class _TempCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()


class AtomicWriteExhaustionTests(_TempCase):
    def test_replace_retry_exhaustion_reports_readable_error_and_cleans_temp(self) -> None:
        """os.replace 连续 PermissionError：重试耗尽后报可读中文错误，原文件不变且无临时残留。"""
        target = self.root / "note.md"
        target.write_text("旧内容\n", encoding="utf-8")
        policy = storage.WriteRetryPolicy(retries=2, base_delay=0.0, max_delay=0.0, jitter=False)

        with mock.patch.object(
            storage.os, "replace", side_effect=PermissionError(13, "locked")
        ) as fake_replace:
            with self.assertRaises(PermissionError) as ctx:
                storage.atomic_write_text(target, "新内容\n", retry_policy=policy)

        self.assertEqual(fake_replace.call_count, 3, "首次 + 2 次重试后应停止")
        message = str(ctx.exception)
        self.assertIn("重试 3 次后仍无法替换", message)
        self.assertIn("原文件未被替换", message)
        self.assertIn(str(target), message)
        self.assertEqual(target.read_text(encoding="utf-8"), "旧内容\n")
        temps = sorted(p.name for p in self.root.rglob(f"*{storage.TEMP_SUFFIX}"))
        self.assertEqual(temps, [], "重试耗尽后必须清理临时文件")


class ManifestCorruptionTests(_TempCase):
    def setUp(self) -> None:
        super().setUp()
        self.output = self.root / "output"
        self.source = self.root / "inbox" / "note.png"
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(b"\x89PNG\r\n\x1a\n-content")

    def test_read_manifest_handles_corrupt_non_dict_and_unknown_schema(self) -> None:
        """清单为坏 JSON / 数组 / null / 未知 schema / source_id 不符时返回 None 而不抛异常。"""
        path = manifest.manifest_path(self.output, "bad")
        path.parent.mkdir(parents=True, exist_ok=True)
        payloads = [
            "{不是合法 json",
            "[]",
            "null",
            '{"schema": 99, "source_id": "bad"}',
            '{"schema": 2, "source_id": "other"}',
        ]
        for text in payloads:
            path.write_text(text, encoding="utf-8")
            self.assertIsNone(manifest.read_manifest(self.output, "bad"), text)
            self.assertEqual(path.read_text(encoding="utf-8"), text, "读取失败不应改写原清单")

    def test_manifest_write_returns_none_when_source_disappears(self) -> None:
        """写清单前来源文件消失：只记警告并返回 None，不能中断主流程。"""
        missing = self.root / "inbox" / "gone.png"
        with self.assertLogs("src.manifest", level="WARNING"):
            result = manifest.write_manifest(
                self.output,
                missing,
                source_id="sid",
                source_type="image",
                recognition_mode="mock",
                pages_total=1,
                pages_ok=1,
                pages_failed=0,
                status=contracts.STATUS_DONE,
                started_at="2026-12-21T10:00:00",
                vault_dir=str(self.root / "vault"),
                notes=[],
            )
        self.assertIsNone(result)
        self.assertFalse((manifest.manifest_dir(self.output) / "sid.json").exists())

    def test_dedupe_content_index_skips_corrupt_and_misnamed_manifests(self) -> None:
        """去重扫描遇到损坏、错名、非 done 清单必须跳过；合法 done 清单仍能命中。"""
        digest = hashlib.sha256(self.source.read_bytes()).hexdigest()
        directory = manifest.manifest_dir(self.output)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "corrupt.json").write_text("{broken", encoding="utf-8")
        (directory / "wrongname.json").write_text(
            json.dumps(
                {
                    "schema": 2,
                    "source_id": "other",
                    "status": contracts.STATUS_DONE,
                    "source_sha256": digest,
                }
            ),
            encoding="utf-8",
        )
        (directory / "partial.json").write_text(
            json.dumps(
                {
                    "schema": 2,
                    "source_id": "partial",
                    "status": contracts.STATUS_PARTIAL,
                    "source_sha256": digest,
                }
            ),
            encoding="utf-8",
        )
        self.assertFalse(manifest.already_done(self.output, self.source))

        (directory / "doneid.json").write_text(
            json.dumps(
                {
                    "schema": 2,
                    "source_id": "doneid",
                    "status": contracts.STATUS_DONE,
                    "source_sha256": digest,
                }
            ),
            encoding="utf-8",
        )
        self.assertTrue(manifest.already_done(self.output, self.source))

    def test_redelivery_same_bytes_after_touch_still_dedupes_and_changed_bytes_reprocesses(self) -> None:
        """只改 mtime 不改内容仍按 sha256 去重；内容变化后必须重新处理。"""
        manifest.write_manifest(
            self.output,
            self.source,
            source_id=manifest.source_id_for(self.source),
            source_type="image",
            recognition_mode="mock",
            pages_total=1,
            pages_ok=1,
            pages_failed=0,
            status=contracts.STATUS_DONE,
            started_at="2026-12-21T10:00:00",
            vault_dir=str(self.root / "vault"),
            notes=[str(self.root / "vault" / "note.md")],
            source_sha256=storage.sha256_file(self.source),
        )
        self.assertTrue(manifest.already_done(self.output, self.source))

        old_id = manifest.source_id_for(self.source)
        stat = self.source.stat()
        os.utime(
            self.source,
            ns=(stat.st_atime_ns + 10_000_000, stat.st_mtime_ns + 10_000_000),
        )
        self.assertNotEqual(manifest.source_id_for(self.source), old_id, "mtime 变化应改变路径指纹")
        self.assertTrue(manifest.already_done(self.output, self.source), "同内容换 mtime 仍应去重")

        with self.source.open("ab") as handle:
            handle.write(b"-changed")
        self.assertFalse(manifest.already_done(self.output, self.source), "内容变化必须重跑")


class ArchiveEdgeGuardTests(_TempCase):
    def setUp(self) -> None:
        super().setUp()
        self.settings = _settings(self.root)

    def test_archive_note_does_not_overwrite_other_source_same_title(self) -> None:
        """同课程同标题但来源不同：第二篇加序号另存，原笔记与索引均保留两篇。"""
        first = organizer.archive_note(
            _note_payload("同名", "来自 A 的正文"),
            {"source": "a.png", "source_type": "image", "course": "高等数学", "subject": "数学"},
            self.settings,
        )
        second = organizer.archive_note(
            _note_payload("同名", "来自 B 的正文"),
            {"source": "b.png", "source_type": "image", "course": "高等数学", "subject": "数学"},
            self.settings,
        )
        self.assertEqual(first.name, "同名.md")
        self.assertEqual(second.name, "同名-2.md")
        self.assertTrue(first.is_file() and second.is_file())
        self.assertIn("来自 A 的正文", first.read_text(encoding="utf-8"))
        self.assertIn("来自 B 的正文", second.read_text(encoding="utf-8"))
        index = (self.settings.vault_dir / "高等数学" / "高等数学 索引.md").read_text(encoding="utf-8")
        self.assertEqual(index.count("- [["), 2, index)

    def test_index_refresh_preserves_user_files_in_vault(self) -> None:
        """索引/总览刷新只写自己的自动文件，不修改同目录下用户手写文件。"""
        vault = self.settings.vault_dir
        manual_course = vault / "高等数学" / "我的总结.md"
        manual_course.parent.mkdir(parents=True, exist_ok=True)
        manual_course.write_text("# 我的总结\n\n用户手写内容，NoteFlow 不应改动。\n", encoding="utf-8")
        manual_overview = vault / "课程总览-草稿.md"
        manual_overview.write_text("# 我的草稿\n\n不要覆盖。\n", encoding="utf-8")
        before = {
            manual_course: manual_course.read_bytes(),
            manual_overview: manual_overview.read_bytes(),
        }

        target = organizer.archive_note(
            _note_payload("自动笔记", "自动正文"),
            {"source": "auto.png", "source_type": "image", "course": "高等数学", "subject": "数学"},
            self.settings,
        )
        self.assertTrue(target.is_file())
        self.assertTrue((vault / "高等数学" / "高等数学 索引.md").is_file())
        self.assertTrue((vault / "课程总览.md").is_file())
        for path, content in before.items():
            self.assertEqual(path.read_bytes(), content, f"用户文件被改动: {path}")

    def test_course_path_traversal_is_confined_to_vault(self) -> None:
        """课程名里的 ../ 与路径分隔符必须被清洗，归档产物不能逃出 vault。"""
        target = organizer.archive_note(
            _note_payload("穿越测试", "正文"),
            {"source": "x.png", "source_type": "image", "course": "../../escape", "subject": "数学"},
            self.settings,
        )
        vault = self.settings.vault_dir.resolve()
        self.assertTrue(target.resolve().is_relative_to(vault), str(target))
        self.assertEqual(target.resolve().parent.parent, vault)
        self.assertFalse((self.root / "escape").exists())
        self.assertFalse((self.root.parent / "escape").exists())

    def test_long_ascii_title_is_truncated_and_archives(self) -> None:
        """长文档页的超长标题在路径超阈值时截断并追加哈希，正文/frontmatter 标题仍完整。"""
        long_title = "LongLectureTitle_" * 30
        target = organizer.archive_note(
            _note_payload(long_title, "正文"),
            {
                "source": "long.pdf 第 1 页",
                "source_file": "long.pdf",
                "source_type": "pdf",
                "course": "高等数学",
                "subject": "数学",
            },
            self.settings,
            document="lecture",
        )
        self.assertTrue(target.is_file())
        self.assertLessEqual(len(str(target)), organizer.PATH_TRUNCATE_THRESHOLD)
        self.assertLessEqual(len(target.name), 240)
        self.assertIn(long_title, target.read_text(encoding="utf-8"), "正文/frontmatter 标题仍需完整")

        from src import markdown_gen

        cjk_title = "超长中文标题" * 100
        clean = markdown_gen.sanitize_filename(cjk_title)
        utf16_units = len(clean.encode("utf-16-le", "surrogatepass")) // 2
        self.assertLessEqual(utf16_units, markdown_gen.MAX_FILENAME_LENGTH)

    def test_concurrent_same_title_archives_get_unique_files(self) -> None:
        """8 线程同时归档同课程同标题：全部成功、文件互不覆盖、索引列出 8 篇。"""
        threads: list[threading.Thread] = []
        results: list[tuple[int, Path]] = []
        errors: list[BaseException] = []
        lock = threading.Lock()
        barrier = threading.Barrier(8)

        def work(index: int) -> None:
            try:
                barrier.wait(timeout=5)
                path = organizer.archive_note(
                    _note_payload("并发同名", f"并发正文{index}"),
                    {
                        "source": f"s{index}.png",
                        "source_type": "image",
                        "course": "高等数学",
                        "subject": "数学",
                    },
                    self.settings,
                )
                with lock:
                    results.append((index, path))
            except BaseException as exc:  # 收集线程内异常交给主线程断言
                with lock:
                    errors.append(exc)

        for index in range(8):
            thread = threading.Thread(target=work, args=(index,))
            threads.append(thread)
            thread.start()
        for thread in threads:
            thread.join(timeout=15)

        self.assertEqual(errors, [])
        self.assertEqual(len(results), 8)
        paths = [path for _index, path in results]
        self.assertEqual(len(set(paths)), 8, "并发归档出现了路径碰撞")
        for index, path in results:
            self.assertTrue(path.is_file())
            self.assertIn(f"并发正文{index}", path.read_text(encoding="utf-8"))
        index_text = (
            self.settings.vault_dir / "高等数学" / "高等数学 索引.md"
        ).read_text(encoding="utf-8")
        self.assertEqual(index_text.count("- [["), 8, index_text)


class DedupeRaceTests(_TempCase):
    def test_dedupe_scan_survives_concurrent_atomic_manifest_writes(self) -> None:
        """清单原子写与去重扫描并发：读端只会看到 None 或完整清单，不出现半截 JSON。"""
        output = self.root / "output"
        source = self.root / "inbox" / "race.png"
        source.parent.mkdir(parents=True)
        source.write_bytes(b"\x89PNG\r\n\x1a\nrace")
        source_id = manifest.source_id_for(source)
        digest = storage.sha256_file(source)
        errors: list[BaseException] = []
        seen: list[object] = []
        stop = threading.Event()

        def writer() -> None:
            try:
                for index in range(24):
                    manifest.write_manifest(
                        output,
                        source,
                        source_id=source_id,
                        source_type="image",
                        recognition_mode="mock",
                        pages_total=1,
                        pages_ok=1,
                        pages_failed=0,
                        status=contracts.STATUS_DONE if index % 3 == 0 else contracts.STATUS_PARTIAL,
                        started_at="2026-12-21T10:00:00",
                        vault_dir=str(self.root / "vault"),
                        notes=[],
                        source_sha256=digest,
                    )
                manifest.write_manifest(
                    output,
                    source,
                    source_id=source_id,
                    source_type="image",
                    recognition_mode="mock",
                    pages_total=1,
                    pages_ok=1,
                    pages_failed=0,
                    status=contracts.STATUS_DONE,
                    started_at="2026-12-21T10:00:00",
                    vault_dir=str(self.root / "vault"),
                    notes=[],
                    source_sha256=digest,
                )
            except BaseException as exc:
                errors.append(exc)
            finally:
                stop.set()

        def reader() -> None:
            try:
                while not stop.is_set():
                    record = manifest.read_manifest(output, source_id)
                    if record is not None:
                        seen.append(record)
                    manifest.already_done(output, source)
            except BaseException as exc:
                errors.append(exc)

        writer_thread = threading.Thread(target=writer)
        reader_threads = [threading.Thread(target=reader) for _ in range(3)]
        writer_thread.start()
        for thread in reader_threads:
            thread.start()
        writer_thread.join(timeout=20)
        for thread in reader_threads:
            thread.join(timeout=5)

        self.assertEqual(errors, [])
        for record in seen:
            self.assertIsInstance(record, dict)
            self.assertEqual(record.get("source_id"), source_id)
            self.assertIn(record.get("status"), {contracts.STATUS_DONE, contracts.STATUS_PARTIAL})
        final = manifest.read_manifest(output, source_id)
        self.assertIsNotNone(final)
        assert final is not None
        self.assertEqual(final["status"], contracts.STATUS_DONE)
        self.assertTrue(manifest.already_done(output, source))


@unittest.skipUnless(_HAS_PDF, "缺少 PyMuPDF / Pillow，无法构造 PDF 用例")
class EmptyPdfTests(_TempCase):
    def test_corrupt_pdf_is_file_level_failure_and_exit_nonzero(self) -> None:
        """零字节 PDF：在拆页阶段失败，写 failed 清单与 failures.jsonl，批处理退出码 1。"""
        import main as cli

        settings = _settings(self.root)
        broken = settings.watch_dir / "empty.pdf"
        broken.write_bytes(b"")

        code = cli._run_once(settings, mock=True, dry_run=False, max_pages=0)
        self.assertEqual(code, 1)
        data = manifest.read_manifest(settings.output_dir, manifest.source_id_for(broken))
        self.assertIsNotNone(data)
        assert data is not None
        self.assertEqual(data["status"], contracts.STATUS_FAILED)
        self.assertEqual(data["pages_total"], 0)
        self.assertEqual(data["pages_ok"], 0)
        self.assertEqual(data["notes"], [])
        entries = _failures(settings.failure_log)
        self.assertTrue(any(item.get("stage") == "load" for item in entries), entries)
        self.assertEqual(list(settings.vault_dir.rglob("*.md")), [])


@unittest.skipUnless(_HAS_PIPELINE, "缺少 requests / opencv / numpy / Pillow，无法跑完整链路")
class ZeroByteImageTests(_TempCase):
    def test_zero_byte_image_fails_preprocess_without_partial_note(self) -> None:
        """零字节图片：预处理失败只留痕，清单 failed，不产生半篇笔记，退出码 1。"""
        import main as cli

        settings = _settings(self.root)
        broken = settings.watch_dir / "zero.png"
        broken.write_bytes(b"")

        code = cli._run_once(settings, mock=True, dry_run=False, max_pages=0)
        self.assertEqual(code, 1)
        data = manifest.read_manifest(settings.output_dir, manifest.source_id_for(broken))
        self.assertIsNotNone(data)
        assert data is not None
        self.assertEqual(data["status"], contracts.STATUS_FAILED)
        self.assertEqual(data["pages_ok"], 0)
        self.assertEqual(data["pages_failed"], 1)
        self.assertEqual(data["notes"], [])
        entries = _failures(settings.failure_log)
        self.assertTrue(any(item.get("stage") == "preprocess" for item in entries), entries)
        self.assertEqual(list(settings.vault_dir.rglob("*.md")), [])


class DemoHtmlStaticRedlineTests(unittest.TestCase):
    def test_demo_html_static_redlines(self) -> None:
        """演示页静态红线：无外链/无网络调用/无 Key，6 步、4 失败态与坏链预设齐全。"""
        page = BASE_DIR / "docs" / "demo" / "index.html"
        html = page.read_text(encoding="utf-8")

        self.assertGreater(len(html), 100_000)
        self.assertIn("演示数据，来自本地离线运行", html)

        markup = re.sub(r"<script[\s\S]*?</script>", "", html)
        markup = re.sub(r"<style[\s\S]*?</style>", "", markup)
        attrs = re.findall(r'(?:src|href)\s*=\s*"([^"]+)"', markup)
        bad_attrs = [value for value in attrs if not (value.startswith("data:") or value.startswith("#"))]
        self.assertEqual(bad_attrs, [], f"发现外链资源属性: {bad_attrs}")
        self.assertNotIn("<script src", html)
        self.assertNotIn("@import", html)
        self.assertNotIn("fetch(", html)
        self.assertNotIn("XMLHttpRequest", html)
        self.assertNotIn("WebSocket", html)
        self.assertNotIn("<iframe", html)
        self.assertEqual(re.findall(r"sk-[A-Za-z0-9]{8,}|Bearer\s+[A-Za-z0-9._-]{8,}", html), [])

        urls = set(re.findall(r"https?://[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]+", html))
        self.assertTrue(all("127.0.0.1" in url for url in urls), f"出现非本地演练 URL: {urls}")

        for step in ("导入示例", "处理中", "结构化 Markdown", "课程索引", "双链", "复习卡"):
            self.assertIn(step, html, f"缺少步骤: {step}")

        match = re.search(r'<script[^>]*id="demo-data"[^>]*>([\s\S]*?)</script>', html)
        self.assertIsNotNone(match)
        assert match is not None
        data = json.loads(match.group(1))

        probes = data["badlinks"]["probes"]
        rejected = {item["kind"] for item in probes if item["expect"] == "reject"}
        self.assertEqual(rejected, {"端点不存在", "大小写不匹配", "路径越界", "端点无意义"})
        self.assertTrue(any(item["expect"] == "accept" for item in probes), "缺少正确端点对照")

        failures = data["failures"]
        self.assertEqual([item["id"] for item in failures], ["nokey", "offline", "blurry", "huge"])
        for item in failures:
            self.assertTrue(item.get("title"))
            self.assertTrue(item.get("reason"))
            self.assertTrue(item.get("exit_action"))
            self.assertIn("vault", item.get("keep", ""))
            self.assertIsInstance(item.get("evidence", {}).get("exit"), int)
        self.assertEqual(len(probes), 5)
        self.assertEqual(len(data["cards"]), 6)


class FailureLogResilienceTests(_TempCase):
    def test_failure_log_write_failure_does_not_raise(self) -> None:
        """failures.jsonl 位置被目录占用导致写入失败：只告警不抛异常，不中断主流程。"""
        settings = _settings(self.root)
        assert settings.failure_log.parent.is_dir()
        settings.failure_log.mkdir()
        with self.assertLogs("src.failure_log", level="WARNING"):
            failure_log.record(settings, "x.png", 1, "load", OSError("模拟失败"))
        self.assertTrue(settings.failure_log.is_dir())


if __name__ == "__main__":
    unittest.main()
