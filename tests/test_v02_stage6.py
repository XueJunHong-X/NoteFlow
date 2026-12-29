"""v0.2 第 6 阶段联调补测：先复现缺陷，再锁定修复行为。

覆盖：
- D-1 页级全失败的状态与批处理退出码（failed / partial 必须区分）
- D-2 同一内容换名复制后的 sha256 去重
- D-3 vault 内非 UTF-8 Markdown 不再让 refresh-links 崩溃
- D-4 超长课程名的索引路径参与 240 字符截断
- 失败降级：识别失败、索引写失败、导图生成失败都只留痕不中断
- --max-pages 截断不留半篇
- 同课程多篇笔记触发双链，并随归档刷新索引 / 总览 / Mermaid

运行：
    python -m unittest tests.test_v02_stage6 -v
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from config import Settings
from src import contracts, manifest, organizer, storage

SAMPLE_DIR = Path(__file__).resolve().parent / "sample_images"


def _has_modules(*names: str) -> bool:
    try:
        for name in names:
            __import__(name)
    except ImportError:
        return False
    return True


_HAS_PIPELINE = _has_modules("requests", "cv2", "numpy", "PIL")
_HAS_PDF = _has_modules("pymupdf", "PIL", "numpy")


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
    settings.ensure_dirs()
    return settings


def _note_payload(title: str, content: str = "正文内容", tags: list[str] | None = None) -> dict:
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
        "tags": tags or ["笔记"],
    }


def _failures(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _page_text(label: str) -> str:
    """每页 >40 字符，确保 loader 走 PDF 文字层而不是整页视觉识别。"""
    return f"{label}的正文内容足够长，触发了文字层识别路径。" * 4


def _write_pdf(path: Path, page_texts: list[str]) -> None:
    """构造有文字层的多页 PDF，供 --max-pages / 页级失败用例使用。"""
    import pymupdf

    doc = pymupdf.open()
    for text in page_texts:
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=12)
    doc.save(path)
    doc.close()


class _TempCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()


class ManifestContentDedupeTests(_TempCase):
    """D-2：换名复制同一内容也要按 source_sha256 命中，路径指纹继续兼容。"""

    def setUp(self) -> None:
        super().setUp()
        self.output = self.root / "output"
        self.source = self.root / "inbox" / "原始笔记.png"
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(b"\x89PNG\r\n\x1a\nsame-content")
        self.source_id = manifest.source_id_for(self.source)

    def _write_done(self, source: Path, *, status: str = contracts.STATUS_DONE) -> Path:
        return manifest.write_manifest(
            self.output,
            source,
            source_id=manifest.source_id_for(source),
            source_type="image",
            recognition_mode="mock",
            pages_total=1,
            pages_ok=1,
            pages_failed=0,
            status=status,
            started_at="2026-12-18T10:00:00",
            vault_dir=str(self.root / "vault"),
            notes=[str(self.root / "vault" / "未分类" / "笔记.md")],
            source_sha256=storage.sha256_file(source),
        )

    def test_same_path_still_dedupes(self) -> None:
        """原有同路径判重不能回归。"""
        self._write_done(self.source)
        self.assertTrue(manifest.already_done(self.output, self.source))

    def test_renamed_copy_of_same_content_skips(self) -> None:
        """D-2：复制成新文件名后路径指纹变了，但内容摘要一致仍应跳过。"""
        self._write_done(self.source)
        copy = self.root / "inbox" / "换个名字.png"
        shutil.copyfile(self.source, copy)

        self.assertNotEqual(manifest.source_id_for(self.source), manifest.source_id_for(copy))
        self.assertTrue(manifest.already_done(self.output, copy))

    def test_renamed_copy_not_skipped_when_previous_not_done(self) -> None:
        """上次只是 partial 时，即使内容一致也必须重新处理。"""
        self._write_done(self.source, status=contracts.STATUS_PARTIAL)
        copy = self.root / "inbox" / "换个名字.png"
        shutil.copyfile(self.source, copy)
        self.assertFalse(manifest.already_done(self.output, copy))

    def test_same_path_with_changed_content_not_skipped(self) -> None:
        """同路径内容变了必须重跑，不能被内容索引误伤。"""
        self._write_done(self.source)
        self.source.write_bytes(b"\x89PNG\r\n\x1a\ndifferent-content")
        self.assertFalse(manifest.already_done(self.output, self.source))


class RefreshLinksEncodingTests(_TempCase):
    """D-3：非 UTF-8 笔记单篇降级留痕，其余笔记继续刷新。"""

    def setUp(self) -> None:
        super().setUp()
        self.vault = self.root / "vault"
        self.vault.mkdir()
        self.settings = _settings(self.root, vault=self.vault)
        self.good = self.vault / "高等数学" / "极限.md"
        self.good.parent.mkdir(parents=True)
        self.good.write_text(
            "---\n"
            'title: "极限"\n'
            'course: "高等数学"\n'
            'subject: "数学"\n'
            "created: 2026-12-01T09:00:00\n"
            "---\n\n# 极限\n\n导数与极限的关系。\n",
            encoding="utf-8",
        )
        organizer._record_managed_note_hash(self.settings, self.good)
        self.bad = self.vault / "坏编码.md"
        self.bad.write_bytes(b"\xff\xfe\x00\x00not-utf8")

    def test_refresh_links_skips_bad_encoding_and_records_failure(self) -> None:
        organizer.clear_record_cache(self.vault)
        updated = organizer.refresh_links(self.settings)

        self.assertGreaterEqual(updated, 0)
        self.assertIn("思维导图", self.good.read_text(encoding="utf-8"))
        self.assertEqual(self.bad.read_bytes(), b"\xff\xfe\x00\x00not-utf8", "坏文件必须原样保留")

        failures = _failures(self.settings.failure_log)
        self.assertTrue(
            any(item.get("stage") == "refresh_links" and "坏编码.md" in item.get("source", "") for item in failures),
            f"缺少坏编码留痕: {failures}",
        )


class CourseIndexPathTests(_TempCase):
    """D-4：课程索引路径参与 240 字符截断，且与笔记目录保持一致。"""

    def test_long_course_index_path_is_truncated(self) -> None:
        settings = _settings(self.root)
        course = "超长课程名" * 60

        index_path = organizer._course_index_path(course, settings)
        self.assertLessEqual(
            len(str(index_path)),
            organizer.PATH_TRUNCATE_THRESHOLD,
            f"课程索引路径仍然过长: {len(str(index_path))}",
        )
        self.assertTrue(index_path.stem.endswith(" 索引"))
        tail = index_path.stem[: -len(" 索引")].rpartition("-")[2]
        self.assertEqual(len(tail), 6, f"截断后缺少 6 位哈希: {index_path.name}")
        int(tail, 16)

    def test_note_and_index_share_truncated_course_dir(self) -> None:
        """笔记目录与索引目录必须用同一个截断结果，否则索引会指向另一个目录。"""
        settings = _settings(self.root)
        course = "超长课程名" * 60
        note = _note_payload("测试笔记")
        meta = {"source": "测试.png", "source_type": "image", "course": course, "subject": "数学"}

        note_path, _subject, _course = organizer.build_note_path(note, meta, settings)
        index_path = organizer._course_index_path(course, settings)

        self.assertEqual(note_path.parent, index_path.parent)
        self.assertLessEqual(len(str(index_path)), organizer.PATH_TRUNCATE_THRESHOLD)


@unittest.skipUnless(_HAS_PIPELINE, "缺少 requests / opencv / numpy / Pillow，无法跑完整链路")
class PageFailureStatusTests(_TempCase):
    """D-1：页级全失败要写 failed 且返回非 0；部分失败仍是 partial + 0。"""

    def test_all_pages_failed_counts_failure_and_exit_nonzero(self) -> None:
        import main as cli

        settings = _settings(self.root)
        broken = settings.watch_dir / "broken.png"
        broken.write_bytes(b"not a real png")
        shutil.copyfile(SAMPLE_DIR / "sample_note_02.png", settings.watch_dir / "good.png")

        result = cli._run_once(settings, mock=True, dry_run=False, max_pages=0)
        self.assertEqual(result, 1, "全部页面失败时批处理退出码必须非 0")

        broken_id = manifest.source_id_for(broken)
        data = manifest.read_manifest(settings.output_dir, broken_id)
        self.assertIsNotNone(data)
        assert data is not None
        self.assertEqual(data["status"], contracts.STATUS_FAILED)
        self.assertEqual(data["pages_ok"], 0)
        self.assertEqual(data["pages_failed"], 1)
        self.assertEqual(data["notes"], [])

        # 单文件失败不能影响后续文件
        good_notes = [p for p in settings.vault_dir.rglob("*.md") if p.name != "课程总览.md" and not p.stem.endswith(" 索引")]
        self.assertEqual(len(good_notes), 1)
        self.assertTrue(
            any(item.get("stage") == "preprocess" for item in _failures(settings.failure_log)),
            "页级失败必须写入 failures.jsonl",
        )

    @unittest.skipUnless(_HAS_PDF, "缺少 PyMuPDF，无法构造多页 PDF")
    def test_partial_failure_keeps_partial_and_exit_zero(self) -> None:
        import main as cli

        settings = _settings(self.root)
        pdf = settings.watch_dir / "两页笔记.pdf"
        _write_pdf(pdf, [_page_text("第一页"), _page_text("第二页")])

        calls = {"count": 0}

        def fake_recognize_text(text, settings, mock=False, fallback_title="PDF 文本页"):
            calls["count"] += 1
            if calls["count"] == 1:
                raise RuntimeError("模拟第一页识别失败")
            return _note_payload("第二页笔记", content="第二页正文")

        with mock.patch.object(cli.recognizer, "recognize_text", side_effect=fake_recognize_text):
            result = cli._run_once(settings, mock=True, dry_run=False, max_pages=0)

        self.assertEqual(result, 0, "部分页面失败不应让整批返回失败")
        data = manifest.read_manifest(settings.output_dir, manifest.source_id_for(pdf))
        self.assertIsNotNone(data)
        assert data is not None
        self.assertEqual(data["status"], contracts.STATUS_PARTIAL)
        self.assertEqual(data["pages_ok"], 1)
        self.assertEqual(data["pages_failed"], 1)
        self.assertTrue(
            any(item.get("stage") == "recognize_text" for item in _failures(settings.failure_log)),
            "单页识别失败必须写入 failures.jsonl",
        )


@unittest.skipUnless(_HAS_PIPELINE, "缺少 requests / opencv / numpy / Pillow，无法跑完整链路")
class DegradationTests(_TempCase):
    """失败降级：识别 / 索引 / 导图任一环失败都不阻断笔记与后续项。"""

    def test_index_write_failure_keeps_note_and_continues_to_overview(self) -> None:
        settings = _settings(self.root)
        note = _note_payload("索引失败", content="正文")
        meta = {"source": "索引失败.png", "source_type": "image", "course": "高等数学", "subject": "数学"}

        with mock.patch.object(organizer, "refresh_course_index", side_effect=OSError("模拟索引写失败")):
            target = organizer.archive_note(note, meta, settings)

        self.assertTrue(target.is_file())
        self.assertTrue((settings.vault_dir / "课程总览.md").is_file(), "索引失败后仍应继续刷新总览")
        failures = _failures(settings.failure_log)
        self.assertTrue(any(item.get("stage") == "course_index" for item in failures), failures)

    def test_mindmap_failure_keeps_note(self) -> None:
        settings = _settings(self.root)
        settings.mindmap_mode = "inline"
        note = _note_payload("导图失败", content="正文")
        meta = {"source": "导图失败.png", "source_type": "image", "course": "高等数学", "subject": "数学"}

        with mock.patch.object(organizer, "build_mermaid", side_effect=RuntimeError("模拟导图生成失败")):
            target = organizer.archive_note(note, meta, settings)

        text = target.read_text(encoding="utf-8")
        self.assertIn("导图失败", text)
        self.assertNotIn("## 思维导图", text)
        failures = _failures(settings.failure_log)
        self.assertTrue(any(item.get("stage") == "mindmap" for item in failures), failures)


@unittest.skipUnless(_HAS_PDF, "缺少 PyMuPDF，无法构造多页 PDF")
class MaxPagesTests(_TempCase):
    """--max-pages：按上限截断，不产出半篇，也不把截断当成失败。"""

    def test_max_pages_truncates_without_half_note(self) -> None:
        import main as cli

        settings = _settings(self.root)
        pdf = settings.watch_dir / "三页笔记.pdf"
        _write_pdf(
            pdf,
            [
                _page_text("第一页"),
                _page_text("第二页"),
                _page_text("第三页"),
            ],
        )

        result = cli._run_once(settings, mock=True, dry_run=False, max_pages=2)
        self.assertEqual(result, 0)

        detailed = [
            p
            for p in settings.vault_dir.rglob("*.md")
            if p.name != "课程总览.md" and not p.stem.endswith(" 索引")
        ]
        self.assertEqual(len(detailed), 2, f"应只产出前两页: {[p.name for p in detailed]}")
        pages = []
        for path in detailed:
            text = path.read_text(encoding="utf-8")
            self.assertIn("# 示例章节", text, f"笔记不完整: {path.name}")
            match = re.search(r"^page: (\d+)$", text, re.MULTILINE)
            self.assertIsNotNone(match, f"缺少页序: {path.name}")
            pages.append(int(match.group(1)))
        self.assertEqual(sorted(pages), [1, 2], "截断后多了或少了页面")
        self.assertFalse(any("p003" in p.name for p in detailed))

        data = manifest.read_manifest(settings.output_dir, manifest.source_id_for(pdf))
        self.assertIsNotNone(data)
        assert data is not None
        self.assertEqual(data["pages_total"], 3)
        self.assertEqual(data["pages_ok"], 2)
        self.assertEqual(data["status"], contracts.STATUS_PARTIAL)


class LinkAndMocIntegrationTests(_TempCase):
    """同课程三篇笔记：冷启动补链，索引 / 总览 / Mermaid 随归档刷新，最终只收口 archive_note。"""

    def test_three_notes_same_course_get_links_and_moc(self) -> None:
        settings = _settings(self.root)
        settings.link_min_notes = 3
        settings.link_min_score = 3
        settings.link_max_per_note = 4
        notes = [
            ("导数", "极限是导数的基础。", "导数"),
            ("极限", "导数与极限紧密相关。", "极限"),
            ("连续", "极限与导数都离不开连续。", "连续"),
        ]
        for title, content, hint in notes:
            meta = {
                "source": f"{title}.png",
                "source_type": "image",
                "course": "高等数学",
                "subject": "数学",
            }
            organizer.archive_note(_note_payload(title, content), meta, settings, filename_hint=hint)

        contents = {
            title: (settings.vault_dir / "高等数学" / f"{title}.md").read_text(encoding="utf-8")
            for title, _content, _hint in notes
        }
        self.assertTrue(any("[[" in text for text in contents.values()), f"三篇同课程笔记未产生双链: {contents}")
        for text in contents.values():
            self.assertIn("## 思维导图", text)
            self.assertIn("```mermaid", text)

        index_text = (settings.vault_dir / "高等数学" / "高等数学 索引.md").read_text(encoding="utf-8")
        for title, _content, _hint in notes:
            self.assertIn(title, index_text, f"课程索引未随归档刷新: {index_text}")
        overview = (settings.vault_dir / "课程总览.md").read_text(encoding="utf-8")
        self.assertIn("高等数学", overview)
        self.assertIn("3 篇笔记", overview)


@unittest.skipUnless(_HAS_PIPELINE, "缺少 requests / opencv / numpy / Pillow，无法跑完整链路")
class RenameDedupeCliTests(_TempCase):
    """D-2 端到端：同内容换名复制后，第二次 --once 不应再识别或改写 vault。"""

    def test_run_once_skips_renamed_copy(self) -> None:
        import main as cli

        settings = _settings(self.root)
        first = settings.watch_dir / "note_a.png"
        shutil.copyfile(SAMPLE_DIR / "sample_note_01.png", first)

        self.assertEqual(cli._run_once(settings, mock=True, dry_run=False, max_pages=0), 0)
        manifests_before = sorted(manifest.manifest_dir(settings.output_dir).glob("*.json"))
        snapshot = {p: p.read_bytes() for p in sorted(settings.vault_dir.rglob("*.md"))}

        shutil.copyfile(first, settings.watch_dir / "note_b.png")
        self.assertEqual(cli._run_once(settings, mock=True, dry_run=False, max_pages=0), 0)

        self.assertEqual(sorted(manifest.manifest_dir(settings.output_dir).glob("*.json")), manifests_before)
        self.assertEqual({p: p.read_bytes() for p in sorted(settings.vault_dir.rglob("*.md"))}, snapshot)
