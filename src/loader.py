"""输入加载：把图片 / PDF / .goodnotes 统一转成「页面」，供后续处理复用。

- 图片：本身即一页
- PDF：有文字层且不是整页图片时直接抽取文字（保留段落/换行），
  扫描件、手写翻拍、矢量图页用 PyMuPDF 栅格化后走视觉识别
- .goodnotes：zip 容器，页内容存放在 attachments/ 下，一页可能由多个图片片段组成；
  按 notes/*.pb 的页对象引用与 index.notes.pb 的页序把同页片段拼接成整页
  （去白边 / 重叠匹配 / 重复片段丢弃）。矢量笔迹不渲染，只有笔迹没有可用图片时明确报错
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import logging
import re
import shutil
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from PIL import Image

from config import IMAGE_EXTENSIONS
from src import storage

logger = logging.getLogger(__name__)

GOODNOTES_EXT = ".goodnotes"
DOCUMENT_EXTENSIONS = IMAGE_EXTENSIONS + (".pdf", GOODNOTES_EXT)
PDF_DPI = 200

# 单个图片片段的最小面积；更小的多为页面装饰或空白占位
PAGE_IMAGE_MIN_AREA = 50_000
# 拼接后页图的最大宽度，避免超宽片段把整页撑得过大
COMPOSE_MAX_WIDTH = 2400
# GoodNotes protobuf 索引里的 GUID（ASCII 存储，可直接正则提取）
_GUID_PATTERN = re.compile(
    rb"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}"
)


@contextlib.contextmanager
def _open_pdf(source: Path):
    """打开 PDF；Windows 超长路径改从扩展路径读字节流，绕开 MuPDF 的 MAX_PATH 限制。"""
    io_source = storage._extended_path(Path(source))
    if str(io_source) != str(source):
        data = io_source.read_bytes()
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            yield doc
    else:
        with pymupdf.open(source) as doc:
            yield doc


@dataclass
class Page:
    """一页输入。

    - 扫描件/图片页：image_path 指向可预处理的图片
    - 有文字层的 PDF 页：text 为按版面顺序抽取的文字，无需栅格化
    """

    index: int
    image_path: Path | None = None
    text: str | None = None


def load_pages(
    source: Path,
    work_dir: Path,
    dpi: int = PDF_DPI,
    text_min_chars: int = 40,
    image_coverage_max: float = 0.2,
) -> list[Page]:
    """把任意受支持的输入拆成页面列表（保持原有一次性返回的调用方式）。"""
    stream = PageStream(source, work_dir, dpi, text_min_chars, image_coverage_max)
    stream.prepare()
    return list(stream)


class PageStream:
    """页面流：PDF 逐页栅格化，处理完一页再拆下一页，避免整本先落盘。

    - prepare() 只做准备（打开 PDF 取页数 / 解包 .goodnotes），total 立即可用
    - 迭代 PDF 时每页才做 200dpi 栅格化，首屏延迟与临时盘峰值从「整本」降到「一页」
    - .goodnotes 仍是两阶段（先落盘候选图才能按画幅筛选），但不再把全部附件读进内存
    """

    def __init__(
        self,
        source: Path,
        work_dir: Path,
        dpi: int = PDF_DPI,
        text_min_chars: int = 40,
        image_coverage_max: float = 0.2,
    ) -> None:
        self.source = Path(source)
        self.work_dir = Path(work_dir)
        self.dpi = dpi
        self.text_min_chars = text_min_chars
        self.image_coverage_max = image_coverage_max
        self.total = 0
        self._kind = ""
        self._pages: list[Page] = []

    def prepare(self) -> int:
        suffix = self.source.suffix.lower()
        if suffix in IMAGE_EXTENSIONS:
            self._kind = "image"
            self._pages = [Page(1, self.source)]
        elif suffix == ".pdf":
            self._kind = "pdf"
            with _open_pdf(self.source) as doc:
                if doc.page_count == 0:
                    raise ValueError(f"PDF 没有可渲染页面: {self.source.name}")
                self.total = int(doc.page_count)
            return self.total
        elif suffix == GOODNOTES_EXT:
            self._kind = "goodnotes"
            self._pages = _goodnotes_pages(
                self.source, self.work_dir, self.dpi, self.text_min_chars, self.image_coverage_max
            )
        else:
            raise ValueError(f"不支持的文件类型: {self.source.suffix}")
        self.total = len(self._pages)
        return self.total

    def __iter__(self):
        if self._kind == "pdf":
            yield from self._iter_pdf()
            return
        yield from self._pages

    def _iter_pdf(self):
        output_dir = _page_dir(self.source, self.work_dir)
        zoom = self.dpi / 72.0
        matrix = pymupdf.Matrix(zoom, zoom)
        text_pages = 0
        rendered = 0
        with _open_pdf(self.source) as doc:
            for page in doc:
                index = page.number + 1
                text = _extract_page_text(page)
                if _is_text_page(page, text, self.text_min_chars, self.image_coverage_max):
                    text_pages += 1
                    yield Page(index, None, text)
                    continue
                pixmap = page.get_pixmap(matrix=matrix, colorspace=pymupdf.csRGB, alpha=False)
                # 中间页图只需喂给预处理：JPEG q90 编码比 PNG 快约 3 倍、体积小 4 倍
                target = output_dir / f"p{index:03d}.jpg"
                pixmap.save(str(target), jpg_quality=90)
                rendered += 1
                yield Page(index, target)
        logger.info(
            "PDF 已解析 %d 页（文字层 %d 页，视觉 %d 页）: %s",
            text_pages + rendered,
            text_pages,
            rendered,
            self.source.name,
        )


def estimate_pages(source: Path) -> tuple[int, int]:
    """快速估算页数与模型调用次数，不做栅格化、不读图。

    图片按 1 页；PDF 按页数；.goodnotes 优先按页对象（index.notes.pb）数估算，
    缺页索引时退回 attachments 中的图片附件数。
    有文字层的 PDF 页仍会过一次文本模型，所以调用次数按页数计。
    估算失败时返回 (1, 1)，让界面至少能给出量级。
    """
    source = Path(source)
    suffix = source.suffix.lower()
    try:
        if suffix in IMAGE_EXTENSIONS:
            return 1, 1
        if suffix == ".pdf":
            with _open_pdf(source) as doc:
                pages = max(int(doc.page_count), 1)
            return pages, pages
        if suffix == GOODNOTES_EXT:
            with zipfile.ZipFile(storage._extended_path(source)) as archive:
                # 页数以页对象（index.notes.pb 中的 notes/<GUID>）为准：
                # 一个 GoodNotes 页可能由多个图片片段拼成，附件数并不等于页数。
                page_guids = _page_object_order(archive)
                if page_guids:
                    pages = len(page_guids)
                else:
                    # GoodNotes 附件通常没有扩展名，不能只按后缀统计；读文件头判图片类型
                    image_count = 0
                    for name in _ordered_image_entries(archive):
                        if not name.startswith("attachments/") or name.endswith("/"):
                            continue
                        try:
                            if _detect_kind(archive.read(name)[:8]) in ("png", "jpeg"):
                                image_count += 1
                        except KeyError:
                            continue
                    pages = image_count
            pages = max(pages, 1)
            return pages, pages
    except Exception as exc:  # 估算只是提示，读不了就按 1 页算
        logger.debug("估算页数失败 %s: %s", source.name, exc)
    return 1, 1


def _page_dir(source: Path, work_dir: Path) -> Path:
    target = Path(work_dir) / source.stem
    target.mkdir(parents=True, exist_ok=True)
    return target


def _extract_page_text(page: "pymupdf.Page") -> str:
    """按版面顺序抽取文字，保留段落与换行结构。"""
    parts: list[str] = []
    for block in page.get_text("blocks", sort=True):
        if len(block) >= 7 and block[6] != 0:
            continue  # 图片块，文字路径不处理图内信息
        text = str(block[4]).strip()
        if text:
            parts.append(text)
    return "\n\n".join(parts)


def _is_text_page(page: "pymupdf.Page", text: str, min_chars: int, coverage_max: float) -> bool:
    """文字够多且页面不是整页图片（扫描件/手写翻拍）时才走文本路径。

    像「手写页上叠了几行电子标注」的 PDF，文字层只有几十个字、
    图片却覆盖大半页，这时必须走视觉识别，否则会丢掉手写和图表。
    """
    chars = len(re.sub(r"\s+", "", text))
    if chars < min_chars:
        return False

    area = page.rect.width * page.rect.height
    if area <= 0:
        return True

    covered = 0.0
    for info in page.get_image_info():
        rect = pymupdf.Rect(info.get("bbox"))
        covered += max(rect.width, 0.0) * max(rect.height, 0.0)
    if covered / area > coverage_max:
        return False

    # 矢量图页（工程图/流程图）：文字只是标注，整页视觉识别才能保留结构
    try:
        drawings = page.get_drawings()
    except Exception:
        drawings = []
    if len(drawings) > 40 and chars < 400:
        return False
    return True


def _pdf_pages(
    source: Path,
    work_dir: Path,
    dpi: int,
    text_min_chars: int = 40,
    image_coverage_max: float = 0.2,
) -> list[Page]:
    """逐页解析 PDF：有文字层且非整页图片的走文本，其余栅格化。"""
    output_dir = _page_dir(source, work_dir)
    pages: list[Page] = []
    text_pages = 0

    with _open_pdf(source) as doc:
        if doc.page_count == 0:
            raise ValueError(f"PDF 没有可渲染页面: {source.name}")

        zoom = dpi / 72.0
        matrix = pymupdf.Matrix(zoom, zoom)
        for page in doc:
            index = page.number + 1
            text = _extract_page_text(page)
            if _is_text_page(page, text, text_min_chars, image_coverage_max):
                pages.append(Page(index, None, text))
                text_pages += 1
                continue

            pixmap = page.get_pixmap(matrix=matrix, colorspace=pymupdf.csRGB, alpha=False)
            target = output_dir / f"p{index:03d}.jpg"
            pixmap.save(str(target), jpg_quality=90)
            pages.append(Page(index, target))

    logger.info(
        "PDF 已解析 %d 页（文字层 %d 页，视觉 %d 页）: %s",
        len(pages),
        text_pages,
        len(pages) - text_pages,
        source.name,
    )
    return pages


def _detect_kind(data: bytes) -> str:
    if data[:4] == b"%PDF":
        return "pdf"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    return "unknown"


def _ordered_image_entries(archive: zipfile.ZipFile) -> list[str]:
    """按 index.attachments.pb 里的顺序取附件名；解析失败则退回 zip 顺序。"""
    ordered: list[str] = []
    try:
        index_bytes = archive.read("index.attachments.pb")
        for match in re.findall(rb"attachments/[0-9A-Fa-f-]{10,}", index_bytes):
            name = match.decode("ascii", errors="ignore")
            if name in archive.namelist() and name not in ordered:
                ordered.append(name)
    except KeyError:
        pass

    for name in archive.namelist():
        if name.startswith("attachments/") and name not in ordered:
            ordered.append(name)
    return ordered


def _move_into_place(source: Path, target: Path) -> None:
    """把候选页图改成最终文件名。

    Windows 上杀毒软件可能短暂占用刚写入的文件，rename 会报 WinError 32；
    重试几次仍失败时退化为复制 + 删除，保证不因瞬时占用丢掉整份文档。
    """
    for _ in range(5):
        try:
            source.replace(target)
            return
        except PermissionError:
            time.sleep(0.05)
    shutil.copyfile(source, target)
    try:
        source.unlink()
    except OSError:
        pass


def _page_object_order(archive: zipfile.ZipFile) -> list[str]:
    """页对象顺序：以 index.notes.pb 中的出现顺序为准（GoodNotes 真实页序）。

    附件注册表顺序只是插入顺序，与页面顺序并不同步；这里直接读页索引。
    """
    try:
        data = archive.read("index.notes.pb")
    except KeyError:
        return []

    order: list[str] = []
    seen: set[str] = set()
    for match in re.finditer(rb"notes/(" + _GUID_PATTERN.pattern + rb")", data):
        guid = match.group(1).decode("ascii").upper()
        if guid not in seen:
            seen.add(guid)
            order.append(guid)
    return order


def _page_image_refs(
    archive: zipfile.ZipFile, page_guid: str, image_guids: set[str]
) -> list[str]:
    """页对象里按出现顺序引用到的图片附件（同一附件只取一次）。"""
    try:
        buf = archive.read(f"notes/{page_guid}")
    except KeyError:
        return []

    refs: list[str] = []
    seen: set[str] = set()
    for match in _GUID_PATTERN.finditer(buf):
        guid = match.group(0).decode("ascii").upper()
        if guid in image_guids and guid not in seen:
            seen.add(guid)
            refs.append(guid)
    return refs


def _trim_white_border(img: Image.Image, threshold: int = 246) -> Image.Image:
    """裁掉四周纯白边，避免拼接后留下大片空白。"""
    mask = img.convert("L").point(lambda value: 255 if value < threshold else 0)
    box = mask.getbbox()
    return img.crop(box) if box else img


def _match_overlap(canvas: Image.Image, strip: Image.Image) -> int:
    """判断新片段与已拼画布的关系。

    返回 -1 表示整条内容已在画布中（直接跳过），>0 表示顶部与画布底部的重叠行数，
    0 表示无重叠。依赖 cv2 做归一化模板匹配，缺少 cv2 或匹配异常时退化为直接拼接。
    """
    try:
        import cv2
        import numpy as np
    except Exception:
        return 0

    try:
        canvas_gray = np.asarray(canvas.convert("L"))
        strip_gray = np.asarray(strip.convert("L"))
        if canvas_gray.size == 0 or strip_gray.shape[0] < 24:
            return 0
        # 纯色片段方差为 0，CCOEFF 会把任意两块纯色判成 1.0（假重复/假重叠），
        # 这类片段直接按无重叠纵向拼接即可
        if float(canvas_gray.std()) < 1e-6 or float(strip_gray.std()) < 1e-6:
            return 0

        if strip_gray.shape[0] <= canvas_gray.shape[0] and strip_gray.shape[1] <= canvas_gray.shape[1]:
            result = cv2.matchTemplate(canvas_gray, strip_gray, cv2.TM_CCOEFF_NORMED)
            # 纯色/近纯色片段方差为 0，CCOEFF 会产生 NaN，不能拿 NaN 去比较
            if np.isfinite(result).any() and float(np.nanmax(result)) >= 0.985:
                return -1

        band_height = min(160, strip_gray.shape[0] // 3)
        if (
            band_height < 24
            or band_height > canvas_gray.shape[0]
            or strip_gray.shape[1] > canvas_gray.shape[1]
        ):
            return 0
        result = cv2.matchTemplate(canvas_gray, strip_gray[:band_height], cv2.TM_CCOEFF_NORMED)
        _, score, _, location = cv2.minMaxLoc(result)
        if not np.isfinite(score) or score < 0.93:
            return 0
        overlap = canvas_gray.shape[0] - location[1]
        return overlap if band_height < overlap <= strip_gray.shape[0] else 0
    except Exception as exc:  # 模板匹配只是优化手段，任何异常都退化为直接拼接
        logger.debug("重叠匹配失败，按无重叠处理: %s", exc)
        return 0


def _compose_page(images: list[Image.Image], stats: dict[str, int]) -> Image.Image:
    """把同一页的多个片段按页内顺序纵向拼成一张整页图。

    片段来自同一页、纸张比例一致但缩放不同：先统一到最大片段宽度，
    再按引用顺序纵向对齐；与已拼内容重复的片段整条丢弃，只重叠一部分的裁掉重叠行。
    """
    if len(images) == 1:
        return images[0].convert("RGB")

    target_width = min(max(img.width for img in images), COMPOSE_MAX_WIDTH)
    canvas: Image.Image | None = None
    for raw in images:
        strip = raw.convert("RGB")
        if strip.width != target_width:
            strip = strip.resize(
                (target_width, max(1, round(strip.height * target_width / strip.width))),
                Image.Resampling.LANCZOS,
            )
        strip = _trim_white_border(strip)

        if canvas is None:
            canvas = strip
            continue

        overlap = _match_overlap(canvas, strip)
        if overlap < 0:
            stats["duplicate_strips"] += 1
            continue
        if overlap > 0:
            strip = strip.crop((0, overlap, strip.width, strip.height))
            stats["trimmed_strips"] += 1
            if strip.height < 8:
                continue

        merged = Image.new("RGB", (target_width, canvas.height + strip.height), "white")
        merged.paste(canvas, (0, 0))
        merged.paste(strip, (0, canvas.height))
        canvas = merged

    return canvas if canvas is not None else images[0].convert("RGB")


def _goodnotes_pages(
    source: Path,
    work_dir: Path,
    dpi: int = PDF_DPI,
    text_min_chars: int = 40,
    image_coverage_max: float = 0.2,
) -> list[Page]:
    """从 .goodnotes 的 zip 容器中按页对象提取并拼接页面。

    GoodNotes 把一页拆成多个图片附件放在 attachments/ 下。这里以 notes/*.pb 中的
    附件引用为准，把同一页的片段按顺序拼成一张整页图，页序取 index.notes.pb；
    缺少页索引时退回附件注册表顺序逐图提取。notes/*.pb 里的矢量笔迹仍不渲染。
    """
    output_dir = _page_dir(source, work_dir)
    # 清掉上次运行遗留的候选图与页图（含旧版本写出的 gn*.jpg），避免重跑残留旧页
    for pattern in ("cand*", "gn*.png", "gn*.jpg"):
        for stale in output_dir.glob(pattern):
            try:
                stale.unlink()
            except OSError:
                pass

    stats = {
        "tiny": 0,
        "duplicate_images": 0,
        "duplicate_strips": 0,
        "trimmed_strips": 0,
        "pages_without_image": 0,
    }
    pages: list[Page] = []
    skipped_pages: list[str] = []
    embedded_pdfs: list[tuple[str, Path]] = []
    groups: list[tuple[str, list[str]]] = []

    with zipfile.ZipFile(storage._extended_path(source)) as archive:
        attachment_entries = {
            Path(name).name.upper(): name
            for name in archive.namelist()
            if name.startswith("attachments/") and not name.endswith("/")
        }

        image_guids: set[str] = set()
        for guid, entry in attachment_entries.items():
            with archive.open(entry) as handle:
                head = handle.read(8)
            kind = _detect_kind(head)
            if kind in ("png", "jpeg"):
                image_guids.add(guid)
            elif kind == "pdf":
                pdf_path = output_dir / f"{Path(entry).name}.pdf"
                pdf_path.write_bytes(archive.read(entry))
                embedded_pdfs.append((entry, pdf_path))

        page_order = _page_object_order(archive)
        if page_order:
            groups = [
                (page_guid, _page_image_refs(archive, page_guid, image_guids))
                for page_guid in page_order
            ]
        else:
            logger.warning("未找到页对象索引，按附件顺序逐图提取: %s", source.name)
            # 沿用现版 index.attachments.pb 排序能力，兜底顺序比单纯 zip 顺序更稳
            ordered_guids: list[str] = []
            for name in _ordered_image_entries(archive):
                if not name.startswith("attachments/"):
                    continue
                guid = Path(name).name.upper()
                if guid in image_guids and guid not in ordered_guids:
                    ordered_guids.append(guid)
            groups = [(guid, [guid]) for guid in ordered_guids]

        for page_guid, refs in groups:
            images: list[Image.Image] = []
            digests: set[str] = set()
            for guid in refs:
                entry = attachment_entries.get(guid)
                if entry is None:
                    continue
                data = archive.read(entry)
                digest = hashlib.sha256(data).hexdigest()
                if digest in digests:
                    stats["duplicate_images"] += 1
                    continue
                try:
                    with Image.open(io.BytesIO(data)) as img:
                        if img.width * img.height < PAGE_IMAGE_MIN_AREA:
                            stats["tiny"] += 1
                            continue
                        images.append(img.convert("RGB"))
                except OSError:
                    continue
                digests.add(digest)

            if not images:
                stats["pages_without_image"] += 1
                skipped_pages.append(page_guid)
                continue

            composed = _compose_page(images, stats)
            page_no = len(pages) + 1
            candidate = output_dir / f"cand{page_no:03d}.png"
            target = output_dir / f"gn{page_no:03d}.png"
            composed.save(candidate, "PNG")
            # 同卷原子改名落位；杀软短暂占用时退化为复制 + 删除（现版不变量）
            _move_into_place(candidate, target)
            pages.append(Page(page_no, target))

    if not pages and not embedded_pdfs:
        raise ValueError(
            f"{source.name} 未找到可用的页面图片：该文件可能只包含矢量笔迹（notes/*.pb），暂不支持渲染"
        )

    # 内嵌 PDF（如整本讲义）追加为后续页；单页 PDF 多为页面模板/背景，不作为内容页
    for name, pdf_path in embedded_pdfs:
        try:
            with pymupdf.open(pdf_path) as probe:
                page_count = probe.page_count
        except Exception as exc:
            logger.warning("内嵌 PDF 无法打开 %s: %s", name, exc)
            pdf_path.unlink(missing_ok=True)
            continue
        if page_count <= 1:
            logger.info("跳过单页内嵌 PDF（视为页面模板）: %s", name)
            pdf_path.unlink(missing_ok=True)
            continue
        try:
            sub_pages = _pdf_pages(
                pdf_path, output_dir / "embedded", dpi, text_min_chars, image_coverage_max
            )
        except Exception as exc:  # 内嵌 PDF 损坏不影响已提取的图片页
            logger.warning("内嵌 PDF 解析失败 %s: %s", name, exc)
            continue
        finally:
            # 内嵌 PDF 只是中间容器，拆完页就删，避免 1GB 级输入残留几十 MB 临时文件
            pdf_path.unlink(missing_ok=True)
        for page in sub_pages:
            pages.append(Page(len(pages) + 1, page.image_path))

    logger.info(
        ".goodnotes 共 %d 个页对象：拼接 %d 页，无可用图片 %d 页；"
        "丢弃重复图 %d 张、整条重复片段 %d 条、裁掉重叠 %d 处、过小图片 %d 张: %s",
        len(groups),
        len(pages),
        stats["pages_without_image"],
        stats["duplicate_images"],
        stats["duplicate_strips"],
        stats["trimmed_strips"],
        stats["tiny"],
        source.name,
    )
    if skipped_pages:
        logger.info(
            "无可用图片的页对象（%d）: %s",
            len(skipped_pages),
            ", ".join(guid[:8] for guid in skipped_pages[:20]),
        )
    logger.info(".goodnotes 提取到 %d 页: %s", len(pages), source.name)
    return pages
