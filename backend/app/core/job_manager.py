"""
Job Manager for Background Tasks
Provides thread-safe in-memory deduplication of background jobs.
"""
from typing import Set
import threading
import logging

logger = logging.getLogger(__name__)

class BackgroundJobManager:
    """
    Tracks running background tasks by string identifiers (e.g., post IDs)
    to prevent duplicate simultaneous processing.
    """
    def __init__(self):
        self._running_tasks: Set[str] = set()
        self._lock = threading.Lock()

    def try_acquire(self, task_id: str) -> bool:
        """
        Attempts to acquire the lock for a specific task.
        Returns True if acquired successfully (meaning no identical task is running), False otherwise.
        """
        with self._lock:
            if task_id in self._running_tasks:
                logger.debug(f"Task {task_id} is already running. Skipping duplicate execution.")
                return False
            self._running_tasks.add(task_id)
            return True

    def release(self, task_id: str) -> None:
        """
        Releases the lock for a specific task.
        """
        with self._lock:
            if task_id in self._running_tasks:
                self._running_tasks.remove(task_id)

job_manager = BackgroundJobManager()
