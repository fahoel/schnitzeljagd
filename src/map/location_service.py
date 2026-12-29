"""
Location Service

Permission handling and tracking on top of an injectable GPS provider.
"""

import time
from typing import Callable, Optional

from src.models import Location
from src.utils.logger import logger

# How long a precise fix outranks a less precise one (Android reports GPS and network fixes)
PREFER_PRECISE_SECONDS = 10


class LocationService:
    """Tracks the device location."""

    def __init__(self, provider, interval_seconds: int = 5, clock: Callable = time.time):
        self.provider = provider
        self.interval_seconds = interval_seconds
        self.clock = clock
        self.error: Optional[str] = None
        self.is_tracking = False
        self.permission_denied = False
        self._current: Optional[Location] = None
        self._wanted = False
        self._requesting = False
        self._callbacks = []

    def subscribe(self, callback: Callable[[], None]) -> None:
        """Register a callback for any change of location or error state."""
        self._callbacks.append(callback)

    def get_current_location(self) -> Optional[Location]:
        return self._current

    def start(self, retry_denied: bool = False) -> None:
        """
        Ask for permission if needed and start tracking. The outcome is reported
        through `is_tracking` and `error` to the subscribers.

        Args:
            retry_denied: Ask again after the user denied the permission
        """
        self._wanted = True
        if self.is_tracking or self._requesting or (self.permission_denied and not retry_denied):
            return
        self._requesting = True
        try:
            self.provider.request_permission(self._on_permission)
        except Exception as error:  # platform APIs raise arbitrary Java exceptions
            self._requesting = False
            self._fail(f"Location permission request failed: {error}")

    def stop(self) -> None:
        self._wanted = False
        if not self.is_tracking:
            return
        self.is_tracking = False
        try:
            self.provider.stop()
        except Exception as error:
            logger.warning(f"Stopping GPS failed: {error}")

    def _on_permission(self, granted: bool) -> None:
        self._requesting = False
        self.permission_denied = not granted
        if not granted:
            self._fail("Precise location permission is required")
            return
        if not self._wanted:
            return
        try:
            self.provider.start(self._on_location, self._fail, self.interval_seconds)
        except NotImplementedError:
            self._fail("GPS is not available on this device")
        except Exception as error:
            self._fail(f"GPS could not be started: {error}")
        else:
            self.is_tracking = True
            self.error = None
            self._notify()

    def _on_location(self, latitude: float, longitude: float, accuracy: Optional[float]) -> None:
        try:
            fix = Location(latitude, longitude, accuracy or None, self.clock())
        except ValueError as error:
            logger.warning(f"Ignoring GPS fix: {error}")
            return
        previous = self._current
        if (
            previous
            and previous.accuracy
            and fix.accuracy
            and fix.accuracy > previous.accuracy
            and fix.timestamp - previous.timestamp < PREFER_PRECISE_SECONDS
        ):
            return
        self._current = fix
        self.error = None
        self._notify()

    def _fail(self, message: str) -> None:
        logger.warning(message)
        self.error = message
        self._notify()

    def _notify(self) -> None:
        for callback in self._callbacks:
            callback()
