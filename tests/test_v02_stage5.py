"""v0.2 第 5 阶段补测：先异常路径，再正常路径。

覆盖 storage 原子写、manifest schema 2 判重、generation 之外的去重边界、
PDF 双分支（文字层 / 整页图）、refresh-links 幂等与复盘只读取数。

运行：
    python -m unittest tests.test_v02_stage5 -v
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from config import Settings
from src import contracts, manifest, organizer, report, storage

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
_CAN_TEST_PERMISSION = os.name != "nt" and hasattr(os, "geteuid") and os.geteuid() != 0


def _settings(root: Path, vault: Path | None = None) -> Settings:
    settings = Settings(
        watch_dir=root / "inbox",
        output_dir=root / "output",
        api_key="",
        api_base="http://127.0.0.1",
        model="test-model",
    )
    settings.vault_root = str(vault or root / "vault")
    settings.ensure_dirs()
    return settings


def _note(vault: Path, name: str, title: str, body: str, course: str = "高等数学") -> Path:
    path = vault / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "---\n"
        f'title: "{title}"\n'
        f'course: "{course}"\n'
        'subject: "数学"\n'
        "created: 2026-12-01T09:00:00\n"
        "tags:\n"
        '  - "笔记"\n'
        "---\n\n" + body,
        encoding="utf-8",
    )
    return path


class ManifestEdgeCaseTests(unittest.TestCase):
    """清单与去重的异常路径：错名、缺文件、缺目录、损坏、写盘失败。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.output = self.root / "output"
        self.source = self.root / "inbox" / "高等数学.pdf"
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(b"%PDF-fake-content")
        self.source_id = manifest.source_id_for(self.source)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write_done(self, source_sha256: str | None = None) -> Path:
        return manifest.write_manifest(
            self.output,
            self.source,
            source_id=self.source_id,
            source_type="pdf",
            recognition_mode="mock",
            pages_total=1,
            pages_ok=1,
            pages_failed=0,
            status=contracts.STATUS_DONE,
            started_at="2026-12-18T10:00:00",
            vault_dir=str(self.root / "vault"),
            notes=[str(self.root / "vault" / "高等数学" / "p1.md")],
            source_sha256=source_sha256 if source_sha256 is not None else storage.sha256_file(self.source),
        )

    def test_read_manifest_ignores_mismatched_source_id(self) -> None:
        """文件名与内容 source_id 不一致（复制/改名）时按缺失处理，不能误命中。"""
        path = manifest.manifest_path(self.output, self.source_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": 2,
            "source_id": "另一个来源",
            "source_file": self.source.name,
            "status": contracts.STATUS_DONE,
            "source_sha256": storage.sha256_file(self.source),
        }
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        self.assertIsNone(manifest.read_manifest(self.output, self.source_id))
        self.assertFalse(manifest.already_done(self.output, self.source))

    def test_already_done_false_when_source_missing(self) -> None:
        """来源文件已被删除时不能抛 OSError，应判定为「未处理完成」。"""
        self._write_done()
        self.source.unlink()
        self.assertFalse(manifest.already_done(self.output, self.source))

    def test_already_done_false_when_output_dir_missing(self) -> None:
        """清单目录还不存在（首次运行）时直接返回 False，而不是崩溃。"""
        missing = self.root / "never-created" / "output"
        self.assertFalse(manifest.already_done(missing, self.source))
        self.assertFalse(missing.exists())

    def test_corrupt_manifest_triggers_reprocessing_and_rewrite(self) -> None:
        """清单损坏 → 本轮重新处理；重新写入后必须恢复成合法 schema 2。"""
        path = self._write_done()
        assert path is not None
        path.write_text("{这不是合法 json", encoding="utf-8")
        self.assertFalse(manifest.already_done(self.output, self.source))

        rewritten = self._write_done()
        self.assertIsNotNone(rewritten)
        data = json.loads(Path(rewritten).read_text(encoding="utf-8"))
        self.assertEqual(data["schema"], 2)
        self.assertEqual(data["status"], contracts.STATUS_DONE)
        self.assertTrue(manifest.already_done(self.output, self.source))

    def test_manifest_write_failure_returns_none(self) -> None:
        """清单写盘失败只降级返回 None，不能打断主处理流程。"""
        with mock.patch("src.storage.atomic_write_json", side_effect=OSError("模拟只读目录")):
            result = self._write_done()
        self.assertIsNone(result)

    def test_manifest_backfills_pages_from_notes(self) -> None:
        """调用方只给 notes 时，pages[] 仍需按页补齐，保证 schema 2 结构可用。"""
        notes = [str(self.root / "vault" / "a" / "p1.md"), str(self.root / "vault" / "a" / "p2.md")]
        path = manifest.write_manifest(
            self.output,
            self.source,
            source_id=self.source_id,
            source_type="pdf",
            recognition_mode="mock",
            pages_total=2,
            pages_ok=2,
            pages_failed=0,
            status=contracts.STATUS_DONE,
            started_at="2026-12-18T10:00:00",
            vault_dir=str(self.root / "vault"),
            notes=notes,
            source_sha256=storage.sha256_file(self.source),
            model="qwen-vl-max",
        )
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.assertEqual([item["index"] for item in data["pages"]], [1, 2])
        self.assertEqual([item["note"] for item in data["pages"]], notes)
        self.assertTrue(all(item["model"] == "qwen-vl-max" for item in data["pages"]))


class StorageEdgeCaseTests(unittest.TestCase):
    """原子写的异常路径：序列化失败、目录只读。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        # 只读目录先恢复权限，否则 TemporaryDirectory 清理会失败
        for path in self.root.rglob("*"):
            if path.is_dir():
                try:
                    path.chmod(0o755)
                except OSError:
                    pass
        self._tmp.cleanup()

    def _temp_files(self) -> list[str]:
        return sorted(p.name for p in self.root.rglob(f"*{storage.TEMP_SUFFIX}"))

    def test_atomic_write_json_non_serializable_keeps_original(self) -> None:
        """JSON 序列化失败时不能创建临时文件，也不能碰原文件。"""
        target = self.root / "manifest.json"
        target.write_text('{"old": 1}\n', encoding="utf-8")

        with self.assertRaises(TypeError):
            storage.atomic_write_json(target, {"bad": {1, 2, 3}})

        self.assertEqual(target.read_text(encoding="utf-8"), '{"old": 1}\n')
        self.assertEqual(self._temp_files(), [])

    @unittest.skipUnless(_CAN_TEST_PERMISSION, "需要 POSIX 权限语义且非 root")
    def test_atomic_write_readonly_parent_raises_and_leaves_no_temp(self) -> None:
        """目标目录只读：抛 OSError，且不留下任何临时文件。"""
        readonly = self.root / "readonly"
        readonly.mkdir()
        target = readonly / "note.md"
        readonly.chmod(0o555)
        try:
            with self.assertRaises(OSError):
                storage.atomic_write_text(target, "内容\n")
            self.assertFalse(target.exists())
            self.assertEqual(sorted(p.name for p in readonly.iterdir()), [])
        finally:
            readonly.chmod(0o755)


class ArchiveEdgeCaseTests(unittest.TestCase):
    """归档异常路径：只读 vault、超长文档名（Windows MAX_PATH 语义）。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        for path in self.root.rglob("*"):
            if path.is_dir():
                try:
                    path.chmod(0o755)
                except OSError:
                    pass
        self._tmp.cleanup()

    def _note_payload(self, title: str) -> dict:
        return {
            "title": title,
            "sections": [
                {
                    "heading": "小节",
                    "level": 1,
                    "content": "内容",
                    "highlights": [],
                    "subsections": [],
                }
            ],
            "arrows": [],
            "tags": ["笔记"],
        }

    @unittest.skipUnless(_CAN_TEST_PERMISSION, "需要 POSIX 权限语义且非 root")
    def test_archive_note_readonly_vault_raises(self) -> None:
        """vault 只读时归档必须抛 OSError（由上层留痕），不能静默写出半篇。"""
        vault = self.root / "vault"
        vault.mkdir()
        settings = _settings(self.root, vault=vault)
        vault.chmod(0o555)
        try:
            with self.assertRaises(OSError):
                organizer.archive_note(
                    self._note_payload("只读测试"),
                    {"source": "只读测试.png", "source_type": "image"},
                    settings,
                )
            self.assertEqual([p.name for p in vault.iterdir()], [])
        finally:
            vault.chmod(0o755)

    def test_long_document_name_truncated_and_unique(self) -> None:
        """完整路径超 240 字符时截断文档名并追加哈希指纹，且不同名字不撞车。"""
        vault = self.root.joinpath(*[f"deep-dir-{i:02d}" for i in range(8)], "vault")
        settings = _settings(self.root, vault=vault)
        stem = ("linear_algebra_lecture_" * 7).rstrip("_")

        def build(document: str) -> Path:
            note = self._note_payload(document)
            meta = {
                "source": f"{document}.pdf 第 1 页",
                "source_file": f"{document}.pdf",
                "source_type": "pdf",
            }
            target, _subject, _course = organizer.build_note_path(
                note, meta, settings, document=document, filename_hint=f"{document}-p001"
            )
            return target

        first = build(stem)
        second = build(stem[:-1] + "x")
        self.assertLessEqual(len(str(first)), organizer.PATH_TRUNCATE_THRESHOLD)
        self.assertLessEqual(len(str(second)), organizer.PATH_TRUNCATE_THRESHOLD)
        self.assertNotEqual(first, second)
        for target in (first, second):
            head, _, tail = target.stem.rpartition("-")
            self.assertEqual(len(tail), 6, f"截断后的文件名缺少 6 位哈希：{target.name}")
            int(tail, 16)  # 必须是十六进制


@unittest.skipUnless(_HAS_PIPELINE, "缺少 requests / opencv / numpy / Pillow，无法跑完整链路")
class RunOnceDedupeTests(unittest.TestCase):
    """CLI --once 正常路径：同路径同内容第二次必须按 sha256 跳过。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.settings = _settings(self.root)
        self.inbox = self.settings.watch_dir
        for name in ("sample_note_01.png", "sample_note_02.png"):
            shutil.copyfile(SAMPLE_DIR / name, self.inbox / name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _snapshot(self) -> dict[Path, bytes]:
        return {path: path.read_bytes() for path in sorted(self.settings.vault_dir.rglob("*.md"))}

    def test_run_once_twice_dedupes_by_sha256(self) -> None:
        import main as cli

        first = cli._run_once(self.settings, mock=True, dry_run=False, max_pages=0)
        self.assertEqual(first, 0)
        notes = sorted(self.settings.vault_dir.rglob("*.md"))
        detailed = [p for p in notes if p.name != "课程总览.md" and not p.stem.endswith(" 索引")]
        self.assertEqual(len(detailed), 2, f"vault 笔记数不对：{[p.name for p in notes]}")

        manifests = sorted(manifest.manifest_dir(self.settings.output_dir).glob("*.json"))
        self.assertEqual(len(manifests), 2)
        for path in manifests:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["schema"], 2)
            self.assertEqual(data["status"], contracts.STATUS_DONE)
            self.assertEqual(len(data["source_sha256"]), 64)
            self.assertTrue(data["app_version"])

        before = self._snapshot()
        second = cli._run_once(self.settings, mock=True, dry_run=False, max_pages=0)
        self.assertEqual(second, 0)
        self.assertEqual(self._snapshot(), before, "第二次运行不应改写任何笔记")
        self.assertEqual(
            sorted(manifest.manifest_dir(self.settings.output_dir).glob("*.json")), manifests
        )


@unittest.skipUnless(_HAS_PDF, "缺少 PyMuPDF / Pillow，无法构造 PDF 用例")
class PdfBranchTests(unittest.TestCase):
    """PDF 双分支：文字层页走 text，整页图页走栅格化视觉识别。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.pages_dir = self.root / "pages"
        self.pages_dir.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write_text_pdf(self) -> Path:
        import pymupdf

        path = self.root / "lecture_text.pdf"
        doc = pymupdf.open()
        page = doc.new_page(width=595, height=842)
        body = (
            "Linear Algebra Lecture 3: Eigenvalues and Eigenvectors\n\n"
            "A scalar lambda is an eigenvalue of A if there exists a nonzero vector v with A v = lambda v.\n"
            "The characteristic polynomial is det(A - lambda I) = 0.\n"
        )
        page.insert_textbox(pymupdf.Rect(60, 60, 535, 400), body, fontsize=11)
        doc.save(path)
        doc.close()
        return path

    def _write_image_pdf(self) -> Path:
        import pymupdf
        from PIL import Image, ImageDraw

        image_path = self.root / "_scan.png"
        img = Image.new("RGB", (1240, 1754), "white")
        draw = ImageDraw.Draw(img)
        for index in range(10):
            draw.line([(140, 160 + index * 120), (1100, 160 + index * 120)], fill=(40, 40, 40), width=3)
        img.save(image_path)

        path = self.root / "scan_page.pdf"
        doc = pymupdf.open()
        page = doc.new_page(width=595, height=842)
        page.insert_image(pymupdf.Rect(0, 0, 595, 842), filename=str(image_path))
        doc.save(path)
        doc.close()
        image_path.unlink()
        return path

    def test_text_and_image_pages_use_different_branches(self) -> None:
        from src import loader

        text_source = self._write_text_pdf()
        image_source = self._write_image_pdf()

        text_pages = loader.load_pages(text_source, self.pages_dir)
        image_pages = loader.load_pages(image_source, self.pages_dir)

        self.assertEqual(len(text_pages), 1)
        self.assertTrue(text_pages[0].text, "文字层 PDF 必须命中文字分支")
        self.assertIsNone(text_pages[0].image_path)

        self.assertEqual(len(image_pages), 1)
        self.assertFalse((image_pages[0].text or "").strip(), "整页图 PDF 不应有文字层")
        self.assertIsNotNone(image_pages[0].image_path)
        assert image_pages[0].image_path is not None
        self.assertTrue(image_pages[0].image_path.is_file(), "视觉分支必须落盘中间页图")


class RefreshLinksTests(unittest.TestCase):
    """--refresh-links 正常路径：第二次运行必须无内容变化。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.vault = self.root / "vault"
        self.vault.mkdir()
        self.settings = _settings(self.root, vault=self.vault)
        _note(self.vault, "极限.md", "极限", "# 极限定义\n\n左极限等于右极限，极限存在需要左右极限相等。\n\n## 导数\n\n导数由极限定义。\n")
        _note(self.vault, "导数.md", "导数", "# 导数\n\n导数定义与求导法则，导数也是极限。\n\n## 极限\n\n极限是导数的基础。\n")
        _note(self.vault, "矩阵.md", "矩阵", "# 矩阵\n\n矩阵乘法不满足交换律。\n\n## 行列式\n\n行列式定义与性质。\n")
        for path in self.vault.rglob("*.md"):
            organizer._record_managed_note_hash(self.settings, path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _snapshot(self) -> dict[Path, bytes]:
        return {path: path.read_bytes() for path in sorted(self.vault.rglob("*.md"))}

    def test_refresh_links_second_run_is_noop(self) -> None:
        first = organizer.refresh_links(self.settings, self.vault)
        self.assertGreaterEqual(first, 1, "首次刷新应把思维导图/双链写进笔记")
        after_first = self._snapshot()

        second = organizer.refresh_links(self.settings, self.vault)
        self.assertEqual(second, 0, "第二次刷新不应再产生任何重写")
        self.assertEqual(self._snapshot(), after_first)
        self.assertEqual(len(after_first), 3)


class ReportReadOnlyTests(unittest.TestCase):
    """复盘只读取数：没有清单时按笔记数兜底，有清单时以 pages_ok 为准。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.vault = self.root / "vault"
        self.vault.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_report_cli_without_manifests_returns_zero_report(self) -> None:
        _note(self.vault, "a.md", "A", "# A\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = report.main(["--vault", str(self.vault), "--month", "2026-12"])
        self.assertEqual(code, 0)
        self.assertIn("NoteFlow 月度复盘 · 2026年12月", out.getvalue())
        data = report.build_monthly(self.vault, "2026-12")
        self.assertEqual(data["kpi"]["notes"], 1)
        # 没有清单时一篇笔记代表一页，避免复盘出现「有笔记但 0 页」
        self.assertEqual(data["kpi"]["pages"], 1)

    def test_report_reads_pages_from_sibling_manifests(self) -> None:
        _note(self.vault, "b.md", "B", "# B\n")
        manifests = self.vault.parent / "manifests"
        manifests.mkdir()
        (manifests / "m1.json").write_text(
            json.dumps(
                {
                    "schema": 2,
                    "source_id": "m1",
                    "source_file": "高等数学.pdf",
                    "status": "done",
                    "started_at": "2026-12-02T09:00:00",
                    "finished_at": "2026-12-02T09:03:00",
                    "pages_ok": 3,
                    "pages_failed": 0,
                    "notes": [str(self.vault / "b.md")],
                    "pages": [{"index": 1, "note": "", "status": "ok", "confidence": 0.8}],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        data = report.build_monthly(self.vault, "2026-12")
        self.assertEqual(data["kpi"]["notes"], 1)
        self.assertEqual(data["kpi"]["pages"], 3)


if __name__ == "__main__":
    unittest.main()
