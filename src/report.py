"""月度复盘：只读汇总 vault frontmatter 与处理清单，输出 Markdown / HTML。

设计约束（v0.2 第三批）：
- 只读：扫描 vault 与 manifests，不写入、不移动、不删除任何用户笔记；
- 不新建数据库：月度指标全部由 vault 的 frontmatter 与 output/manifests 现算；
- 缺字段、空月份、跨年、损坏笔记都返回可渲染的零值报告，而不是抛异常；
- Markdown 报告可直接阅读；HTML 自带打印样式，浏览器「打印 / 保存为 PDF」即可导出。

可独立运行：
    python -m src.report --vault output/vault --month 2026-12
    python -m src.report --vault output/vault --month 2026-12 --markdown report.md --html report.html
"""

from __future__ import annotations

import argparse
import calendar
import html
import json
import logging
import os
import re
import sys
from collections import deque
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

from src import contracts
from src.organizer import _io_path, _logical_path, _scan_root, split_frontmatter

logger = logging.getLogger(__name__)

MONTH_RE = re.compile(r"^(\d{4})-(\d{2})$")
SKIP_NOTE_TYPES = frozenset({"moc", "mindmap", "concept"})
REVIEW_TAG_HINTS = ("复习", "review", "错题", "待复习")
DEFAULT_TREND_MONTHS = 6


# ---------------------------------------------------------------------------
# 基础解析：所有函数都必须容错，损坏数据只跳过，不影响整份报告
# ---------------------------------------------------------------------------


def _read_text(path: Path) -> str | None:
    """只读打开文本；编码错误、权限错误都返回 None。"""
    try:
        return _io_path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return None


def _as_text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text or default


def _as_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:  # NaN
        return None
    if number > 1:
        number = number / 100 if number <= 100 else 1.0
    return max(0.0, min(number, 1.0))


def _as_tags(value: Any) -> list[str]:
    """兼容 list / 行内字符串 / 单个标签；绝不把字符串逐字符拆开。"""
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if isinstance(value, (list, tuple, set)):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def _parse_datetime(value: Any) -> datetime | None:
    """解析 ISO / 日期文本；时区只去掉偏移，不改变原本的墙上时间。"""
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    text = _as_text(value)
    if not text:
        return None
    candidate = text[:-1] + "+00:00" if text.endswith("Z") else text
    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError:
        try:
            parsed = datetime.strptime(text[:10], "%Y-%m-%d")
        except ValueError:
            return None
    return parsed.replace(tzinfo=None)


def _parse_month(month: str) -> tuple[int, int]:
    match = MONTH_RE.fullmatch(str(month or "").strip())
    if not match:
        raise ValueError("月份格式应为 YYYY-MM，例如 2026-12")
    year, number = int(match.group(1)), int(match.group(2))
    if not 1 <= number <= 12:
        raise ValueError("月份必须在 01 到 12 之间")
    return year, number


def _month_key(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def month_label(month: str) -> str:
    """把 ``YYYY-MM`` 转成中文月份标题。"""
    year, number = _parse_month(month)
    return f"{year}年{number}月"


def shift_month(month: str, delta: int) -> str:
    """按月份前后移动，自动处理跨年（如 2026-01 的上月是 2025-12）。"""
    year, number = _parse_month(month)
    shifted_year, shifted_month = _shift_month(year, number, int(delta))
    return _month_key(shifted_year, shifted_month)


def _iter_markdown(vault: Path) -> Iterable[Path]:
    """遍历 vault 下的 Markdown；跳过隐藏目录，并使用 Windows 长路径入口。"""
    try:
        entries = _scan_root(vault).rglob("*.md")
        for entry in entries:
            path = _logical_path(entry)
            try:
                relative = path.relative_to(vault)
            except ValueError:
                relative = path
            if any(part.startswith(".") for part in relative.parts[:-1]):
                continue
            yield path
    except OSError:
        return


def _path_keys(value: str) -> list[str]:
    """清单里的笔记路径可能是绝对/相对路径；给多种匹配键。"""
    text = str(value or "").strip()
    if not text:
        return []
    path = Path(text)
    keys = [os.path.normcase(text), os.path.normcase(str(path))]
    try:
        keys.append(os.path.normcase(str(path.resolve())))
    except OSError:
        pass
    return list(dict.fromkeys(keys))


def _normal_note_path(path: Path) -> str:
    try:
        return os.path.normcase(str(path.resolve()))
    except OSError:
        return os.path.normcase(str(path))


# ---------------------------------------------------------------------------
# 数据收集
# ---------------------------------------------------------------------------


def _collect_notes(vault: Path) -> list[dict[str, Any]]:
    """读取 vault 中所有可统计笔记；索引页、导图页、概念页不计入。"""
    notes: list[dict[str, Any]] = []
    if not _io_path(vault).is_dir():
        return notes

    for path in _iter_markdown(vault):
        text = _read_text(path)
        if text is None:
            logger.warning("读取笔记失败，已跳过：%s", path)
            continue
        meta, _body = split_frontmatter(text)
        note_type = _as_text(meta.get("type")).lower()
        if note_type in SKIP_NOTE_TYPES:
            continue

        created = _parse_datetime(meta.get("created"))
        reviewed = (
            _parse_datetime(meta.get("reviewed"))
            or _parse_datetime(meta.get("reviewed_at"))
            or _parse_datetime(meta.get("last_reviewed"))
        )
        tags = _as_tags(meta.get("tags"))
        course = _as_text(meta.get("course"), "未分类")
        subject = _as_text(meta.get("subject"), "未分类")
        notes.append(
            {
                "path": str(path),
                "key": _normal_note_path(path),
                "name": path.name,
                "title": _as_text(meta.get("title"), path.stem),
                "course": course,
                "subject": subject,
                "tags": tags,
                "created": created,
                "reviewed": reviewed,
                "page": _as_int(meta.get("page")),
                "confidence": _as_float(meta.get("confidence")),
                "source": _as_text(meta.get("source")),
                "source_type": _as_text(meta.get("source_type")),
            }
        )
    return notes


def _load_manifests(manifest_dir: Path | None) -> list[dict[str, Any]]:
    """只读加载清单 JSON；不触发 schema 迁移，不写回任何文件。"""
    if manifest_dir is None or not _io_path(manifest_dir).is_dir():
        return []
    records: list[dict[str, Any]] = []
    for path in sorted(_scan_root(manifest_dir).glob("*.json")):
        text = _read_text(path)
        if text is None:
            continue
        try:
            data = json.loads(text)
        except ValueError:
            logger.warning("清单 JSON 损坏，已跳过：%s", path)
            continue
        if isinstance(data, dict):
            records.append(data)
    return records


def _manifest_confidence(manifests: list[dict[str, Any]]) -> dict[str, float]:
    """把历史真实数值置信度映射到笔记路径；mock 占位值不参与质量统计。"""
    exact: dict[str, float] = {}
    by_name: dict[str, list[float]] = {}
    for manifest in manifests:
        if str(manifest.get("recognition_mode") or "").lower() == "mock":
            # v0.2 的 demo 曾统一写 0.5 占位；不能把它当成真实识别置信度。
            continue
        for page in manifest.get("pages") or []:
            if not isinstance(page, dict):
                continue
            confidence = _as_float(page.get("confidence"))
            note = _as_text(page.get("note"))
            if confidence is None or not note:
                continue
            for key in _path_keys(note):
                exact.setdefault(key, confidence)
            by_name.setdefault(Path(note).name, []).append(confidence)
    for name, values in by_name.items():
        if len(values) == 1:
            exact.setdefault(f"name:{name}", values[0])
    return exact


def _note_confidence(note: dict[str, Any], mapping: dict[str, float]) -> float | None:
    if note.get("confidence") is not None:
        return note["confidence"]
    for key in (note["key"], os.path.normcase(note["path"]), f"name:{note['name']}"):
        if key in mapping:
            return mapping[key]
    return None


def _manifest_date(manifest: dict[str, Any]) -> datetime | None:
    return _parse_datetime(manifest.get("finished_at")) or _parse_datetime(manifest.get("started_at"))


def _manifest_page_count(manifests: list[dict[str, Any]], year: int, month: int) -> int:
    total = 0
    for manifest in manifests:
        stamp = _manifest_date(manifest)
        if stamp and stamp.year == year and stamp.month == month:
            total += max(0, _as_int(manifest.get("pages_ok")) or 0)
    return total


def _manifest_failures(manifests: list[dict[str, Any]], year: int, month: int) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for manifest in manifests:
        status = _as_text(manifest.get("status")).lower()
        if status not in ("partial", "failed"):
            continue
        stamp = _manifest_date(manifest)
        if not stamp or stamp.year != year or stamp.month != month:
            continue
        items.append(
            {
                "source_file": _as_text(manifest.get("source_file"), "未知来源"),
                "status": status,
                "pages_ok": max(0, _as_int(manifest.get("pages_ok")) or 0),
                "pages_failed": max(0, _as_int(manifest.get("pages_failed")) or 0),
                "finished_at": stamp.isoformat(timespec="seconds"),
                "notes": len([item for item in (manifest.get("notes") or []) if str(item).strip()]),
            }
        )
    items.sort(key=lambda item: item["finished_at"], reverse=True)
    return items[:5]


def read_recent_failure_log(path: Path, limit: int = 5) -> list[dict[str, Any]]:
    """读取 failures.jsonl 末尾若干条，按时间倒序返回。

    这是复盘页失败原因的唯一数据源：只读、容错，损坏行直接跳过，
    文件不存在或不可读时返回空列表，不影响报告渲染。
    """
    target = Path(path)
    if not target.is_file():
        return []
    tail: deque[str] = deque(maxlen=5 if not limit else max(1, int(limit)))
    try:
        with _io_path(target).open("r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if line.strip():
                    tail.append(line)
    except OSError:
        return []

    items: list[dict[str, Any]] = []
    for line in reversed(tail):
        try:
            record = json.loads(line)
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(record, dict):
            continue
        items.append(
            {
                "time": _as_text(record.get("time")),
                "source": _as_text(record.get("source"), "未知来源"),
                "page": record.get("page"),
                "stage": _as_text(record.get("stage"), "未知阶段"),
                "message": _as_text(record.get("error"), "未知错误"),
            }
        )
    items.sort(key=lambda item: item["time"], reverse=True)
    return items


# ---------------------------------------------------------------------------
# 月度报告
# ---------------------------------------------------------------------------


def build_monthly(
    vault: Path,
    month: str,
    *,
    manifest_dir: Path | None = None,
    trend_months: int = DEFAULT_TREND_MONTHS,
) -> dict[str, Any]:
    """生成某个月的复盘报告（纯只读）。

    Args:
        vault: Obsidian vault 根目录。
        month: ``YYYY-MM``。
        manifest_dir: 处理清单目录；默认取 ``vault.parent / "manifests"``。
        trend_months: 近 N 个月柱状数据，默认 6。

    Returns:
        可直接交给 :func:`render_markdown` / :func:`render_html` 的字典。
        空月份、损坏笔记、缺字段都返回零值结构。
    """
    vault = Path(vault)
    year, month_number = _parse_month(month)
    if trend_months < 1:
        trend_months = 1
    if manifest_dir is None:
        manifest_dir = vault.parent / "manifests"
    else:
        manifest_dir = Path(manifest_dir)

    notes = _collect_notes(vault)
    all_manifests = _load_manifests(manifest_dir)
    manifests = [item for item in all_manifests if _manifest_belongs_to_vault(item, vault)]
    confidence_map = _manifest_confidence(manifests)

    start = date(year, month_number, 1)
    end = date(year, month_number, calendar.monthrange(year, month_number)[1])
    month_notes: list[dict[str, Any]] = []
    day_counts: dict[int, int] = {}
    course_counts: dict[str, int] = {}
    tag_counts: dict[str, int] = {}
    confidences: list[float] = []
    confidence_unsupported = False
    review_days: set[date] = set()
    all_month_counts: dict[str, int] = {}

    for note in notes:
        created = note.get("created")
        if created is not None:
            all_month_counts[_month_key(created.year, created.month)] = (
                all_month_counts.get(_month_key(created.year, created.month), 0) + 1
            )
        if created is None or created.year != year or created.month != month_number:
            continue
        month_notes.append(note)
        day_counts[created.day] = day_counts.get(created.day, 0) + 1
        course_counts[note["course"]] = course_counts.get(note["course"], 0) + 1
        for tag in note["tags"]:
            tag_counts[tag] = tag_counts.get(tag, 0) + 1
        confidence = _note_confidence(note, confidence_map)
        if confidence is not None:
            confidences.append(confidence)
        if _is_review_note(note):
            reviewed = note.get("reviewed") or created
            if reviewed.year == year and reviewed.month == month_number:
                review_days.add(reviewed.date())

    processing_days = set(day_counts)
    for manifest in manifests:
        stamp = _manifest_date(manifest)
        if stamp and stamp.year == year and stamp.month == month_number:
            processing_days.add(stamp.date())
            confidence_unsupported = confidence_unsupported or any(
                isinstance(page, dict)
                and str(page.get("confidence") or "").strip().lower()
                == contracts.CONFIDENCE_UNSUPPORTED
                for page in (manifest.get("pages") or [])
            )

    page_count = _manifest_page_count(manifests, year, month_number)
    if page_count <= 0:
        # 没有清单（例如 demo / 旧数据）时，一篇笔记就代表一页
        page_count = len(month_notes)

    note_total = len(month_notes)
    courses = [
        {
            "name": name,
            "count": count,
            "percent": round(count * 100.0 / note_total, 1) if note_total else 0.0,
        }
        for name, count in sorted(course_counts.items(), key=lambda item: (-item[1], item[0]))
    ]
    top_tags = [
        {"tag": tag, "count": count}
        for tag, count in sorted(tag_counts.items(), key=lambda item: (-item[1], item[0]))[:5]
    ]

    trend: list[dict[str, Any]] = []
    for offset in range(-(trend_months - 1), 1):
        trend_year, trend_month = _shift_month(year, month_number, offset)
        key = _month_key(trend_year, trend_month)
        trend.append(
            {
                "month": key,
                "label": f"{trend_year}年{trend_month}月",
                "count": all_month_counts.get(key, 0),
                "selected": key == _month_key(year, month_number),
            }
        )

    days: list[dict[str, Any]] = []
    max_day = max(day_counts.values()) if day_counts else 0
    for day_number in range(1, end.day + 1):
        current = date(year, month_number, day_number)
        count = day_counts.get(day_number, 0)
        days.append(
            {
                "day": day_number,
                "date": current.isoformat(),
                "weekday": current.weekday(),
                "count": count,
                "level": _heat_level(count, max_day),
            }
        )

    return {
        "month": _month_key(year, month_number),
        "label": f"{year}年{month_number}月",
        "year": year,
        "month_number": month_number,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "vault": str(vault),
        "kpi": {
            "notes": note_total,
            "pages": page_count,
            "avg_confidence": round(sum(confidences) / len(confidences), 4) if confidences else None,
            # unsupported=当前契约明确不支持；no_data=没有可统计的历史数值。
            "confidence_status": (
                "available" if confidences else "unsupported" if confidence_unsupported else "no_data"
            ),
            "processing_days": len(processing_days),
            "review_days": len(review_days),
        },
        "courses": courses,
        "tags": top_tags,
        "calendar": {
            "days": days,
            "first_weekday": start.weekday(),
            "max_count": max_day,
        },
        "trend": trend,
        "recent_failures": _manifest_failures(manifests, year, month_number),
        "totals": {
            "notes": len(notes),
            "notes_without_date": sum(1 for note in notes if note.get("created") is None),
        },
    }


def _manifest_belongs_to_vault(manifest: dict[str, Any], vault: Path) -> bool:
    """清单只归属于其写入时的目标库；缺 vault_dir 时用笔记路径兜底。

    旧清单没有 vault_dir 但 notes 仍在当前库内时保留统计；两者都无法证明
    归属的记录不进入单库月报，避免共享 output 目录把多个库混在一起。
    """
    try:
        root = vault.resolve()
    except OSError:
        root = vault.absolute()
    recorded = str(manifest.get("vault_dir") or "").strip()
    if recorded:
        try:
            return Path(recorded).resolve() == root
        except OSError:
            return False

    notes = [str(item) for item in (manifest.get("notes") or []) if str(item).strip()]
    if not notes:
        return False
    for raw in notes:
        try:
            Path(raw).resolve().relative_to(root)
            return True
        except (OSError, ValueError):
            continue
    return False


def _is_review_note(note: dict[str, Any]) -> bool:
    if note.get("reviewed") is not None:
        return True
    lowered = [tag.lower() for tag in note.get("tags") or []]
    return any(hint in tag for tag in lowered for hint in REVIEW_TAG_HINTS)


def _heat_level(count: int, maximum: int) -> int:
    if count <= 0:
        return 0
    if maximum <= 1:
        return 2
    ratio = count / maximum
    if ratio <= 0.25:
        return 1
    if ratio <= 0.5:
        return 2
    if ratio <= 0.75:
        return 3
    return 4


# ---------------------------------------------------------------------------
# Markdown 渲染
# ---------------------------------------------------------------------------


def _fmt_confidence(value: float | None, status: str = "") -> str:
    if value is not None:
        return f"{value * 100:.1f}%"
    if status == contracts.CONFIDENCE_UNSUPPORTED:
        return "不支持"
    return "暂无数据"


def render_markdown(report: dict[str, Any]) -> str:
    """把报告渲染成可直接阅读、可粘贴进 Obsidian 的 Markdown。"""
    kpi = report.get("kpi") or {}
    lines: list[str] = [
        f"# NoteFlow 月度复盘 · {report.get('label', report.get('month', ''))}",
        "",
        f"> 生成时间：{report.get('generated_at', '')} · 数据来源：vault frontmatter + 处理清单",
        "> 本报告只读生成，不会修改、移动或删除任何笔记。",
        "",
        "## 本月 KPI",
        "",
        "| 指标 | 数值 |",
        "| --- | --- |",
        f"| 笔记数 | {kpi.get('notes', 0)} |",
        f"| 页面数 | {kpi.get('pages', 0)} |",
        f"| 平均置信度 | {_fmt_confidence(kpi.get('avg_confidence'), kpi.get('confidence_status'))} |",
        f"| 处理天数 | {kpi.get('processing_days', 0)} 天 |",
        f"| 复习天数 | {kpi.get('review_days', 0)} 天 |",
        "",
        "## 近 6 个月",
        "",
        "| 月份 | 笔记数 | 趋势 |",
        "| --- | ---: | --- |",
    ]

    trend = report.get("trend") or []
    trend_max = max((item.get("count", 0) for item in trend), default=0)
    for item in trend:
        count = int(item.get("count", 0) or 0)
        bar = "█" * max(0, round(count * 8 / trend_max)) if trend_max else ""
        mark = " ← 本月" if item.get("selected") else ""
        lines.append(f"| {item.get('month', '')} | {count} | {bar}{mark} |")

    lines.extend(["", "## 课程分布", ""])
    courses = report.get("courses") or []
    if courses:
        lines.extend(["| 课程 | 笔记数 | 占比 |", "| --- | ---: | ---: |"])
        for item in courses:
            lines.append(f"| {item.get('name', '未分类')} | {item.get('count', 0)} | {item.get('percent', 0)}% |")
    else:
        lines.append("本月暂无课程数据。")

    lines.extend(["", "## 日历热力", ""])
    lines.extend(_render_markdown_calendar(report.get("calendar") or {}))

    lines.extend(["", "## Top 5 标签", ""])
    tags = report.get("tags") or []
    if tags:
        for index, item in enumerate(tags, start=1):
            lines.append(f"{index}. #{item.get('tag', '')} · {item.get('count', 0)} 篇")
    else:
        lines.append("本月暂无标签数据。")

    lines.extend(["", "## 最近失败", ""])
    failures = report.get("recent_failures") or []
    if failures:
        for item in failures:
            lines.append(
                f"- {item.get('finished_at', '')} · {item.get('source_file', '未知来源')} · "
                f"{status_label(item.get('status', ''), item.get('pages_ok'))} · "
                f"{item.get('pages_failed', 0)} 页未完成"
            )
    else:
        lines.append("本月没有失败记录。")

    lines.append("")
    return "\n".join(lines)


def _render_markdown_calendar(calendar_data: dict[str, Any]) -> list[str]:
    days = calendar_data.get("days") or []
    if not days:
        return ["本月暂无日历数据。"]
    first_weekday = int(calendar_data.get("first_weekday", 0) or 0)
    cells: list[str] = [""] * first_weekday
    for item in days:
        count = int(item.get("count", 0) or 0)
        day = int(item.get("day", 0) or 0)
        cells.append(f"{day}({count})" if count else str(day))
    while len(cells) % 7:
        cells.append("")
    lines = ["| 一 | 二 | 三 | 四 | 五 | 六 | 日 |", "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for index in range(0, len(cells), 7):
        lines.append("| " + " | ".join(cells[index : index + 7]) + " |")
    return lines


def status_label(status: str, pages_ok: int | None = None) -> str:
    """清单状态转中文；partial 但一页都没成功时按「失败」展示。"""
    normalized = (status or "").lower()
    if normalized == "partial" and pages_ok is not None and (_as_int(pages_ok) or 0) <= 0:
        return "失败"
    return {"partial": "部分完成", "failed": "失败"}.get(normalized, normalized or "未知")


# ---------------------------------------------------------------------------
# HTML 渲染（打印 / PDF 走浏览器）
# ---------------------------------------------------------------------------


def render_html(report: dict[str, Any]) -> str:
    """生成自包含 HTML；带 @media print，浏览器打印即可保存为 PDF。"""
    title = html.escape(f"NoteFlow 月度复盘 · {report.get('label', report.get('month', ''))}")
    kpi = report.get("kpi") or {}

    kpi_cards = [
        ("笔记数", kpi.get("notes", 0), "本月归档的笔记"),
        ("页面数", kpi.get("pages", 0), "本月处理的页面总数"),
        (
            "平均置信度",
            _fmt_confidence(kpi.get("avg_confidence"), kpi.get("confidence_status")),
            "仅统计历史真实数值；当前识别契约不提供置信度",
        ),
        ("处理天数", f"{kpi.get('processing_days', 0)} 天", f"复习 {kpi.get('review_days', 0)} 天"),
    ]
    kpi_html = "".join(
        f'<div class="kpi"><div class="kpi-value">{html.escape(str(value))}</div>'
        f'<div class="kpi-label">{html.escape(label)}</div>'
        f'<div class="kpi-sub">{html.escape(sub)}</div></div>'
        for label, value, sub in kpi_cards
    )

    trend = report.get("trend") or []
    trend_max = max((int(item.get("count", 0) or 0) for item in trend), default=0)
    trend_bars = []
    for item in trend:
        count = int(item.get("count", 0) or 0)
        height = 0 if trend_max <= 0 else max(3, round(count * 100 / trend_max))
        selected = " selected" if item.get("selected") else ""
        trend_bars.append(
            f'<div class="bar-col{selected}" title="{html.escape(item.get("label", ""))}：{count} 篇">'
            f'<div class="bar-count">{count}</div>'
            f'<div class="bar" style="height:{height}%"></div>'
            f'<div class="bar-label">{html.escape(str(item.get("month", ""))[5:])}</div></div>'
        )

    course_rows = []
    courses = report.get("courses") or []
    for item in courses:
        percent = float(item.get("percent", 0) or 0)
        course_rows.append(
            f'<div class="course-row"><div class="course-name">{html.escape(item.get("name", "未分类"))}</div>'
            f'<div class="course-track"><div class="course-fill" style="width:{max(2, percent):.1f}%"></div></div>'
            f'<div class="course-count">{item.get("count", 0)}</div></div>'
        )
    if not course_rows:
        course_rows.append('<p class="empty">本月暂无课程数据。</p>')

    calendar_html = _render_html_calendar(report.get("calendar") or {})

    tag_rows = "".join(
        f'<li><span>#{html.escape(item.get("tag", ""))}</span><b>{item.get("count", 0)}</b></li>'
        for item in (report.get("tags") or [])
    ) or '<p class="empty">本月暂无标签数据。</p>'

    failure_rows = "".join(
        f'<li><span>{html.escape(item.get("finished_at", ""))} · {html.escape(item.get("source_file", "未知来源"))}</span>'
        f'<b>{html.escape(status_label(item.get("status", ""), item.get("pages_ok")))} · {item.get("pages_failed", 0)} 页未完成</b></li>'
        for item in (report.get("recent_failures") or [])
    ) or '<p class="empty">本月没有失败记录。</p>'

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  :root {{
    --bg:#F6F3EE; --card:#FFFDF8; --border:#E6E1D5; --ink:#1B2333; --ink-soft:#465064;
    --muted:#8A8172; --accent:#2F6BFF; --accent-soft:#EAF0FF; --success:#1F7A52;
    --warn:#9A5B00; --danger:#B3261E; --danger-soft:#FBEAE7;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink);
    font-family:"Microsoft YaHei UI","PingFang SC","Helvetica Neue",Arial,sans-serif; font-size:14px; line-height:1.6; }}
  .page {{ max-width:1080px; margin:0 auto; padding:28px 22px 40px; }}
  .hero {{ display:flex; align-items:flex-start; justify-content:space-between; gap:16px; margin-bottom:18px; }}
  .eyebrow {{ margin:0; color:var(--accent); font-size:12px; letter-spacing:.08em; font-weight:700; }}
  h1 {{ margin:2px 0 4px; font-family:Georgia,"Times New Roman",serif; font-size:30px; line-height:1.25; }}
  .meta {{ margin:0; color:var(--muted); font-size:12px; }}
  .btn {{ border:0; border-radius:9px; background:var(--accent); color:#fff; padding:9px 15px;
    font-size:13px; font-weight:700; cursor:pointer; white-space:nowrap; }}
  .btn:hover {{ background:#1F55E0; }}
  .kpis {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin-bottom:14px; }}
  .kpi {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:14px 16px; }}
  .kpi-value {{ font-family:Consolas,monospace; font-size:25px; font-weight:700; letter-spacing:-.02em; }}
  .kpi-label {{ margin-top:2px; font-weight:700; font-size:12px; }}
  .kpi-sub {{ margin-top:2px; color:var(--muted); font-size:11px; }}
  .grid {{ display:grid; grid-template-columns:1.15fr .85fr; gap:12px; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:16px 18px; margin-bottom:12px; }}
  h2 {{ margin:0 0 12px; font-size:14px; }}
  .chart {{ display:flex; align-items:flex-end; gap:8px; height:150px; padding-top:8px; }}
  .bar-col {{ flex:1; height:100%; display:flex; flex-direction:column; align-items:center; justify-content:flex-end; gap:4px; }}
  .bar-count {{ font-family:Consolas,monospace; font-size:11px; color:var(--ink-soft); }}
  .bar {{ width:70%; min-height:2px; background:var(--accent-soft); border-radius:5px 5px 0 0; }}
  .bar-col.selected .bar {{ background:var(--accent); }}
  .bar-label {{ color:var(--muted); font-size:10px; white-space:nowrap; }}
  .course-row {{ display:flex; align-items:center; gap:8px; margin:7px 0; }}
  .course-name {{ width:88px; flex:0 0 88px; font-size:12px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }}
  .course-track {{ flex:1; height:8px; background:#F1ECE2; border-radius:99px; overflow:hidden; }}
  .course-fill {{ height:100%; background:var(--accent); border-radius:99px; }}
  .course-count {{ width:30px; text-align:right; font-family:Consolas,monospace; font-size:11px; color:var(--ink-soft); }}
  .calendar {{ display:grid; grid-template-columns:repeat(7,1fr); gap:5px; }}
  .weekday {{ color:var(--muted); font-size:10px; text-align:center; padding-bottom:2px; }}
  .day {{ min-height:34px; border-radius:6px; background:#F1ECE2; display:flex; flex-direction:column;
    align-items:center; justify-content:center; gap:0; font-family:Consolas,monospace; font-size:11px; color:var(--ink-soft); }}
  .day.empty {{ background:transparent; }}
  .day-num {{ font-size:10px; opacity:.72; line-height:1.1; }}
  .day-count {{ font-size:11px; font-weight:700; line-height:1.15; }}
  .heat-0 {{ background:#F1ECE2; }}
  .heat-1 {{ background:#DCE7FF; }}
  .heat-2 {{ background:#C7D8FF; }}
  .heat-3 {{ background:#9DBBFF; color:#10224F; }}
  .heat-4 {{ background:var(--accent); color:#fff; }}
  .legend {{ margin-top:8px; color:var(--muted); font-size:11px; display:flex; gap:6px; align-items:center; }}
  .legend i {{ width:12px; height:12px; border-radius:3px; display:inline-block; }}
  ul {{ list-style:none; margin:0; padding:0; }}
  li {{ display:flex; justify-content:space-between; gap:10px; padding:7px 0; border-bottom:1px dashed var(--border); font-size:12px; }}
  li:last-child {{ border-bottom:0; }}
  li span {{ color:var(--ink-soft); overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }}
  li b {{ color:var(--ink); white-space:nowrap; }}
  .empty {{ color:var(--muted); font-size:12px; margin:4px 0; }}
  .footnote {{ color:var(--muted); font-size:11px; margin-top:6px; }}
  @media (max-width:760px) {{
    .kpis {{ grid-template-columns:repeat(2,1fr); }}
    .grid {{ grid-template-columns:1fr; }}
    .hero {{ flex-direction:column; }}
  }}
  @media print {{
    @page {{ size:A4; margin:13mm; }}
    body {{ background:#fff; font-size:11.5px; }}
    .page {{ max-width:none; padding:0; }}
    .no-print {{ display:none !important; }}
    .card,.kpi {{ break-inside:avoid; box-shadow:none; }}
    .bar-col.selected .bar {{ background:#444; }}
    .heat-4 {{ background:#555 !important; }}
  }}
</style>
</head>
<body>
<div class="page">
  <header class="hero">
    <div>
      <p class="eyebrow">NoteFlow · 月度复盘</p>
      <h1>{html.escape(report.get('label', report.get('month', '')))}</h1>
      <p class="meta">生成时间 {html.escape(report.get('generated_at', ''))} · 数据来源 vault frontmatter + 处理清单 · 只读生成</p>
    </div>
    <button class="btn no-print" onclick="window.print()">打印 / 保存为 PDF</button>
  </header>

  <section class="kpis">{kpi_html}</section>

  <section class="grid">
    <div class="card">
      <h2>近 6 个月</h2>
      <div class="chart">{''.join(trend_bars)}</div>
    </div>
    <div class="card">
      <h2>课程分布</h2>
      {''.join(course_rows)}
    </div>
  </section>

  <section class="card">
    <h2>日历热力</h2>
    {calendar_html}
  </section>

  <section class="grid">
    <div class="card">
      <h2>Top 5 标签</h2>
      <ul>{tag_rows}</ul>
    </div>
    <div class="card">
      <h2>最近失败</h2>
      <ul>{failure_rows}</ul>
    </div>
  </section>

  <p class="footnote">本报告由 NoteFlow 只读生成：没有写入、移动或删除任何笔记；未新建数据库。</p>
</div>
</body>
</html>
"""


def _render_html_calendar(calendar_data: dict[str, Any]) -> str:
    days = calendar_data.get("days") or []
    first_weekday = int(calendar_data.get("first_weekday", 0) or 0)
    cells = ['<div class="day empty"></div>' for _ in range(first_weekday)]
    for item in days:
        count = int(item.get("count", 0) or 0)
        level = int(item.get("level", 0) or 0)
        day = int(item.get("day", 0) or 0)
        text = f'<span class="day-num">{day}</span>'
        if count:
            text += f'<span class="day-count">{count}</span>'
        cells.append(
            f'<div class="day heat-{level}" title="{html.escape(str(item.get("date", "")))}：{count} 篇">{text}</div>'
        )
    while len(cells) % 7:
        cells.append('<div class="day empty"></div>')
    weekdays = "".join(f'<div class="weekday">{name}</div>' for name in ("一", "二", "三", "四", "五", "六", "日"))
    legend = (
        '<div class="legend">少 '
        '<i class="heat-0"></i><i class="heat-1"></i><i class="heat-2"></i><i class="heat-3"></i>'
        '<i class="heat-4"></i> 多</div>'
    )
    return f'<div class="calendar">{weekdays}{"".join(cells)}</div>{legend}'


# ---------------------------------------------------------------------------
# 导出与 CLI
# ---------------------------------------------------------------------------


def write_markdown(report: dict[str, Any], target: Path) -> Path:
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_markdown(report), encoding="utf-8")
    return target


def write_html(report: dict[str, Any], target: Path) -> Path:
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_html(report), encoding="utf-8")
    return target


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="NoteFlow 月度复盘（只读 vault + 处理清单）")
    parser.add_argument("--vault", type=Path, required=True, help="Obsidian vault 根目录")
    parser.add_argument("--month", required=True, help="月份，格式 YYYY-MM，例如 2026-12")
    parser.add_argument("--manifest-dir", type=Path, default=None, help="处理清单目录（默认 vault 同级的 manifests）")
    parser.add_argument("--markdown", type=Path, default=None, help="导出 Markdown 到指定文件")
    parser.add_argument("--html", type=Path, default=None, help="导出打印用 HTML 到指定文件")
    parser.add_argument("--json", action="store_true", help="把报告结构打印为 JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    vault = Path(args.vault)
    try:
        report = build_monthly(vault, args.month, manifest_dir=args.manifest_dir)
    except ValueError as exc:
        print(f"参数错误：{exc}", file=sys.stderr)
        return 2

    if not _io_path(vault).is_dir():
        print(f"vault 不存在或不是目录：{vault}", file=sys.stderr)
        return 2

    # 复盘硬约束：导出文件不能落进 vault，避免任何写入用户笔记库的机会
    vault_resolved = vault.resolve()
    for target in (args.markdown, args.html):
        if target is not None and target.resolve().is_relative_to(vault_resolved):
            print(f"拒绝写入 vault：{target}（复盘只读，请换到 vault 之外的路径）", file=sys.stderr)
            return 2

    wrote = False
    if args.markdown:
        print(write_markdown(report, args.markdown))
        wrote = True
    if args.html:
        print(write_html(report, args.html))
        wrote = True
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        wrote = True
    if not wrote:
        print(render_markdown(report))
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    sys.exit(main())
