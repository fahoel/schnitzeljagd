"""
Photo Storage

Turns raw camera captures into compressed photos with thumbnails.
"""

import os
from typing import Tuple

from PIL import Image, ImageOps

from src.result import Result
from src.utils.logger import logger

MAX_DIMENSION = 1600  # pixels


class PhotoStorage:
    """Manages the photo files. Metadata lives in the LocalRepository."""

    def __init__(
        self, storage_dir: str, quality: int = 85, thumbnail_size: Tuple[int, int] = (200, 200)
    ):
        self.storage_dir = storage_dir
        self.quality = quality
        self.thumbnail_size = thumbnail_size
        os.makedirs(storage_dir, exist_ok=True)

    def path(self, filename: str) -> str:
        return os.path.join(self.storage_dir, filename)

    def capture_path(self, photo_id: str) -> str:
        """Where the camera should write the raw picture."""
        return self.path(f"{photo_id}_capture.jpg")

    def process_capture(self, photo_id: str) -> Result[Tuple[str, str]]:
        """
        Compress the raw capture, create a thumbnail and delete the raw file.

        Returns:
            (photo file name, thumbnail file name)
        """
        raw = self.capture_path(photo_id)
        filename = f"{photo_id}.jpg"
        thumbnail = f"{photo_id}_thumb.jpg"
        try:
            self.compress_photo(raw, self.path(filename), self.quality)
            self.generate_thumbnail(self.path(filename), self.path(thumbnail), self.thumbnail_size)
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            logger.error(f"Processing photo failed: {error}")
            self.delete(filename, thumbnail)
            return Result.failure("The photo could not be processed")
        finally:
            self.delete(os.path.basename(raw))
        return Result.success((filename, thumbnail))

    def compress_photo(self, source: str, destination: str, quality: int = 85) -> None:
        """Write an upright, downscaled JPEG without EXIF data."""
        self._resize(source, destination, (MAX_DIMENSION, MAX_DIMENSION), quality)

    def generate_thumbnail(self, source: str, destination: str, size=(200, 200)) -> None:
        self._resize(source, destination, size, self.quality)

    def delete(self, *filenames: str) -> None:
        for filename in filenames:
            try:
                os.remove(self.path(filename))
            except FileNotFoundError:
                pass

    @staticmethod
    def _resize(source: str, destination: str, size: Tuple[int, int], quality: int) -> None:
        # only the formats cameras deliver, to keep other Pillow parsers out of reach
        with Image.open(source, formats=("JPEG", "PNG")) as image:
            upright = ImageOps.exif_transpose(image).convert("RGB")
            upright.thumbnail(size)
            upright.save(destination, "JPEG", quality=quality)
