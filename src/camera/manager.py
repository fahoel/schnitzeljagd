"""
Camera Manager

Captures photos through an injectable provider and stores them.
"""

import os
from typing import Callable, Tuple

from src.camera.photo_storage import PhotoStorage
from src.result import Result
from src.utils.logger import logger


class CameraManager:
    """Manages camera access and photo capture."""

    def __init__(self, provider, photo_storage: PhotoStorage):
        self.provider = provider
        self.photo_storage = photo_storage

    def check_availability(self) -> bool:
        return self.provider.is_available()

    def capture_photo(
        self, photo_id: str, on_result: Callable[[Result[Tuple[str, str]]], None]
    ) -> None:
        """
        Take a picture and process it.

        Args:
            photo_id: Id used to name the files
            on_result: Receives (photo file name, thumbnail file name) or an error
        """
        if not self.check_availability():
            on_result(Result.failure("Camera is not available on this device"))
            return
        path = self.photo_storage.capture_path(photo_id)

        def on_done(error):
            if error is None and not (os.path.isfile(path) and os.path.getsize(path)):
                error = "No photo was taken"
            if error:
                self.photo_storage.delete(os.path.basename(path))
                on_result(Result.failure(error))
            else:
                on_result(self.photo_storage.process_capture(photo_id))

        try:
            self.provider.capture(path, on_done)
        except Exception as error:  # platform APIs raise arbitrary exceptions
            logger.error(f"Camera failed: {error}")
            on_result(Result.failure("The camera could not be opened"))
