"""写盘原子性：要么完整成功，要么保持原文件。

磁盘是唯一真相源，任何产出（笔记、清单、索引、总览）都必须按同一顺序落盘：

    同目录临时文件 → 写入 → fsync → os.replace → fsync 目录

这样 `ulimit -f`、磁盘写满、进程被杀等异常只会留下一个临时文件，
不会把已有笔记截断成半篇；异常路径必须负责清理临时文件。

`WriteGate` 在此之上再叠一层 generation 判断：切库或重跑后，
旧 worker 的写入一律放弃，避免旧任务把新库覆盖回旧内容。
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import tempfile
import threading
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

TEMP_SUFFIX = ".tmp"
CHUNK_SIZE = 1 << 20


def _fsync_dir(path: Path) -> None:
    """把目录项刷到盘，保证 replace 之后新文件名在断电后仍可见。

    Windows 不允许对目录句柄 fsync，NTFS 上 os.replace 本身已是原子替换，
    这里直接跳过；其他平台失败只降级（文件内容已经完整，不影响正确性）。
    """
    if os.name == "nt":
        return
    try:
        fd = os.open(str(path), os.O_RDONLY)
    except OSError as exc:
        logger.debug("打开目录用于 fsync 失败（降级跳过）: %s", exc)
        return
    try:
        os.fsync(fd)
    except OSError as exc:
        logger.debug("目录 fsync 失败（降级跳过）: %s", exc)
    finally:
        os.close(fd)


def _discard_temp(temp: Path) -> None:
    try:
        temp.unlink()
    except FileNotFoundError:
        pass
    except OSError as exc:  # 清理失败只留痕，原始异常继续向上抛
        logger.warning("清理临时文件失败 %s: %s", temp, exc)


def atomic_write_text(
    path: Path,
    text: str,
    *,
    encoding: str = "utf-8",
    errors: str = "strict",
    newline: str | None = "",
) -> Path:
    """原子写文本：成功返回目标路径；任何异常都保证原文件不变、临时文件被清理。"""
    target = Path(path)
    parent = target.parent
    parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=TEMP_SUFFIX, dir=str(parent))
    temp = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding=encoding, errors=errors, newline=newline) as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, target)
    except BaseException:  # 含 KeyboardInterrupt：中断也不能留下半截文件
        try:
            os.close(fd)  # fdopen 之前失败时 fd 还开着；已关闭时这里只会抛 OSError
        except OSError:
            pass
        _discard_temp(temp)
        raise
    _fsync_dir(parent)
    return target


def atomic_write_json(
    path: Path,
    payload: Any,
    *,
    indent: int = 2,
    ensure_ascii: bool = False,
    encoding: str = "utf-8",
) -> Path:
    """原子写 JSON：序列化失败不会碰原文件，适合清单 / 状态文件。"""
    text = json.dumps(payload, ensure_ascii=ensure_ascii, indent=indent) + "\n"
    return atomic_write_text(path, text, encoding=encoding)


def sha256_file(path: Path, *, chunk_size: int = CHUNK_SIZE) -> str:
    """计算文件内容摘要；读不到文件时抛 OSError，由调用方决定降级方式。"""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


class WriteGate:
    """写入闸门：generation 变化后，旧 worker 的写入被丢弃而不是覆盖新内容。

    线程安全；generation 只增不减，比较用快照相等（不做大小判断），
    因为旧 worker 可能持有比当前更小或相等的快照。
    """

    def __init__(self, generation: int = 0) -> None:
        self._lock = threading.Lock()
        self._generation = int(generation)

    @property
    def generation(self) -> int:
        with self._lock:
            return self._generation

    def bump(self) -> int:
        """切库 / 重跑时调用，返回新 generation。"""
        with self._lock:
            self._generation += 1
            return self._generation

    def is_current(self, generation: int) -> bool:
        with self._lock:
            return int(generation) == self._generation

    def write_text(
        self,
        path: Path,
        text: str,
        *,
        generation: int | None = None,
        encoding: str = "utf-8",
    ) -> bool:
        """写文本；generation 过期时返回 False 且不落盘。"""
        if generation is not None and not self.is_current(generation):
            self._log_stale(path, generation)
            return False
        atomic_write_text(path, text, encoding=encoding)
        return True

    def write_json(
        self,
        path: Path,
        payload: Any,
        *,
        generation: int | None = None,
    ) -> bool:
        """写 JSON；generation 过期时返回 False 且不落盘。"""
        if generation is not None and not self.is_current(generation):
            self._log_stale(path, generation)
            return False
        atomic_write_json(path, payload)
        return True

    def _log_stale(self, path: Path, generation: int) -> None:
        logger.info(
            "generation 已变化（旧 %s / 当前 %s），放弃写入 %s",
            generation,
            self.generation,
            Path(path),
        )
