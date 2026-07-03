"""
Блокировка единственного экземпляра бота.
Предотвращает конфликт getUpdates при нескольких запущенных процессах.
"""

import atexit
import os
import sys
import logging

logger = logging.getLogger(__name__)


class BotInstanceLock:
    """Файловая блокировка по PID процесса."""

    def __init__(self, lock_path: str = ".bot.lock"):
        self.lock_path = lock_path
        self._acquired = False

    def acquire(self):
        if os.path.exists(self.lock_path):
            try:
                with open(self.lock_path, "r", encoding="utf-8") as f:
                    old_pid = int(f.read().strip())
                if self._pid_running(old_pid):
                    msg = (
                        f"Бот уже запущен (PID {old_pid}). "
                        "Остановите другой экземпляр перед запуском."
                    )
                    logger.error(msg)
                    print(f"\n❌ {msg}\n")
                    sys.exit(1)
            except (ValueError, OSError):
                pass

        with open(self.lock_path, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))
        self._acquired = True
        atexit.register(self.release)
        logger.info(f"Блокировка экземпляра получена (PID {os.getpid()})")

    @staticmethod
    def _pid_running(pid: int) -> bool:
        if sys.platform == "win32":
            import ctypes
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            handle = ctypes.windll.kernel32.OpenProcess(
                PROCESS_QUERY_LIMITED_INFORMATION, False, pid
            )
            if handle:
                ctypes.windll.kernel32.CloseHandle(handle)
                return True
            return False
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False

    def release(self):
        if not self._acquired or not os.path.exists(self.lock_path):
            return
        try:
            with open(self.lock_path, "r", encoding="utf-8") as f:
                if f.read().strip() == str(os.getpid()):
                    os.remove(self.lock_path)
        except OSError:
            pass
        self._acquired = False
