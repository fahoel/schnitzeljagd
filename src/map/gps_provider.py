"""
GPS Provider

Plyer-backed GPS access. Callbacks are delivered on the Kivy main thread.
"""

from typing import Callable

from kivy.clock import mainthread
from kivy.utils import platform


class PlyerGpsProvider:
    """Device GPS through plyer.gps."""

    def __init__(self):
        self._started = False

    def request_permission(self, on_result: Callable[[bool], None]) -> None:
        """Report whether precise location may be used, asking the user if needed."""
        if platform != "android":
            on_result(True)  # iOS prompts itself when GPS is configured
            return

        from android.permissions import Permission, check_permission, request_permissions

        if check_permission(Permission.ACCESS_FINE_LOCATION):
            on_result(True)
            return

        report = mainthread(
            lambda: on_result(bool(check_permission(Permission.ACCESS_FINE_LOCATION)))
        )
        request_permissions(
            [Permission.ACCESS_FINE_LOCATION, Permission.ACCESS_COARSE_LOCATION],
            lambda permissions, grants: report(),
        )

    def start(
        self,
        on_location: Callable[[float, float, float], None],
        on_error: Callable[[str], None],
        interval_seconds: int,
    ) -> None:
        """
        Start delivering fixes as (latitude, longitude, accuracy).

        Raises:
            NotImplementedError: if the platform has no GPS support
        """
        from plyer import gps

        location = mainthread(on_location)
        error = mainthread(on_error)

        def handle_location(**fix):
            location(fix["lat"], fix["lon"], fix.get("accuracy"))

        def handle_status(kind, status):
            if kind == "provider-disabled" and status == "gps":
                error("GPS is turned off")

        gps.configure(on_location=handle_location, on_status=handle_status)
        gps.start(minTime=interval_seconds * 1000, minDistance=0)
        self._started = True

    def stop(self) -> None:
        if self._started:
            from plyer import gps

            gps.stop()
            self._started = False
