"""处理清单：记录一次来源文件处理是否完整、产出了哪些 vault 笔记。

清理本地缓存不能只看 vault 里“有没有同名 md”，必须知道：
- 这份来源文件是否真的处理完了；
- 是真实识别还是 mock / dry-run；
- 每一页对应的笔记路径与内容摘要（schema 2）。

清单只写 output 目录，不写 vault，避免污染 Obsidian 同步。
schema 1 数据读取时自动迁移到 schema 2 并原子重写，不阻断旧数据读取。
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from src import contracts, storage

logger = logging.getLogger(__name__)

SCHEMA = contracts.SCHEMA_V2
LEGACY_SCHEMA = contracts.LEGACY_SCHEMA_V1


def _version_candidates() -> list[Path]:
    """版本文件位置：开发态读仓库根 VERSION，打包后读包内 VERSION.txt。"""
    candidates = [Path(__file__).resolve().parent.parent / "VERSION"]
    try:
        exe_dir = Path(sys.executable).resolve().parent
        candidates.extend([exe_dir / "VERSION.txt", exe_dir / "VERSION"])
    except OSError:
        pass
    return candidates


def app_version() -> str:
    """读当前应用版本；VERSION 是唯一源，读不到时返回 0.0.0 而不是编造。"""
    for candidate in _version_candidates():
        try:
            text = candidate.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        version = text.lstrip("vV").strip()
        if version:
            return version
    return "0.0.0"


APP_VERSION = app_version()


def _norm_path(path: Path) -> str:
    """Windows 大小写不敏感；统一用绝对路径参与指纹。"""
    try:
        resolved = Path(path).resolve()
    except OSError:
        resolved = Path(path).absolute()
    return os.path.normcase(str(resolved))


def source_id_for(path: Path) -> str:
    """来源指纹：路径 + 大小 + mtime_ns。

    只用于本地匹配，不写进 vault，避免笔记外发时泄露本机绝对路径。
    """
    stat = storage._extended_path(Path(path)).stat()
    raw = f"{_norm_path(Path(path))}|{stat.st_size}|{stat.st_mtime_ns}".encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:16]


def manifest_dir(output_dir: Path) -> Path:
    return Path(output_dir) / "manifests"


def manifest_path(output_dir: Path, source_id: str) -> Path:
    return manifest_dir(output_dir) / f"{source_id}.json"


def write_manifest(
    output_dir: Path,
    source: Path,
    *,
    source_id: str,
    source_type: str,
    recognition_mode: str,
    pages_total: int,
    pages_ok: int,
    pages_failed: int,
    status: str,
    started_at: str,
    vault_dir: str,
    notes: list[str],
    source_sha256: str = "",
    pages: list[contracts.PageRecord] | list[dict[str, Any]] | None = None,
    model: str = "",
) -> Path | None:
    """原子写清单；失败只记日志，不影响主处理流程。"""
    try:
        stat = storage._extended_path(Path(source)).stat()
        page_items = [
            item if isinstance(item, contracts.PageRecord) else contracts.PageRecord.from_dict(item)
            for item in (pages or [])
        ]
        if not page_items and notes:
            # 调用方没传页级结果时，用笔记列表补齐，保证 pages[] 始终可用
            page_items = [
                contracts.PageRecord(index=index, note=str(note), model=model)
                for index, note in enumerate(notes, start=1)
            ]
        payload = contracts.ManifestV2(
            schema=SCHEMA,
            source_id=source_id,
            source_file=Path(source).name,
            source_size=stat.st_size,
            source_mtime_ns=stat.st_mtime_ns,
            source_sha256=str(source_sha256 or ""),
            source_type=source_type,
            recognition_mode=recognition_mode,
            pages_total=int(pages_total),
            pages_ok=int(pages_ok),
            pages_failed=int(pages_failed),
            status=status,
            started_at=started_at,
            finished_at=datetime.now().isoformat(timespec="seconds"),
            vault_dir=str(vault_dir),
            notes=[str(Path(note)) for note in notes],
            pages=page_items,
            app_version=APP_VERSION,
        )
        target = manifest_path(Path(output_dir), source_id)
        storage.atomic_write_json(target, payload.as_dict())
        return target
    except OSError as exc:
        logger.warning("写入处理清单失败：%s", exc)
        return None


def _migrate_v1(data: dict[str, Any]) -> dict[str, Any]:
    """把 schema 1 清单升级成 schema 2：补 source_sha256 / pages[] / app_version。

    旧数据没有文件摘要，这里留空（不伪造），等下次真正处理时再补齐；
    状态 complete 统一映射成 done，其他状态原样保留。
    """
    notes = [str(item) for item in (data.get("notes") or []) if str(item).strip()]
    status = contracts.LEGACY_STATUS.get(str(data.get("status") or ""), str(data.get("status") or ""))
    pages = [
        contracts.PageRecord(index=index, note=note).as_dict()
        for index, note in enumerate(notes, start=1)
    ]
    upgraded = dict(data)
    upgraded.update(
        {
            "schema": SCHEMA,
            "status": status,
            "notes": notes,
            "pages": pages,
            "source_sha256": str(data.get("source_sha256") or ""),
            "app_version": str(data.get("app_version") or APP_VERSION),
        }
    )
    return contracts.ManifestV2.from_dict(upgraded).as_dict()


def read_manifest(output_dir: Path, source_id: str) -> dict[str, Any] | None:
    """读清单；schema 1 自动迁移并原子重写，损坏或未知 schema 返回 None。"""
    path = manifest_path(Path(output_dir), source_id)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    if data.get("source_id") != source_id:
        return None

    schema = data.get("schema")
    if schema == SCHEMA:
        return data
    if schema == LEGACY_SCHEMA:
        migrated = _migrate_v1(data)
        try:
            storage.atomic_write_json(path, migrated)
        except OSError as exc:
            # 迁移写盘失败不能阻断读取，本次按迁移后的内存结果继续
            logger.warning("旧版清单迁移后重写失败（本次仍按迁移结果读取）: %s", exc)
        return migrated

    logger.debug("未知清单 schema=%s，按缺失处理: %s", schema, path)
    return None


def _done_by_digest(output_dir: Path, digest: str) -> bool:
    """内容索引：manifest 目录里是否存在同 sha256 且 done 的记录。

    路径指纹会随复制/改名变化，但「同一份内容已经完整处理过」不应重复识别、重复计费。
    """
    if not digest:
        return False
    directory = manifest_dir(Path(output_dir))
    if not directory.is_dir():
        return False
    for path in sorted(directory.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        # 清单名必须与内部 source_id 一致；错名/损坏文件不能作为内容索引命中
        if data.get("source_id") != path.stem:
            continue
        if data.get("status") != contracts.STATUS_DONE:
            continue
        if str(data.get("source_sha256") or "") == digest:
            return True
    return False


def already_done(output_dir: Path, source: Path, *, digest: str | None = None) -> bool:
    """同一份内容且上次状态为 done 时，跳过重复处理。

    先按 source_id 路径指纹命中（兼容旧清单），再用 source_sha256 确认内容确实没变；
    路径指纹没命中时（同内容换名复制）再查一次内容索引，避免重复识别与计费。
    没有摘要的旧清单不会命中，避免把没处理完的文件误判成已完成。
    """
    try:
        source = Path(source)
        current = digest if digest is not None else storage.sha256_file(source)
        source_id = source_id_for(source)
    except OSError:
        return False

    record = read_manifest(Path(output_dir), source_id)
    if record and record.get("status") == contracts.STATUS_DONE:
        recorded = str(record.get("source_sha256") or "")
        if recorded and recorded == current:
            return True

    return _done_by_digest(Path(output_dir), current)
