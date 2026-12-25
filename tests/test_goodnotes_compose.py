"""GoodNotes「按页对象拼接」回归测试。

覆盖 stash@{0}（e7c5e15）引入、后适配到 release/0.3.1 的能力：

- 页数估算以 index.notes.pb 中的页对象数为准，而不是 attachments 附件数；
- notes/<PAGE_GUID> 内的附件引用顺序即同页片段的拼接顺序；
- 去白边、重叠匹配（整条重复 / 纵向重叠 / 无关片段 / 纯色片段）；
- 端到端：同一页的多个片段拼成一张整页图，未被页对象引用的附件不成页；
- 缺 index.notes.pb 时退回附件顺序；过小片段与纯矢量页被跳过；
- 重跑清理旧 gn*/cand* 产物；Windows 超长源路径下扩展路径读取仍可用。

夹具全部在临时目录里现场生成，不依赖被 .gitignore 忽略的 57MB 真实样本。
"""

from __future__ import annotations

import io
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

from src import loader, storage

try:
    import cv2  # noqa: F401
    import numpy  # noqa: F401

    HAS_CV = True
except ImportError:
    HAS_CV = False


PAGE_A = "11111111-1111-4111-8111-111111111111"
PAGE_B = "22222222-2222-4222-8222-222222222222"
IMG_A1 = "AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAA01"
IMG_A2 = "AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAA02"
IMG_B1 = "BBBBBBBB-BBBB-4BBB-8BBB-BBBBBBBBBB01"
IMG_DECOY = "CCCCCCCC-CCCC-4CCC-8CCC-CCCCCCCCCC01"
IMG_TINY = "DDDDDDDD-DDDD-4DDD-8DDD-DDDDDDDDDD01"

W, H = 260, 210  # 260*210=54600 > PAGE_IMAGE_MIN_AREA(50000)


def _png(color: tuple[int, int, int], size: tuple[int, int] = (W, H)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()


def _structured_png() -> bytes:
    """带网格/渐变的非纯色图，供模板匹配类用例使用。"""
    width, height = 240, 420
    arr = Image.new("RGB", (width, height))
    pixels = arr.load()
    for y in range(height):
        for x in range(width):
            pixels[x, y] = (30 + y // 3, 60, 200 - y // 3)
    draw = ImageDraw.Draw(arr)
    for x in range(0, width, 24):
        draw.line([(x, 0), (x, height)], fill=(0, 0, 0), width=2)
    for y in range(0, height, 24):
        draw.line([(0, y), (width, y)], fill=(0, 0, 0), width=2)
    draw.rectangle([40, 220, 120, 300], fill=(255, 220, 0))
    draw.ellipse([130, 60, 210, 150], fill=(0, 180, 0))
    buf = io.BytesIO()
    arr.save(buf, format="PNG")
    return buf.getvalue()


def _write_goodnotes(
    path: Path,
    *,
    with_page_index: bool = True,
    include_tiny: bool = True,
    include_decoy: bool = True,
    page_a_refs: tuple[str, ...] = (IMG_A1, IMG_A2),
) -> None:
    """构造结构与真实 .goodnotes 一致的最小 zip（附件无扩展名）。"""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        # 页对象 blob：里面按顺序写入附件 GUID 引用
        zf.writestr(f"notes/{PAGE_A}", b"prefix-" + b"-".join(g.encode() for g in page_a_refs))
        zf.writestr(f"notes/{PAGE_B}", IMG_B1.encode())
        if with_page_index:
            zf.writestr(
                "index.notes.pb",
                b"\x0a" + f"notes/{PAGE_A}".encode() + b" notes/" + PAGE_B.encode(),
            )
        # 附件（GoodNotes 真实附件名就是裸 GUID，没有 .png 后缀）
        zf.writestr(f"attachments/{IMG_A1}", _png((200, 30, 30)))
        zf.writestr(f"attachments/{IMG_A2}", _png((30, 30, 200)))
        zf.writestr(f"attachments/{IMG_B1}", _png((30, 160, 60)))
        if include_decoy:
            zf.writestr(f"attachments/{IMG_DECOY}", _png((240, 200, 0)))
        if include_tiny:
            zf.writestr(f"attachments/{IMG_TINY}", _png((10, 10, 10), (10, 10)))


class PageObjectIndexTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "sample.goodnotes"
        _write_goodnotes(self.path)
        self.archive = zipfile.ZipFile(self.path)

    def tearDown(self) -> None:
        self.archive.close()
        self._tmp.cleanup()

    def test_page_object_order_follows_index_notes_pb(self) -> None:
        self.assertEqual(loader._page_object_order(self.archive), [PAGE_A, PAGE_B])

    def test_page_image_refs_follow_blob_order_and_filter_unknown_guids(self) -> None:
        image_guids = {IMG_A1, IMG_A2, IMG_B1, IMG_DECOY, IMG_TINY}
        self.assertEqual(
            loader._page_image_refs(self.archive, PAGE_A, image_guids), [IMG_A1, IMG_A2]
        )
        self.assertEqual(
            loader._page_image_refs(self.archive, PAGE_B, image_guids), [IMG_B1]
        )

    def test_missing_index_returns_empty_order(self) -> None:
        plain = Path(self._tmp.name) / "no-index.goodnotes"
        with zipfile.ZipFile(plain, "w") as zf:
            zf.writestr(f"attachments/{IMG_A1}", _png((1, 2, 3)))
        with zipfile.ZipFile(plain) as archive:
            self.assertEqual(loader._page_object_order(archive), [])


class EstimatePagesTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_estimate_counts_page_objects_not_attachments(self) -> None:
        path = self.root / "two-pages-five-attachments.goodnotes"
        _write_goodnotes(path)
        # 2 个页对象；附件有 5 个（含 1 个未引用 decoy 与 1 个 10x10 小图）
        self.assertEqual(loader.estimate_pages(path), (2, 2))

    def test_estimate_falls_back_to_image_attachments_without_index(self) -> None:
        path = self.root / "no-index.goodnotes"
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr(f"attachments/{IMG_A1}", _png((200, 30, 30)))
            zf.writestr(f"attachments/{IMG_A2}", _png((30, 30, 200)))
            zf.writestr("attachments/not-an-image", b"plain text payload")
        # 裸 GUID 无后缀，必须靠文件头识别图片；非图片附件不计入
        self.assertEqual(loader.estimate_pages(path), (2, 2))


class TrimWhiteBorderTests(unittest.TestCase):
    def test_crops_to_content_bbox(self) -> None:
        image = Image.new("RGB", (100, 80), "white")
        ImageDraw.Draw(image).rectangle([20, 15, 70, 60], fill=(10, 10, 10))
        trimmed = loader._trim_white_border(image)
        self.assertEqual(trimmed.size, (51, 46))

    def test_full_bleed_image_keeps_size(self) -> None:
        image = Image.new("RGB", (40, 30), (12, 34, 56))
        self.assertEqual(loader._trim_white_border(image).size, (40, 30))


@unittest.skipUnless(HAS_CV, "未安装 opencv-python-headless / numpy 时跳过重叠匹配断言")
class MatchOverlapTests(unittest.TestCase):
    def setUp(self) -> None:
        structured = Image.open(io.BytesIO(_structured_png())).convert("RGB")
        self.structured = structured

    def test_fully_contained_strip_is_duplicate(self) -> None:
        canvas = self.structured
        strip = self.structured.crop((0, 100, 240, 260))
        self.assertEqual(loader._match_overlap(canvas, strip), -1)

    def test_vertical_overlap_returns_overlap_rows(self) -> None:
        canvas = self.structured.crop((0, 0, 240, 320))
        strip = self.structured.crop((0, 200, 240, 420))
        # 公共区域为 y=200..320，共 120 行
        self.assertEqual(loader._match_overlap(canvas, strip), 120)

    def test_unrelated_strip_returns_zero(self) -> None:
        import numpy as np

        rng = np.random.default_rng(42)
        noise = Image.fromarray(rng.integers(0, 255, (220, 240, 3), dtype=np.uint8), "RGB")
        canvas = self.structured.crop((0, 0, 240, 320))
        self.assertEqual(loader._match_overlap(canvas, noise), 0)

    def test_constant_color_strips_are_not_false_duplicates(self) -> None:
        # 回归：零方差片段会让 TM_CCOEFF_NORMED 得到 1.0/NaN，曾导致整页只剩第一张
        red = Image.new("RGB", (260, 210), (200, 30, 30))
        blue = Image.new("RGB", (260, 210), (30, 30, 200))
        self.assertEqual(loader._match_overlap(red, blue), 0)


@unittest.skipUnless(HAS_CV, "拼接依赖重叠匹配；无 cv2 时走直接拼接也可，但断言统计需要完整环境")
class ComposePageTests(unittest.TestCase):
    def test_strips_are_appended_in_reference_order(self) -> None:
        first = Image.new("RGB", (260, 210), (200, 30, 30))
        second = Image.new("RGB", (260, 210), (30, 30, 200))
        stats = {"duplicate_strips": 0, "trimmed_strips": 0}
        composed = loader._compose_page([first, second], stats)
        self.assertEqual(composed.size, (260, 420))
        self.assertEqual(composed.getpixel((130, 10)), (200, 30, 30))
        self.assertEqual(composed.getpixel((130, 410)), (30, 30, 200))
        self.assertEqual(stats["duplicate_strips"], 0)

    def test_duplicate_structured_strip_is_dropped(self) -> None:
        strip = Image.open(io.BytesIO(_structured_png())).convert("RGB").crop((0, 0, 240, 200))
        stats = {"duplicate_strips": 0, "trimmed_strips": 0}
        composed = loader._compose_page([strip, strip], stats)
        self.assertEqual(composed.size, (240, 200))
        self.assertEqual(stats["duplicate_strips"], 1)

    def test_single_image_is_converted_to_rgb(self) -> None:
        gray = Image.new("L", (30, 20), 128)
        composed = loader._compose_page([gray], {"duplicate_strips": 0, "trimmed_strips": 0})
        self.assertEqual(composed.mode, "RGB")
        self.assertEqual(composed.size, (30, 20))


class GoodnotesExtractionTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.work = self.root / "work"
        self.work.mkdir()
        self.source = self.root / "工程制图.goodnotes"
        _write_goodnotes(self.source)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_groups_fragments_by_page_object_and_writes_ordered_pages(self) -> None:
        pages = loader._goodnotes_pages(self.source, self.work)
        self.assertEqual([page.index for page in pages], [1, 2])

        page1_path, page2_path = pages[0].image_path, pages[1].image_path
        self.assertEqual(page1_path.name, "gn001.png")
        self.assertEqual(page2_path.name, "gn002.png")
        self.assertTrue(page1_path.is_file())
        self.assertTrue(page2_path.is_file())
        # 页 1 = 红 + 蓝两个片段纵向拼接；页 2 = 绿色单片段
        with Image.open(page1_path) as img:
            self.assertEqual(img.size, (260, 420))
            self.assertEqual(img.getpixel((130, 10)), (200, 30, 30))
            self.assertEqual(img.getpixel((130, 410)), (30, 30, 200))
        with Image.open(page2_path) as img:
            self.assertEqual(img.size, (260, 210))
            self.assertEqual(img.getpixel((130, 105)), (30, 160, 60))

        page_dir = self.work / self.source.stem
        leftovers = [p.name for p in page_dir.glob("cand*")]
        self.assertEqual(leftovers, [], "候选图落位后不得残留 cand*")

    def test_unreferenced_and_tiny_attachments_do_not_become_pages(self) -> None:
        pages = loader._goodnotes_pages(self.source, self.work)
        # 5 个图片附件（A1/A2/B1/decoy/tiny）只产出 2 个页对象页
        self.assertEqual(len(pages), 2)

    def test_rerun_clears_stale_page_images(self) -> None:
        page_dir = self.work / self.source.stem
        page_dir.mkdir(parents=True, exist_ok=True)
        stale = page_dir / "gn999.jpg"
        stale.write_bytes(b"stale")
        loader._goodnotes_pages(self.source, self.work)
        self.assertFalse(stale.exists(), "重跑必须清掉旧版本遗留的 gn*.jpg")
        self.assertEqual(sorted(p.name for p in page_dir.glob("gn*.png")), ["gn001.png", "gn002.png"])

    def test_missing_index_falls_back_to_attachment_order(self) -> None:
        source = self.root / "flat.goodnotes"
        with zipfile.ZipFile(source, "w") as zf:
            zf.writestr(f"attachments/{IMG_A1}", _png((200, 30, 30)))
            zf.writestr(f"attachments/{IMG_A2}", _png((30, 30, 200)))
            zf.writestr(f"attachments/{IMG_B1}", _png((30, 160, 60)))
        pages = loader._goodnotes_pages(source, self.work)
        self.assertEqual([page.index for page in pages], [1, 2, 3])
        for page in pages:
            self.assertTrue(page.image_path.is_file())

    def test_page_object_with_only_tiny_images_is_skipped(self) -> None:
        source = self.root / "tiny-only.goodnotes"
        with zipfile.ZipFile(source, "w") as zf:
            zf.writestr(f"notes/{PAGE_A}", IMG_TINY.encode())
            zf.writestr("index.notes.pb", f"notes/{PAGE_A}".encode())
            zf.writestr(f"attachments/{IMG_TINY}", _png((1, 1, 1), (10, 10)))
        with self.assertRaises(ValueError):
            loader._goodnotes_pages(source, self.work)


@unittest.skipUnless(os.name == "nt", "扩展路径绕过 MAX_PATH 的行为仅在 Windows 生效")
class LongGoodnotesSourcePathTests(unittest.TestCase):
    """源 .goodnotes 位于 >260 字符目录时，zip 读取必须走 \\\\?\\ 扩展路径。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.work = self.root / "work"
        self.work.mkdir()

    def tearDown(self) -> None:
        try:
            self._tmp.cleanup()
        except OSError:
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

    def test_goodnotes_over_280_chars_extracts_via_extended_path(self) -> None:
        deep = self.root
        while len(str(deep)) < 250:
            deep = deep / ("gn_" + "d" * 26)
        storage._extended_path(deep).mkdir(parents=True, exist_ok=True)
        source = deep / ("讲义_" + "g" * 100 + ".goodnotes")
        self.assertGreater(len(str(source)), 280)

        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(f"notes/{PAGE_A}", IMG_A1.encode() + b"-" + IMG_A2.encode())
            zf.writestr("index.notes.pb", f"notes/{PAGE_A}".encode())
            zf.writestr(f"attachments/{IMG_A1}", _png((200, 30, 30)))
            zf.writestr(f"attachments/{IMG_A2}", _png((30, 30, 200)))
        storage._extended_path(source).write_bytes(buffer.getvalue())

        self.assertEqual(loader.estimate_pages(source), (1, 1))
        pages = loader._goodnotes_pages(source, self.work)
        self.assertEqual(len(pages), 1)
        self.assertTrue(pages[0].image_path.is_file())
        with Image.open(pages[0].image_path) as img:
            self.assertEqual(img.size, (260, 420))


if __name__ == "__main__":
    unittest.main()
