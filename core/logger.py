from __future__ import annotations

from datetime import datetime
import queue


class Logger:
    """
    Abstraction for logging so higher-level code does not
    depend on concrete output destinations.
    """

    def log(self, message: str) -> None:  # pragma: no cover - interface
        raise NotImplementedError


class QueueLogger(Logger):
    """
    Logger implementation that pushes timestamped log messages
    into a thread-safe queue, which the GUI can display.
    """

    def __init__(self, log_queue: "queue.Queue[str]") -> None:
        self._log_queue = log_queue

    def log(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        self._log_queue.put(f"[{timestamp}] {message}")


