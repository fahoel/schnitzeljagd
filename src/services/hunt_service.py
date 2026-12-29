"""
Hunt Service

The application layer: screens read AppState snapshots from it and send it events.
"""

import time
import uuid
from dataclasses import dataclass
from typing import Callable, Optional, Tuple

from src.camera.manager import CameraManager
from src.map.location_service import LocationService
from src.models import Challenge, Location, Photo, Progress, UploadTask
from src.result import Result
from src.services.upload_service import UploadReport, UploadService
from src.utils.hunt_manager import HuntManager
from src.utils.logger import logger


@dataclass(frozen=True)
class ChallengeView:
    challenge: Challenge
    completed: bool
    distance: Optional[float]  # metres, None without a location


@dataclass(frozen=True)
class PhotoView:
    photo: Photo
    challenge_name: str
    thumbnail_path: str
    upload: UploadTask


@dataclass(frozen=True)
class AppState:
    hunt_name: str
    challenges: Tuple[ChallengeView, ...]
    photos: Tuple[PhotoView, ...]
    progress: Progress
    location: Optional[Location]
    location_error: Optional[str]
    upload_error: Optional[str]


def run_now(task: Callable[[], None]) -> None:
    task()


class HuntService:
    """Coordinates location, camera, hunt rules and uploads."""

    def __init__(
        self,
        hunt_manager: HuntManager,
        location_service: LocationService,
        camera_manager: CameraManager,
        upload_service: UploadService,
        run_in_background: Callable = run_now,
        run_on_ui: Callable = run_now,
        clock: Callable[[], float] = time.time,
    ):
        self.hunt_manager = hunt_manager
        self.location_service = location_service
        self.camera_manager = camera_manager
        self.upload_service = upload_service
        self.run_in_background = run_in_background
        self.run_on_ui = run_on_ui
        self.clock = clock
        self._upload_error = None
        self._listeners = []
        location_service.subscribe(self._notify)

    def subscribe(self, listener: Callable[[AppState], None]) -> None:
        """Call the listener with the current state now and after every change."""
        self._listeners.append(listener)
        listener(self.state())

    def state(self) -> AppState:
        hunt = self.hunt_manager.hunt
        repository = self.hunt_manager.repository
        completed = self.hunt_manager.completed_ids()
        location = self.location_service.get_current_location()
        tasks = repository.upload_tasks()
        names = {c.id: c.name for c in hunt.challenges}
        return AppState(
            hunt_name=hunt.name,
            challenges=tuple(
                ChallengeView(
                    challenge=c,
                    completed=c.id in completed,
                    distance=(
                        self.hunt_manager.distance_to(c, location) if location is not None else None
                    ),
                )
                for c in hunt.challenges
            ),
            photos=tuple(
                PhotoView(
                    photo=p,
                    challenge_name=names.get(p.challenge_id, p.challenge_id),
                    thumbnail_path=self.camera_manager.photo_storage.path(p.thumbnail),
                    upload=tasks[p.id],
                )
                for p in repository.photos()
            ),
            progress=self.hunt_manager.progress(),
            location=location,
            location_error=self.location_service.error,
            upload_error=self._upload_error,
        )

    def start(self) -> None:
        """Start or resume: track the location and send what is queued."""
        self.location_service.start()
        self.upload_pending()

    def pause(self) -> None:
        self.location_service.stop()

    def enable_location(self) -> None:
        self.location_service.start(retry_denied=True)

    def capture_challenge(
        self, challenge_id: str, on_result: Callable[[Result[Challenge]], None]
    ) -> None:
        """
        Photograph a challenge location and complete the challenge.

        The location is checked before the camera opens, and that fix is stored with
        the photo.
        """
        location = self.location_service.get_current_location()
        check = self.hunt_manager.verify(challenge_id, location)
        if not check.ok:
            on_result(check)
            return
        photo_id = uuid.uuid4().hex

        def on_photo(captured):
            if not captured.ok:
                on_result(Result.failure(captured.error))
                return
            filename, thumbnail = captured.value
            photo = Photo(
                id=photo_id,
                hunt_id=self.hunt_manager.hunt.id,
                challenge_id=challenge_id,
                filename=filename,
                thumbnail=thumbnail,
                latitude=location.latitude,
                longitude=location.longitude,
                accuracy=location.accuracy,
                taken_at=self.clock(),
            )
            try:
                completed = self.hunt_manager.complete_with_photo(photo)
            except Exception as error:
                logger.error(f"Saving photo failed: {error}")
                completed = Result.failure("The photo could not be saved")
            if not completed.ok:
                self.camera_manager.photo_storage.delete(filename, thumbnail)
            on_result(completed)
            if completed.ok:
                self._notify()
                self.upload_pending()

        self.camera_manager.capture_photo(photo_id, on_photo)

    def upload_pending(self, force: bool = False) -> None:
        def upload():
            try:
                report = self.upload_service.process_pending(force)
            except Exception as error:
                logger.error(f"Upload failed: {error}")
                report = UploadReport(error="Upload failed")
            self.run_on_ui(lambda: self._on_uploaded(report))

        self.run_in_background(upload)

    def retry_uploads(self) -> None:
        self.upload_service.retry_failed()
        self._notify()
        self.upload_pending(force=True)

    def _on_uploaded(self, report: UploadReport) -> None:
        # an empty report means nothing was due, keep the last error visible
        if report.uploaded or report.error:
            self._upload_error = report.error
            self._notify()

    def _notify(self) -> None:
        if not self._listeners:
            return
        state = self.state()
        for listener in self._listeners:
            listener(state)
