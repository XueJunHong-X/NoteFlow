"""v0.3.0 第 6 阶段缺陷修复回归：临时文件名超长 + POSIX 超长中文标题。

对应阶段 5 报告的两个已复现缺陷（docs/evidence/stage5-defects.log）：
- 缺陷 1：单图归档 ASCII 标题 239 字符时，atomic_write_text 用 `.{target.name}.`
  前缀生成约 256 字符临时名，触发 OSError [Errno 36]。修复为固定短前缀 `.nf-`，
  保留原子写语义与 D1 的 PermissionError 退避重试。
- 缺陷 2：`"超长中文标题"*17`（UTF-8 306 字节）按 UTF-16 限到 240 码元后仍超
  ext4 255 字节。修复为文件名限长同时考虑 UTF-16 码元与 UTF-8 字节两个上限，
  截断时追加 6 位哈希防碰撞，且对重复清洗幂等；正文/frontmatter 标题始终完整。

运行：
    python -m pytest tests/test_v03_stage6.py -q
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from config import Settings
from src import markdown_gen, organizer, storage


def _settings(root: Path) -> Settings:
    settings = Settings(
        watch_dir=root / "inbox",
        output_dir=root / "output",
        api_key="",
        api_base="http://127.0.0.1",
        model="test-model",
    )
    settings.vault_root = str(root / "vault")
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


def _archive(root: Path, title: str, source: str, course: str = "高等数学") -> Path:
    settings = _settings(root)
    return organizer.archive_note(
        _note_payload(title),
        {"source": source, "source_type": "image", "course": course, "subject": "数学"},
        settings,
    )


def _utf16_units(text: str) -> int:
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def _utf8_bytes(text: str) -> int:
    return len(text.encode("utf-8", "surrogatepass"))


IS_WINDOWS = os.name == "nt"


def _readable(path: Path) -> Path:
    """Windows 上超过 MAX_PATH 的路径只能用扩展路径访问，用于断言真实落盘内容。"""
    text = str(path)
    if not IS_WINDOWS or text.startswith("\\\\?\\") or len(text) < 248:
        return path
    return Path("\\\\?\\" + str(path.resolve() if path.exists() else path.absolute()))


class _TempCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()


class TempNamePrefixTests(_TempCase):
    """缺陷 1：临时文件名不得继承完整目标文件名。"""

    def test_atomic_write_temp_prefix_is_fixed_and_short(self) -> None:
        """mkstemp 使用固定短前缀，长度不随目标文件名增长。"""
        target = self.root / "note.md"
        captured: dict[str, str] = {}
        real_mkstemp = tempfile.mkstemp

        def spy(*args, **kwargs):
            captured.update({k: str(v) for k, v in kwargs.items() if k in ("prefix", "suffix", "dir")})
            return real_mkstemp(*args, **kwargs)

        with mock.patch.object(storage.tempfile, "mkstemp", side_effect=spy):
            storage.atomic_write_text(target, "内容\n")
        self.assertEqual(captured["prefix"], storage.TEMP_PREFIX)
        self.assertLessEqual(len(captured["prefix"]), 8, "临时前缀必须保持短小")
        self.assertNotIn("note.md", captured["prefix"], "前缀不得继承目标文件名")

    def test_atomic_write_survives_242_char_target_name(self) -> None:
        """242 字符目标名（239 stem + .md）原子写成功，无 Errno 36、无临时残留。

        Windows 上该长度的完整路径必然超过 260 字符 MAX_PATH，普通路径读不到，
        所以改用扩展路径校验落盘内容；产品侧由 organizer 的路径预算避免生成这种路径。
        """
        stem = "A" * 239
        target = self.root / f"{stem}.md"
        self.assertEqual(len(target.name), 242)
        result = storage.atomic_write_text(target, "长名文件\n")
        self.assertEqual(result, target)
        self.assertEqual(_readable(target).read_text(encoding="utf-8"), "长名文件\n")
        temps = [p for p in self.root.rglob(f"*{storage.TEMP_SUFFIX}")]
        self.assertEqual(temps, [], "写入完成后不得残留临时文件")
        # 超 MAX_PATH 的文件只能用扩展路径删除，否则 tearDown 的目录清理会失败
        _readable(target).unlink()


class AsciiTitlePairTests(_TempCase):
    """缺陷 1 对拍：238（原本可成功）与 239（原本 Errno 36）字符标题现在行为一致。"""

    def test_ascii_238_and_239_char_titles_both_archive(self) -> None:
        targets = {}
        for length in (238, 239):
            title = "A" * length
            target = _archive(self.root, title, f"long-{length}.png")
            self.assertTrue(target.is_file(), f"{length} 字符标题必须归档成功")
            if IS_WINDOWS:
                # Windows 上 242 字符文件名 + 任意 vault 目录必然超过 260 字符 MAX_PATH，
                # 这类路径 Obsidian 与资源管理器都打不开，因此按路径预算截断文件名；
                # 标题完整性由下面的正文断言保证。
                self.assertLessEqual(len(str(target)), organizer.PATH_TRUNCATE_THRESHOLD)
            else:
                self.assertEqual(target.stem, title)
            self.assertIn(title, target.read_text(encoding="utf-8"), "标题需完整保留")
            targets[length] = target
        self.assertNotEqual(targets[238], targets[239])
        temps = [p for p in self.root.rglob(f"*{storage.TEMP_SUFFIX}")]
        self.assertEqual(temps, [])

    def test_239_char_title_sequence_suffix_still_writable(self) -> None:
        """239 字符标题被另一来源占用时加 -2 序号（245 字符）仍可写。"""
        title = "B" * 239
        first = _archive(self.root, title, "first.png")
        second = _archive(self.root, title, "second.png")
        self.assertTrue(first.is_file() and second.is_file())
        self.assertNotEqual(first, second, "同名不同来源必须落到不同文件")
        if not IS_WINDOWS:
            self.assertEqual(second.name, f"{title}-2.md")
        self.assertLessEqual(_utf8_bytes(second.name), 255, "序号后缀不得突破 POSIX 字节上限")


class LongChineseTitleTests(_TempCase):
    """缺陷 2：UTF-16 码元达标但 UTF-8 字节超限的中文标题。"""

    def test_306_byte_chinese_title_archives_with_full_title(self) -> None:
        """"超长中文标题"*17（102 字符 / UTF-8 306 字节）单图归档成功且标题完整。"""
        title = "超长中文标题" * 17
        self.assertEqual(_utf8_bytes(title), 306)
        target = _archive(self.root, title, "cjk306.png")
        self.assertTrue(target.is_file())
        self.assertLessEqual(_utf8_bytes(target.stem), markdown_gen.MAX_FILENAME_BYTES)
        self.assertLessEqual(_utf8_bytes(target.name), 255, "POSIX 单目录项 255 字节上限")
        self.assertLessEqual(_utf16_units(target.stem), markdown_gen.MAX_FILENAME_LENGTH)
        text = target.read_text(encoding="utf-8")
        self.assertIn(title, text, "frontmatter/正文中的标题必须完整保留")

    def test_mixed_cjk_ascii_title_archives(self) -> None:
        """中英混合超长标题同时受码元与字节两个上限约束。"""
        title = "中" * 90 + "EnglishTail" + "文" * 90
        self.assertGreater(_utf8_bytes(title), 306)
        target = _archive(self.root, title, "mixed.png")
        self.assertTrue(target.is_file())
        self.assertLessEqual(_utf8_bytes(target.stem), markdown_gen.MAX_FILENAME_BYTES)
        self.assertLessEqual(_utf16_units(target.stem), markdown_gen.MAX_FILENAME_LENGTH)
        self.assertIn(title, target.read_text(encoding="utf-8"))

    def test_fit_component_is_idempotent_and_hash_marked(self) -> None:
        """截断结果追加 6 位哈希，且重复清洗幂等（目录组件会被二次 sanitize）。"""
        title = "超长中文标题" * 17
        once = markdown_gen.sanitize_filename(title)
        twice = markdown_gen.sanitize_filename(once)
        self.assertEqual(once, twice, "sanitize_filename 必须幂等")
        self.assertRegex(once, r"-[0-9a-f]{6}$", "截断名需以 6 位十六进制哈希结尾")
        self.assertGreaterEqual(_utf16_units(title), _utf16_units(once))
        ascii_title = "C" * 300
        once = markdown_gen.sanitize_filename(ascii_title)
        self.assertEqual(once, markdown_gen.sanitize_filename(once))
        self.assertRegex(once, r"-[0-9a-f]{6}$")

    def test_distinct_long_titles_sharing_prefix_get_distinct_files(self) -> None:
        """共享长前缀的两个不同标题必须落到不同文件（哈希防碰撞）。"""
        base = "超长中文标题" * 17
        first = _archive(self.root, base, "one.png")
        second = _archive(self.root, base + "尾", "two.png")
        self.assertNotEqual(first, second, "不同长名截断后不得互相覆盖")
        self.assertTrue(first.is_file() and second.is_file())
        for target in (first, second):
            stem_hash = target.stem.rpartition("-")[2]
            self.assertEqual(len(stem_hash), 6)
            int(stem_hash, 16)


if __name__ == "__main__":
    unittest.main()
