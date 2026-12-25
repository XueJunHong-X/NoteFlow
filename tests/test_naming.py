"""落盘命名测试：默认按标题命名并保留 page_id，可回退页码命名。

运行：
    .venv\\Scripts\\python.exe -m unittest tests.test_naming -v
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from config import Settings
from src import organizer

COURSE = "微积分（A）-前置知识"


def _settings(root: Path, mode: str = "title") -> Settings:
    settings = Settings(
        watch_dir=root / "inbox",
        output_dir=root / "output",
        api_key="test",
        api_base="http://127.0.0.1",
        model="test",
    )
    settings.vault_root = str(root / "vault")
    settings.filename_mode = mode
    settings.mindmap_mode = "off"
    settings.link_enabled = False
    settings.moc_enabled = True
    return settings


def _note(title: str) -> dict:
    return {
        "title": title,
        "sections": [{"level": 1, "heading": title, "content": "内容"}],
        "arrows": [],
        "tags": ["微积分"],
        "highlights": [],
    }


def _meta(page: int) -> dict:
    return {
        "source": f"讲义.goodnotes 第 {page} 页",
        "source_type": "goodnotes",
        "page": page,
        "course": COURSE,
        "subject": "未分类",
        "created": "2026-11-24T00:00:00",
    }


class NamingTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.settings = _settings(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_title_mode_names_note_by_title_and_keeps_page_id(self) -> None:
        output = organizer.archive_note(_note("洛必达法则"), _meta(111), self.settings)
        self.assertEqual(output.name, "洛必达法则.md")
        text = output.read_text(encoding="utf-8")
        self.assertIn('page_id: "p111"', text)
        self.assertIn('title: "洛必达法则"', text)

        index = self.settings.vault_dir / COURSE / f"{COURSE} 索引.md"
        index_text = index.read_text(encoding="utf-8")
        self.assertIn("[[洛必达法则]]", index_text)
        self.assertIn("p111", index_text)

    def test_page_mode_keeps_page_filename(self) -> None:
        settings = _settings(self.root, mode="page")
        output = organizer.archive_note(
            _note("洛必达法则"), _meta(111), settings, filename_hint="讲义-p111"
        )
        self.assertEqual(output.name, "讲义-p111.md")
        self.assertIn('page_id: "p111"', output.read_text(encoding="utf-8"))

    def test_duplicate_titles_get_suffix_without_overwrite(self) -> None:
        first = organizer.archive_note(_note("函数的连续性"), _meta(43), self.settings)
        second = organizer.archive_note(_note("函数的连续性"), _meta(44), self.settings)
        self.assertEqual(first.name, "函数的连续性.md")
        self.assertTrue(second.name.startswith("函数的连续性-"))
        self.assertNotEqual(first, second)
        self.assertIn('page_id: "p043"', first.read_text(encoding="utf-8"))
        self.assertIn('page_id: "p044"', second.read_text(encoding="utf-8"))

    def test_illegal_characters_removed_from_filename(self) -> None:
        output = organizer.archive_note(_note("3.2 洛必达法则: 用法?"), _meta(107), self.settings)
        self.assertEqual(output.name, "3.2 洛必达法则 用法.md")
        for char in '<>:"/\\|?*':
            self.assertNotIn(char, output.name)

    def test_long_title_is_capped(self) -> None:
        output = organizer.archive_note(_note("长" * 100), _meta(1), self.settings)
        self.assertLessEqual(len(output.stem), organizer.TITLE_STEM_MAX)

    def test_rebuild_vault_uses_title_by_default(self) -> None:
        notes_dir = self.root / "notes"
        notes_dir.mkdir()
        (notes_dir / "讲义-p001.md").write_text(
            "---\n"
            'title: "邻域"\n'
            f'course: "{COURSE}"\n'
            'subject: "未分类"\n'
            'source: "讲义 第 1 页"\n'
            'source_type: "goodnotes"\n'
            "page: 1\n"
            "created: 2026-11-24T00:00:00\n"
            "---\n\n# 邻域\n\n内容\n",
            encoding="utf-8",
        )
        outputs = organizer.rebuild_vault(notes_dir, self.settings)
        self.assertEqual([item.name for item in outputs], ["邻域.md"])


if __name__ == "__main__":
    unittest.main()
