"""frontmatter 行内 tags 解析回归测试。

背景：旧笔记写成 ``tags: [笔记]`` 时，旧解析器把它当成字符串返回，
下游 ``for tag in tags`` 会得到 ``"[" "笔" "记" "]"`` 四个标签，直接
污染课程分布、标签统计与双链。这里锁定修复后的行为，并说明
``refresh_links`` 对这类旧笔记的一次性重写是预期变化。

运行：
    python -m unittest tests.test_frontmatter_tags -v
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from config import Settings
from src import organizer


class FrontmatterTagsTests(unittest.TestCase):
    def test_inline_tags_single(self) -> None:
        meta, body = organizer.split_frontmatter("---\ntags: [笔记]\n---\n正文\n")
        self.assertEqual(meta["tags"], ["笔记"])
        self.assertEqual(body, "正文\n")

    def test_inline_tags_quoted(self) -> None:
        meta, _ = organizer.split_frontmatter('---\ntags: ["Biology", "物理, 力学"]\n---\n')
        self.assertEqual(meta["tags"], ["Biology", "物理, 力学"])

    def test_block_tags_still_work(self) -> None:
        meta, _ = organizer.split_frontmatter('---\ntags:\n  - "笔记"\n  - 复习\n---\n')
        self.assertEqual(meta["tags"], ["笔记", "复习"])

    def test_empty_inline_list(self) -> None:
        meta, _ = organizer.split_frontmatter("---\ntags: []\n---\n")
        self.assertEqual(meta["tags"], [])

    def test_refresh_links_rewrites_inline_tags_once(self) -> None:
        """行内 tags 会被规范成块列表，这是修复带来的唯一重写；第二次应幂等。"""
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            vault = root / "vault"
            vault.mkdir()
            note = vault / "高等数学" / "导数.md"
            note.parent.mkdir(parents=True)
            note.write_text(
                "---\n"
                'title: "导数"\n'
                'course: "高等数学"\n'
                "created: 2026-12-01T09:00:00\n"
                "tags: [笔记]\n"
                "---\n\n"
                "# 导数\n\n"
                "正文\n",
                encoding="utf-8",
            )
            settings = Settings(
                watch_dir=root / "inbox",
                output_dir=root / "output",
                api_key="",
                api_base="http://127.0.0.1",
                model="test",
            )
            settings.link_enabled = False
            settings.mindmap_mode = "off"
            organizer._record_managed_note_hash(settings, note)

            first = organizer.refresh_links(settings, vault)
            self.assertEqual(first, 1)
            text = note.read_text(encoding="utf-8")
            self.assertIn('tags:\n  - "笔记"', text)
            self.assertNotIn("tags: [", text)

            second = organizer.refresh_links(settings, vault)
            self.assertEqual(second, 0)

    def test_parse_markdown_note_tags_not_split(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "a.md"
            path.write_text(
                "---\n"
                'title: "A"\n'
                "created: 2026-12-01T09:00:00\n"
                "tags: [笔记, 复习]\n"
                "---\n\n"
                "# A\n",
                encoding="utf-8",
            )
            note, _meta = organizer.parse_markdown_note(path)
            self.assertEqual(note["tags"], ["笔记", "复习"])


if __name__ == "__main__":
    unittest.main()
