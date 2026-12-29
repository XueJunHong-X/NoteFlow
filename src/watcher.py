"""watchdog 文件夹监听：发现新图片后交给处理函数，串行执行避免并发调用模型。

特性：
- 只关心配置里的图片扩展名
- 文件写入完成（大小稳定）后才处理，避免读到半张图
- 已处理记录持久化到 output/.noteflow_state.json，重启后不重复处理
"""

from __future__ import annotations

import json
import logging
import queue
import threading
import time
from pathlib import Path
from typing import Callable

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from config import Settings
from src import manifest

logger = logging.getLogger(__name__)

STABLE_INTERVALS = (0.1, 0.2, 0.4, 0.8)  # 秒，检查文件大小是否稳定的轮询间隔（自适应退避）
STABLE_MIN_WINDOW = 0.3  # 秒，至少观察这么久才认定写完，避免抄写中途的短暂停顿误判
STABLE_TIMEOUT = 30.0  # 秒，等待新文件写完的最长时间
STATE_FLUSH_INTERVAL = 2.0  # 秒，处理记录合并写盘的最小间隔


class ProcessedRegistry:
    """记录已处理文件（绝对路径 + 修改时间），进程重启后不重复处理。"""

    def __init__(self, state_file: Path) -> None:
        self._state_file = Path(state_file)
        self._items: dict[str, int] = self._load()
        self._last_flush = 0.0
        self._dirty = False

    def _load(self) -> dict[str, int]:
        try:
            data = json.loads(self._state_file.read_text(encoding="utf-8"))
            return {str(key): int(value) for key, value in data.items()} if isinstance(data, dict) else {}
        except (OSError, ValueError, TypeError):
            return {}

    @staticmethod
    def _key(path: Path) -> str:
        return str(path.resolve())

    def is_processed(self, path: Path) -> bool:
        try:
            return self._items.get(self._key(path)) == path.stat().st_mtime_ns
        except OSError:
            return False

    def mark(self, path: Path) -> None:
        try:
            self._items[self._key(path)] = path.stat().st_mtime_ns
        except OSError:
            return
        self._dirty = True
        # 文件洪峰时每处理一个就整表重写会放大成 O(n²) 写盘，合并成每 2 秒一次
        if time.time() - self._last_flush >= STATE_FLUSH_INTERVAL:
            self.flush()

    def flush(self) -> None:
        if not self._dirty:
            return
        try:
            self._state_file.parent.mkdir(parents=True, exist_ok=True)
            self._state_file.write_text(json.dumps(self._items, ensure_ascii=False), encoding="utf-8")
            self._dirty = False
            self._last_flush = time.time()
        except OSError as exc:
            logger.warning("写入处理记录失败: %s", exc)


class RetryRegistry:
    """按“路径 + mtime”记录未完成尝试次数；文件变化后自动重新计数。"""

    def __init__(self, state_file: Path) -> None:
        self._state_file = Path(state_file)
        self._items: dict[str, dict[str, int]] = self._load()

    def _load(self) -> dict[str, dict[str, int]]:
        try:
            data = json.loads(self._state_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        result: dict[str, dict[str, int]] = {}
        for key, value in data.items():
            if not isinstance(value, dict):
                continue
            try:
                result[str(key)] = {
                    "mtime_ns": int(value.get("mtime_ns")),
                    "attempts": max(0, int(value.get("attempts", 0))),
                }
            except (TypeError, ValueError):
                continue
        return result

    @staticmethod
    def _key(path: Path) -> str:
        return str(path.resolve())

    def attempts(self, path: Path) -> int:
        """返回当前文件版本已尝试次数；mtime 改变视为新文件版本。"""
        try:
            mtime_ns = path.stat().st_mtime_ns
        except OSError:
            return 0
        item = self._items.get(self._key(path))
        if not item or item.get("mtime_ns") != mtime_ns:
            return 0
        return int(item.get("attempts", 0))

    def record_failure(self, path: Path) -> int:
        """累加一次失败尝试并立即持久化，重启后仍能看到已达上限。"""
        try:
            mtime_ns = path.stat().st_mtime_ns
        except OSError:
            return 0
        key = self._key(path)
        attempts = self.attempts(path) + 1
        self._items[key] = {"mtime_ns": mtime_ns, "attempts": attempts}
        self._save()
        return attempts

    def clear(self, path: Path) -> None:
        """完整成功或文件已不存在时清除失败计数。"""
        if self._items.pop(self._key(path), None) is not None:
            self._save()

    def _save(self) -> None:
        try:
            self._state_file.parent.mkdir(parents=True, exist_ok=True)
            temporary = self._state_file.with_suffix(self._state_file.suffix + ".tmp")
            temporary.write_text(json.dumps(self._items, ensure_ascii=False), encoding="utf-8")
            temporary.replace(self._state_file)
        except OSError as exc:
            # 状态落盘失败只留痕；内存计数仍可阻止本进程无限重试。
            logger.warning("写入监听重试记录失败: %s", exc)


class _ImageEventHandler(FileSystemEventHandler):
    """把新建/移入的图片转交给监听器。"""

    def __init__(self, submit: Callable[[Path], None], extensions: tuple[str, ...]) -> None:
        self._submit = submit
        self._extensions = extensions

    def on_created(self, event: FileSystemEvent) -> None:
        self._handle(event.src_path, event.is_directory)

    def on_modified(self, event: FileSystemEvent) -> None:
        # 覆盖「已存在文件被改写」的情况；未改动的文件会被 mtime 记录挡掉，不会重复识别
        self._handle(event.src_path, event.is_directory)

    def on_moved(self, event: FileSystemEvent) -> None:
        self._handle(getattr(event, "dest_path", event.src_path), event.is_directory)

    def _handle(self, raw_path: str, is_directory: bool) -> None:
        if is_directory:
            return
        path = Path(raw_path)
        if path.suffix.lower() not in self._extensions:
            return
        self._submit(path)


def _wait_until_stable(path: Path) -> bool:
    """等待文件写入完成：连续两次大小一致且非空即认为稳定。

    采用 0.1→0.8s 的退避轮询：已经写完的文件约 0.3s 即可开始处理，
    比固定 0.8s 快 2-3 倍；仍在增长的大文件会自动退到 0.8s，避免频繁 stat。
    """
    deadline = time.time() + STABLE_TIMEOUT
    started = time.time()
    last_size = -1
    attempt = 0
    while time.time() < deadline:
        try:
            size = path.stat().st_size
        except OSError:
            return False  # 文件被删除或移动
        if size > 0 and size == last_size and time.time() - started >= STABLE_MIN_WINDOW:
            return True
        last_size = size
        time.sleep(STABLE_INTERVALS[min(attempt, len(STABLE_INTERVALS) - 1)])
        attempt += 1

    logger.warning("等待文件稳定超时，跳过: %s", path.name)
    return False


class FolderWatcher:
    """监听目录并串行处理新图片。"""

    def __init__(
        self,
        settings: Settings,
        processor: Callable[[Path], None],
        *,
        recognition_mode: str = "real",
    ) -> None:
        self._settings = settings
        self._processor = processor
        self._recognition_mode = recognition_mode
        self._queue: queue.Queue[Path] = queue.Queue()
        self._pending: set[Path] = set()
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._registry = ProcessedRegistry(settings.state_file)
        self._retry_registry = RetryRegistry(settings.output_dir / ".noteflow_watch_retries.json")
        self._retry_max_attempts = max(1, int(getattr(settings, "watch_retry_max_attempts", 3)))
        self.on_retry_exhausted: Callable[[Path, int], None] | None = None
        self._exhausted_notified: dict[str, int] = {}
        self._handler = _ImageEventHandler(self.submit, settings.supported_extensions)
        self._observer = Observer()
        self._worker = threading.Thread(target=self._work, name="noteflow-worker", daemon=True)

    def submit(self, path: Path) -> None:
        """入口：去重后放入处理队列。

        先按 mtime 记录挡掉重复事件，再按处理清单的 source_sha256 + done 挡掉
        「同一份内容已经完整处理过」的文件（保留旧 source_id 路径指纹逻辑）。
        """
        try:
            path = path.resolve()
        except OSError:
            return

        with self._lock:
            if path in self._pending:
                return
            if self._registry.is_processed(path):
                logger.debug("已处理过，跳过: %s", path.name)
                return
            self._pending.add(path)

        skip, reason = manifest.completion_status(
            self._settings.output_dir,
            path,
            vault_dir=self._settings.vault_dir,
            recognition_mode=self._recognition_mode,
        )
        if skip:
            with self._lock:
                self._pending.discard(path)
            logger.debug("处理清单显示内容未变且已完成，跳过: %s", path.name)
            self._retry_registry.clear(path)
            self._registry.mark(path)  # 记下 mtime，下次连摘要都不用算
            return
        if reason != "missing_manifest":
            logger.info("完成记录不足以跳过（%s），等待重新处理: %s", reason, path.name)

        attempts = self._retry_registry.attempts(path)
        if attempts >= self._retry_max_attempts:
            with self._lock:
                self._pending.discard(path)
            logger.warning(
                "同一文件版本已自动尝试 %d/%d 次，停止重试；修改文件或手动重试后可再次处理: %s",
                attempts,
                self._retry_max_attempts,
                path.name,
            )
            callback = self.on_retry_exhausted
            notify_key = str(path)
            if callback is not None and self._exhausted_notified.get(notify_key) != attempts:
                self._exhausted_notified[notify_key] = attempts
                try:
                    callback(path, attempts)
                except Exception as exc:  # 通知失败不能影响监听主循环
                    logger.warning("发送监听重试上限通知失败: %s", exc)
            return

        self._queue.put(path)

    def process_existing_files(self) -> int:
        """把监听目录里已有的受支持文件加入队列，返回加入数量。"""
        count = 0
        for path in sorted(self._settings.watch_dir.iterdir()):
            if path.is_file() and path.suffix.lower() in self._settings.supported_extensions:
                self.submit(path)
                count += 1
        return count

    def _work(self) -> None:
        while not self._stop_event.is_set():
            try:
                path = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue

            try:
                if _wait_until_stable(path):
                    self._processor(path)
                    complete, reason = manifest.completion_status(
                        self._settings.output_dir,
                        path,
                        vault_dir=self._settings.vault_dir,
                        recognition_mode=self._recognition_mode,
                    )
                    if complete:
                        self._retry_registry.clear(path)
                        self._registry.mark(path)
                    else:
                        attempts = self._retry_registry.record_failure(path)
                        logger.warning(
                            "本次未完整完成（%s），不标记已处理；自动尝试 %d/%d: %s",
                            reason,
                            attempts,
                            self._retry_max_attempts,
                            path.name,
                        )
            except Exception as exc:  # 单张图片失败不影响后续处理
                attempts = self._retry_registry.record_failure(path)
                logger.error(
                    "处理失败 %s: %s（自动尝试 %d/%d）",
                    path.name,
                    exc,
                    attempts,
                    self._retry_max_attempts,
                )
            finally:
                with self._lock:
                    self._pending.discard(path)
                self._queue.task_done()

    def start(self) -> None:
        self._settings.ensure_dirs()
        self._worker.start()
        self._observer.schedule(self._handler, str(self._settings.watch_dir), recursive=False)
        self._observer.start()
        logger.info("开始监听 %s", self._settings.watch_dir)

    def run_forever(self) -> None:
        self.start()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("收到中断，正在停止监听")
        finally:
            self.stop()

    def stop(self) -> None:
        self._stop_event.set()
        if self._observer.is_alive():
            self._observer.stop()
            self._observer.join(timeout=5)
        if self._worker.is_alive():
            self._worker.join(timeout=5)
        self._registry.flush()
