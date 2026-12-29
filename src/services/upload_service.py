"""
Upload Service

Works off the persistent upload queue.

Conflict policy (local first): completions are never revoked, and uploads carry the
photo id as idempotency key, so sending one twice cannot create a duplicate.
"""

import os
import threading
import time
from dataclasses import dataclass, replace
from typing import Callable, Optional

from src.camera.photo_storage import PhotoStorage
from src.models import UploadStatus, UploadTask
from src.utils.api_client import RETRYABLE_STATUS, APIClient, ApiResult
from src.utils.repository import LocalRepository

BASE_BACKOFF = 30  # seconds
MAX_BACKOFF = 3600


@dataclass(frozen=True)
class UploadReport:
    uploaded: int = 0
    error: Optional[str] = None


class UploadService:
    """Uploads queued photos with exponential backoff."""

    def __init__(
        self,
        repository: LocalRepository,
        api_client: APIClient,
        photo_storage: PhotoStorage,
        clock: Callable[[], float] = time.time,
    ):
        self.repository = repository
        self.api_client = api_client
        self.photo_storage = photo_storage
        self.clock = clock
        self._lock = threading.Lock()

    def process_pending(self, force: bool = False) -> UploadReport:
        """
        Upload all due photos. Blocks on the network, so call it off the UI thread.

        Args:
            force: Ignore the backoff delay
        """
        if not self.api_client.is_configured:
            return UploadReport(error="No server configured, photos stay on this device")
        if not self._lock.acquire(blocking=False):
            return UploadReport()
        try:
            return self._process(force)
        finally:
            self._lock.release()

    def retry_failed(self) -> None:
        """Queue permanently rejected photos again."""
        for task in self.repository.upload_tasks().values():
            if task.status is UploadStatus.FAILED:
                self.repository.save_upload_task(UploadTask(task.photo_id))

    def _process(self, force: bool) -> UploadReport:
        uploaded = 0
        error = None
        for task in self.repository.upload_tasks().values():
            if task.status is not UploadStatus.PENDING:
                continue
            if not force and task.next_attempt_at > self.clock():
                continue
            result = self._upload(task.photo_id)
            if result.ok:
                uploaded += 1
                self.repository.save_upload_task(
                    replace(
                        task,
                        status=UploadStatus.UPLOADED,
                        attempts=task.attempts + 1,
                        last_error=None,
                    )
                )
                continue
            error = result.error
            self._record_failure(task, result)
            # offline or not authorised: the remaining uploads would fail the same way
            if result.retryable or result.status_code in (401, 403):
                break
        return UploadReport(uploaded, error)

    def _upload(self, photo_id: str) -> ApiResult:
        photo = self.repository.get_photo(photo_id)
        return self.api_client.upload_photo(
            self.photo_storage.path(photo.filename),
            photo.id,
            photo.challenge_id,
            photo.latitude,
            photo.longitude,
        )

    def _record_failure(self, task: UploadTask, result: ApiResult) -> None:
        status = result.status_code
        rejected = (
            status is not None
            and 400 <= status < 500
            and status not in RETRYABLE_STATUS | {401, 403}
        )
        photo = self.repository.get_photo(task.photo_id)
        if not os.path.isfile(self.photo_storage.path(photo.filename)):
            rejected = True

        attempts = task.attempts + 1
        delay = min(BASE_BACKOFF * 2 ** min(attempts - 1, 10), MAX_BACKOFF)
        self.repository.save_upload_task(
            replace(
                task,
                status=UploadStatus.FAILED if rejected else UploadStatus.PENDING,
                attempts=attempts,
                next_attempt_at=self.clock() + delay,
                last_error=result.error,
            )
        )
