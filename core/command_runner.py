from __future__ import annotations

import threading
import subprocess
from typing import Callable, Optional

from .logger import Logger


class CommandRunner:
    """
    Runs shell commands in a background thread and reports output
    and status through a Logger, independent of any GUI concerns.
    """

    def __init__(
        self,
        logger: Logger,
        on_start: Optional[Callable[[], None]] = None,
        on_complete: Optional[Callable[[], None]] = None,
    ) -> None:
        self._logger = logger
        self._on_start = on_start
        self._on_complete = on_complete
        self._current_thread: Optional[threading.Thread] = None

    def is_running(self) -> bool:
        return self._current_thread is not None and self._current_thread.is_alive()

    def run_command(
        self,
        cmd: list[str],
        env: dict | None = None,
        working_dir: str | None = None,
        friendly_name: str = "Command",
    ) -> None:
        if self.is_running():
            self._logger.log(
                "Another command is already running. Please wait until it finishes."
            )
            return

        def target() -> None:
            try:
                if self._on_start:
                    self._on_start()

                self._logger.log(f"Starting {friendly_name}...")
                self._logger.log(f"Executing: {' '.join(cmd)}")

                process = subprocess.Popen(
                    cmd,
                    cwd=working_dir,
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                )

                assert process.stdout is not None
                for line in process.stdout:
                    if not line:
                        continue
                    self._logger.log(line.rstrip("\n"))

                process.wait()
                if process.returncode == 0:
                    self._logger.log(f"{friendly_name} completed successfully.")
                else:
                    self._logger.log(
                        f"{friendly_name} failed with exit code {process.returncode}."
                    )
            except FileNotFoundError as e:
                self._logger.log(f"Error: Command not found: {e}")
            except Exception as e:  # pragma: no cover - generic safety net
                self._logger.log(f"Unexpected error while running command: {e}")
            finally:
                if self._on_complete:
                    self._on_complete()

        self._current_thread = threading.Thread(target=target, daemon=True)
        self._current_thread.start()


