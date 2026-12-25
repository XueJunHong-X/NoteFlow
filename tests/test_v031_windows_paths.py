"""v0.3.1 Windows 换机残留问题回归：深 vault 路径预算、超长源文件读取与重建日志提示。

对应证据：docs/evidence/pytest-windows.log（在 10eb3ba 基线记录）、
docs/evidence/rebuild-vault-windows.log（0 失败仍提示明细见 failures.jsonl），
以及 fix/windows-move 并入后在默认 LongPathsEnabled=0 下的实测复现。
"""

from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from config import Settings
from src import manifest, organizer, storage

try:
    import cv2  # noqa: F401
    import pymupdf
    import requests  # noqa: F401

    HAS_PIPELINE = True
except ImportError:
    HAS_PIPELINE = False


def _settings(root: Path, vault_root: Path | None = None) -> Settings:
    settings = Settings(
        watch_dir=root / "inbox",
        output_dir=root / "output",
        api_key="",
        api_base="http://127.0.0.1",
        model="test-model",
    )
    settings.vault_root = str(vault_root or (root / "vault"))
    settings.link_enabled = False
    settings.mindmap_mode = "off"
    settings.ensure_dirs()
    return settings


def _note(title: str) -> dict:
    return {
        "title": title,
        "sections": [{"level": 1, "heading": title, "content": "正文内容"}],
        "arrows": [],
        "tags": [],
        "highlights": [],
    }


class DeepVaultBudgetTests(unittest.TestCase):
    """深 vault 目录下，课程/文档/文件名预算不得叠加突破完整路径阈值。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        deep = self.root
        while len(str(deep)) < 170:
            deep = deep / ("d" * 30)
        self.deep = deep

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_document_note_and_index_stay_within_budget_and_plain_path_accessible(self) -> None:
        settings = _settings(self.root, self.deep)
        meta = {"source": "long.pdf", "source_type": "pdf", "course": "C" * 120, "subject": "数学"}
        target = organizer.archive_note(
            _note("T" * 200), meta, settings, document="D" * 150, filename_hint="D" * 200
        )
        self.assertLessEqual(len(str(target)), organizer.PATH_TRUNCATE_THRESHOLD)
        self.assertTrue(target.is_file(), "深 vault 下笔记必须能用普通路径访问（Obsidian/资源管理器可见）")

        index_path = organizer._course_index_path("C" * 120, settings)
        self.assertLessEqual(len(str(index_path)), organizer.PATH_TRUNCATE_THRESHOLD)
        self.assertTrue(index_path.is_file())
        self.assertIn(index_path.parent, target.parents)

    def test_single_image_note_in_deep_vault_stays_within_budget(self) -> None:
        settings = _settings(self.root, self.deep)
        meta = {"source": "long.png", "source_type": "image", "course": "C" * 120, "subject": "数学"}
        target = organizer.archive_note(
            _note("S" * 100), meta, settings, document="", filename_hint="H" * 100
        )
        if organizer.IS_WINDOWS:
            self.assertLessEqual(len(str(target)), organizer.PATH_TRUNCATE_THRESHOLD)
        self.assertTrue(target.is_file())

    def test_posix_single_image_keeps_full_stem_without_full_path_budget(self) -> None:
        from unittest import mock

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            settings = _settings(root)
            title = "B" * 239
            meta = {"source": "a.png", "source_type": "image", "course": "高等数学", "subject": "数学"}
            with mock.patch.object(organizer, "IS_WINDOWS", False):
                target, _, _ = organizer.build_note_path(
                    _note(title), meta, settings, document="", filename_hint=title
                )
            self.assertEqual(target.stem, title)


@unittest.skipUnless(os.name == "nt", "扩展路径绕过 Windows MAX_PATH 的行为仅在 Windows 生效")
@unittest.skipUnless(HAS_PIPELINE, "缺少 requests / opencv / numpy / Pillow / PyMuPDF，无法跑完整链路")
class LongSourceFilePipelineTests(unittest.TestCase):
    """源文件本身放在 >260 字符目录时，判重摘要、source_id、拆页与清单都要正常。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        try:
            self._tmp.cleanup()
        except OSError:
            # 深于 260 字符的源目录只能靠扩展路径递归删除
            import subprocess

            ext = "\\\\?\\" + os.path.abspath(str(self.root))
            subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    f"[System.IO.Directory]::Delete('{ext}', $true)",
                ],
                capture_output=True,
            )

    def _long_dir(self) -> Path:
        deep = self.root
        while len(str(deep)) < 250:
            deep = deep / ("dir_" + "d" * 26)
        storage._extended_path(deep).mkdir(parents=True, exist_ok=True)
        return deep

    def test_over_300_char_image_source_completes_with_manifest_and_digest(self) -> None:
        deep = self._long_dir()
        image_path = deep / ("img_" + "x" * 150 + ".png")
        data = (Path(__file__).resolve().parent / "sample_images" / "sample_note_01.png").read_bytes()
        storage._extended_path(image_path).write_bytes(data)
        self.assertGreater(len(str(image_path)), 300)
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem") as key:
            long_paths_enabled = winreg.QueryValueEx(key, "LongPathsEnabled")[0]
        if not long_paths_enabled:
            self.assertFalse(image_path.exists(), "LongPathsEnabled=0 下普通路径不可达")

        self.assertEqual(storage.sha256_file(image_path), hashlib.sha256(data).hexdigest())
        source_id = manifest.source_id_for(image_path)
        self.assertTrue(source_id)

        import main as cli

        settings = _settings(self.root)
        outputs = cli.process_source(image_path, settings, mock=True)
        self.assertEqual(len(outputs), 1, "超长路径源图片 mock 处理应产出 1 篇笔记")
        self.assertTrue(outputs[0].is_file())
        record = manifest.read_manifest(settings.output_dir, source_id)
        self.assertIsNotNone(record, "source_id_for 修复后必须写入处理清单")
        self.assertEqual(record["status"], "done")
        self.assertEqual(record["source_sha256"], hashlib.sha256(data).hexdigest())

    def test_over_280_char_pdf_source_completes_with_manifest_and_digest(self) -> None:
        deep = self._long_dir()
        pdf_path = deep / ("doc_" + "p" * 100 + ".pdf")
        doc = pymupdf.open()
        try:
            page = doc.new_page()
            page.insert_text((72, 72), "Photosynthesis converts light energy into chemical energy.")
            pdf_bytes = doc.tobytes()
        finally:
            doc.close()
        storage._extended_path(pdf_path).write_bytes(pdf_bytes)
        self.assertGreater(len(str(pdf_path)), 280)

        import main as cli

        settings = _settings(self.root)
        outputs = cli.process_source(pdf_path, settings, mock=True)
        self.assertEqual(len(outputs), 1, "超长路径 PDF 页处理应正常产出笔记")
        self.assertTrue(outputs[0].is_file())
        record = manifest.read_manifest(settings.output_dir, manifest.source_id_for(pdf_path))
        self.assertIsNotNone(record)
        self.assertEqual(record["status"], "done")
        self.assertEqual(record["source_sha256"], hashlib.sha256(pdf_bytes).hexdigest())


class RebuildLogMessageTests(unittest.TestCase):
    def test_zero_failure_rebuild_does_not_reference_missing_failures_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            notes_dir = root / "notes"
            notes_dir.mkdir()
            (notes_dir / "a.md").write_text(
                "---\ntitle: \"A\"\nsource: \"a.png\"\ncourse: \"高等数学\"\n---\n\n# A\n\n正文\n",
                encoding="utf-8",
            )
            settings = _settings(root)
            with self.assertLogs("src.organizer", level="INFO") as captured:
                result = organizer.rebuild_vault(notes_dir, settings)
            self.assertEqual(len(result), 1)
            self.assertEqual(result.failed, 0)
            self.assertFalse(settings.failure_log.exists(), "无失败时不应生成 failures.jsonl")
            joined = "\n".join(captured.output)
            self.assertIn("离线重建完成：1/1 篇成功", joined)
            self.assertNotIn(settings.failure_log.name, joined, "0 失败时不得指引用户去查看不存在的明细文件")


if __name__ == "__main__":
    unittest.main()
