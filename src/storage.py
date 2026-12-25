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
import random
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

TEMP_SUFFIX = ".tmp"
# 临时文件用固定短前缀，不继承目标文件名：目标名接近 240 字符时，
# `.{name}.` 前缀再加 mkstemp 随机段会超过 POSIX 255 字节 / Windows 255 UTF-16 上限。
TEMP_PREFIX = ".nf-"
CHUNK_SIZE = 1 << 20
# Windows MAX_PATH 为 260；留出 ".tmp" 临时名与目录分隔符余量后，超过这个长度的
# 完整路径才改用 ``\\?\`` 扩展路径落盘。
MAX_PATH_SAFE = 240


@dataclass(frozen=True)
class WriteRetryPolicy:
    """os.replace 遇到 Windows 文件占用时的有限重试策略。

    retries 是首次替换失败后的额外重试次数；base_delay/max_delay 单位为秒。
    jitter=True 时在指数退避区间内取随机值，降低多线程同时重试的碰撞。
    """

    retries: int = 5
    base_delay: float = 0.05
    max_delay: float = 0.4
    jitter: bool = True

    def __post_init__(self) -> None:
        object.__setattr__(self, "retries", max(0, int(self.retries)))
        object.__setattr__(self, "base_delay", max(0.0, float(self.base_delay)))
        object.__setattr__(self, "max_delay", max(0.0, float(self.max_delay)))

    def delay(self, retry_index: int) -> float:
        """retry_index 从 0 开始：50ms、100ms、200ms、400ms、400ms……"""
        ceiling = min(self.max_delay, self.base_delay * (2**retry_index))
        if ceiling <= 0:
            return 0.0
        return random.uniform(0.0, ceiling) if self.jitter else ceiling


_retry_policy = WriteRetryPolicy()
_retry_policy_lock = threading.Lock()


def configure_write_retries(
    *,
    retries: int | None = None,
    base_delay: float | None = None,
    max_delay: float | None = None,
    jitter: bool | None = None,
) -> WriteRetryPolicy:
    """更新进程级写盘重试策略；未传入的项沿用当前值。"""
    global _retry_policy
    with _retry_policy_lock:
        current = _retry_policy
        _retry_policy = WriteRetryPolicy(
            retries=current.retries if retries is None else retries,
            base_delay=current.base_delay if base_delay is None else base_delay,
            max_delay=current.max_delay if max_delay is None else max_delay,
            jitter=current.jitter if jitter is None else bool(jitter),
        )
        return _retry_policy


def get_write_retry_policy() -> WriteRetryPolicy:
    with _retry_policy_lock:
        return _retry_policy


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


def configure_write_retries_from_settings(settings: Any) -> WriteRetryPolicy:
    """把 Settings 中的写盘重试参数应用到进程级唯一策略。"""
    return configure_write_retries(
        retries=getattr(settings, "write_replace_retries", 5),
        base_delay=getattr(settings, "write_retry_base_delay", 0.05),
        max_delay=getattr(settings, "write_retry_max_delay", 0.4),
        jitter=getattr(settings, "write_retry_jitter", True),
    )


def _replace_with_retry(temp: Path, target: Path, policy: WriteRetryPolicy) -> None:
    """只重试替换阶段的可恢复错误；写临时文件/fsync 错误不在这里重试。

    Windows 上多个线程同时替换同一个目标时，目标会短暂处于「替换中 / 删除挂起」
    状态，`os.replace` 会抛 ERROR_ACCESS_DENIED(5) 或 ERROR_FILE_NOT_FOUND(2)。
    临时文件还在就说明这是瞬时状态，按同一套退避策略重试；临时文件不在了
    才是真的丢了输入，直接抛出。
    """
    attempts = policy.retries + 1
    for attempt in range(attempts):
        try:
            os.replace(temp, target)
            return
        except (PermissionError, FileNotFoundError) as exc:
            if isinstance(exc, FileNotFoundError) and not temp.exists():
                raise
            if attempt >= policy.retries:
                readable = _human_path(target)
                message = (
                    f"重试 {attempts} 次后仍无法替换：{readable}。"
                    "请关闭占用该文件的程序后重试；原文件未被替换，本次写入未完成。"
                    f"原始错误：{exc}"
                )
                if isinstance(exc, FileNotFoundError):
                    raise FileNotFoundError(
                        getattr(exc, "errno", None) or 2,
                        "目标文件在并发替换中反复消失，可能被其他程序或同步盘移动："
                        + message,
                        readable,
                    ) from exc
                raise PermissionError(
                    getattr(exc, "errno", None) or 13,
                    "文件可能正被 Obsidian、Markdown 编辑器或杀毒软件占用，" + message,
                    readable,
                ) from exc
            delay = policy.delay(attempt)
            logger.warning(
                "替换文件被占用，%.3f 秒后进行第 %d/%d 次重试：%s（%s）",
                delay,
                attempt + 1,
                policy.retries,
                target,
                exc,
            )
            if delay > 0:
                time.sleep(delay)


def _extended_path(path: Path) -> Path:
    """Windows 下把超长路径转成 ``\\\\?\\`` 扩展形式，绕过 260 字符 MAX_PATH 限制。

    只在路径真的超过 ``MAX_PATH_SAFE`` 时才转换：普通路径保持原样，
    调用方看到的返回值、日志与错误提示仍是最初传入的路径。
    """
    if os.name != "nt":
        return Path(path)
    text = str(path)
    if text.startswith("\\\\?\\"):
        return Path(text)
    try:
        absolute = str(Path(path).resolve())
    except OSError:
        absolute = str(Path(path).absolute())
    if len(absolute) <= MAX_PATH_SAFE:
        return Path(path)
    if absolute.startswith("\\\\"):
        return Path("\\\\?\\UNC\\" + absolute[2:])
    return Path("\\\\?\\" + absolute)


def _human_path(path: Path) -> str:
    """去掉扩展前缀，错误提示里给用户可读的普通路径。"""
    text = str(path)
    if text.startswith("\\\\?\\UNC\\"):
        return "\\\\" + text[8:]
    if text.startswith("\\\\?\\"):
        return text[4:]
    return text


def atomic_write_text(
    path: Path,
    text: str,
    *,
    encoding: str = "utf-8",
    errors: str = "strict",
    newline: str | None = "",
    retry_policy: WriteRetryPolicy | None = None,
) -> Path:
    """原子写文本：成功返回目标路径；任何异常都保证原文件不变、临时文件被清理。

    retry_policy 只控制 os.replace 的 PermissionError；默认使用进程级配置。
    """
    target = Path(path)
    io_target = _extended_path(target)
    parent = io_target.parent
    parent.mkdir(parents=True, exist_ok=True)
    policy = get_write_retry_policy() if retry_policy is None else retry_policy
    fd, temp_name = tempfile.mkstemp(prefix=TEMP_PREFIX, suffix=TEMP_SUFFIX, dir=str(parent))
    temp = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding=encoding, errors=errors, newline=newline) as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        _replace_with_retry(temp, io_target, policy)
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
    with open(_extended_path(Path(path)), "rb") as handle:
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
