"""跨层数据契约：清单与批次记录的唯一结构定义。

识别层只产出 note/meta，渲染层只写 vault，跨层传递的都是这里的结构：

    NoteRecord    一篇笔记的落盘回执
    PageRecord    一页的识别/归档结果（清单 pages[] 的元素）
    BatchRecord   一次批处理的汇总
    ManifestV2    output/manifests/<source_id>.json 的 schema 2 结构

约束：只做结构 + 序列化，不碰磁盘、不依赖 organizer / linker，
避免契约层反过来把识别层和渲染层耦在一起。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

SCHEMA_V2 = 2
LEGACY_SCHEMA_V1 = 1

STATUS_DONE = "done"
STATUS_PARTIAL = "partial"
STATUS_FAILED = "failed"
STATUS_DRY_RUN = "dry_run"

# 当前识别契约不返回可信度；新记录显式标注，不能用 null 或固定数值冒充。
CONFIDENCE_UNSUPPORTED = "unsupported"

# 旧版清单把「全部成功」写成 complete；读取时统一映射到 done
LEGACY_STATUS = {"complete": STATUS_DONE}


class NoteFlowError(Exception):
    """NoteFlow 统一异常：带阶段标签，failure_log 记录时能看出是哪一环。"""

    def __init__(self, message: str, *, stage: str = "") -> None:
        super().__init__(message)
        self.stage = stage


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_confidence(value: Any) -> float | str | None:
    """数值原样转换；unsupported 保留语义；旧 null/非法值只表示未知。"""
    if isinstance(value, str) and value.strip().lower() == CONFIDENCE_UNSUPPORTED:
        return CONFIDENCE_UNSUPPORTED
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@dataclass
class PageRecord:
    """单页结果：index 为页序，note 为该页产出笔记路径（失败时为空）。"""

    index: int
    note: str = ""
    status: str = "ok"
    confidence: float | str | None = CONFIDENCE_UNSUPPORTED
    model: str = ""
    sha256: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "index": int(self.index),
            "note": str(self.note),
            "status": str(self.status),
            "confidence": self.confidence,
            "model": str(self.model),
            "sha256": str(self.sha256),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | "PageRecord") -> "PageRecord":
        if isinstance(data, PageRecord):
            return data
        data = data or {}
        return cls(
            index=_as_int(data.get("index")),
            note=str(data.get("note") or ""),
            status=str(data.get("status") or "ok"),
            confidence=_as_confidence(data.get("confidence", CONFIDENCE_UNSUPPORTED)),
            model=str(data.get("model") or ""),
            sha256=str(data.get("sha256") or ""),
        )


@dataclass
class NoteRecord:
    """一篇笔记的落盘回执：谁产出的、写到哪、内容摘要。"""

    source_id: str
    path: str
    page: int | None = None
    status: str = "ok"
    sha256: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "source_id": str(self.source_id),
            "path": str(self.path),
            "page": self.page,
            "status": str(self.status),
            "sha256": str(self.sha256),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | "NoteRecord") -> "NoteRecord":
        if isinstance(data, NoteRecord):
            return data
        data = data or {}
        page = data.get("page")
        return cls(
            source_id=str(data.get("source_id") or ""),
            path=str(data.get("path") or ""),
            page=None if page is None else _as_int(page),
            status=str(data.get("status") or "ok"),
            sha256=str(data.get("sha256") or ""),
        )


@dataclass
class BatchRecord:
    """一次批处理的汇总；generation 用于判断这份记录是否已被新任务取代。"""

    batch_id: str
    started_at: str
    finished_at: str = ""
    files_total: int = 0
    files_ok: int = 0
    files_failed: int = 0
    pages_ok: int = 0
    pages_failed: int = 0
    skipped: int = 0
    generation: int = 0
    notes: list[NoteRecord] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "batch_id": str(self.batch_id),
            "started_at": str(self.started_at),
            "finished_at": str(self.finished_at),
            "files_total": int(self.files_total),
            "files_ok": int(self.files_ok),
            "files_failed": int(self.files_failed),
            "pages_ok": int(self.pages_ok),
            "pages_failed": int(self.pages_failed),
            "skipped": int(self.skipped),
            "generation": int(self.generation),
            "notes": [NoteRecord.from_dict(item).as_dict() for item in self.notes],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | "BatchRecord") -> "BatchRecord":
        if isinstance(data, BatchRecord):
            return data
        data = data or {}
        return cls(
            batch_id=str(data.get("batch_id") or ""),
            started_at=str(data.get("started_at") or ""),
            finished_at=str(data.get("finished_at") or ""),
            files_total=_as_int(data.get("files_total")),
            files_ok=_as_int(data.get("files_ok")),
            files_failed=_as_int(data.get("files_failed")),
            pages_ok=_as_int(data.get("pages_ok")),
            pages_failed=_as_int(data.get("pages_failed")),
            skipped=_as_int(data.get("skipped")),
            generation=_as_int(data.get("generation")),
            notes=[NoteRecord.from_dict(item) for item in (data.get("notes") or [])],
        )


@dataclass
class ManifestV2:
    """schema 2 处理清单：在 schema 1 之上补 source_sha256 / pages[] / app_version。"""

    source_id: str
    source_file: str
    source_size: int
    source_mtime_ns: int
    source_type: str
    recognition_mode: str
    status: str
    started_at: str
    finished_at: str
    vault_dir: str
    notes: list[str] = field(default_factory=list)
    pages: list[PageRecord] = field(default_factory=list)
    source_sha256: str = ""
    pages_total: int = 0
    pages_ok: int = 0
    pages_failed: int = 0
    app_version: str = ""
    schema: int = SCHEMA_V2

    @property
    def done(self) -> bool:
        return self.status == STATUS_DONE

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": int(self.schema),
            "source_id": str(self.source_id),
            "source_file": str(self.source_file),
            "source_size": int(self.source_size),
            "source_mtime_ns": int(self.source_mtime_ns),
            "source_sha256": str(self.source_sha256),
            "source_type": str(self.source_type),
            "recognition_mode": str(self.recognition_mode),
            "pages_total": int(self.pages_total),
            "pages_ok": int(self.pages_ok),
            "pages_failed": int(self.pages_failed),
            "status": str(self.status),
            "started_at": str(self.started_at),
            "finished_at": str(self.finished_at),
            "vault_dir": str(self.vault_dir),
            "notes": [str(item) for item in self.notes],
            "pages": [PageRecord.from_dict(item).as_dict() for item in self.pages],
            "app_version": str(self.app_version),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | "ManifestV2") -> "ManifestV2":
        if isinstance(data, ManifestV2):
            return data
        data = data or {}
        return cls(
            schema=_as_int(data.get("schema"), SCHEMA_V2) or SCHEMA_V2,
            source_id=str(data.get("source_id") or ""),
            source_file=str(data.get("source_file") or ""),
            source_size=_as_int(data.get("source_size")),
            source_mtime_ns=_as_int(data.get("source_mtime_ns")),
            source_sha256=str(data.get("source_sha256") or ""),
            source_type=str(data.get("source_type") or ""),
            recognition_mode=str(data.get("recognition_mode") or ""),
            pages_total=_as_int(data.get("pages_total")),
            pages_ok=_as_int(data.get("pages_ok")),
            pages_failed=_as_int(data.get("pages_failed")),
            status=str(data.get("status") or ""),
            started_at=str(data.get("started_at") or ""),
            finished_at=str(data.get("finished_at") or ""),
            vault_dir=str(data.get("vault_dir") or ""),
            notes=[str(item) for item in (data.get("notes") or []) if str(item).strip()],
            pages=[PageRecord.from_dict(item) for item in (data.get("pages") or [])],
            app_version=str(data.get("app_version") or ""),
        )
