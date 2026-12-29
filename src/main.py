"""
Schnitzeljagd - Scavenger Hunt Mobile App

The Kivy application.
"""

import os
import threading

from kivy.clock import Clock
from kivymd.app import MDApp
from kivymd.uix.bottomnavigation import MDBottomNavigation

from src.bootstrap import create_service
from src.ui.screens import CameraTab, GalleryTab, MapTab, ProgressTab
from src.utils.config import Config

ENV_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
UPLOAD_CHECK_INTERVAL = 60  # seconds


def _run_in_background(task):
    threading.Thread(target=task, daemon=True).start()


def _run_on_ui(task):
    Clock.schedule_once(lambda _: task())


class SchnitzeljagdApp(MDApp):
    """Main application class for Schnitzeljagd."""

    def __init__(self, app_config=None, service=None, **kwargs):
        super().__init__(**kwargs)
        self.title = "Schnitzeljagd"
        self.theme_cls.primary_palette = "Blue"
        self.theme_cls.theme_style = "Light"
        self.app_config = app_config
        self.service = service
        self._upload_timer = None

    def build(self):
        """Build and return the root widget."""
        config = self.app_config or Config.load(ENV_FILE)
        if self.service is None:
            self.service = create_service(
                config,
                self.user_data_dir,
                run_in_background=_run_in_background,
                run_on_ui=_run_on_ui,
            )
        tabs = (
            MapTab(
                self.service,
                config.default_latitude,
                config.default_longitude,
                config.default_zoom,
                os.path.join(self.user_data_dir, "tiles"),
            ),
            CameraTab(self.service),
            GalleryTab(self.service),
            ProgressTab(),
        )
        navigation = MDBottomNavigation()
        for tab in tabs:
            navigation.add_widget(tab)
            self.service.subscribe(tab.render)
        return navigation

    def on_start(self):
        self.service.start()
        self._upload_timer = Clock.schedule_interval(
            lambda _: self.service.upload_pending(), UPLOAD_CHECK_INTERVAL
        )

    def on_pause(self):
        self.service.pause()
        return True  # keep the app alive while the camera app is in front

    def on_resume(self):
        self.service.start()

    def on_stop(self):
        if self._upload_timer:
            self._upload_timer.cancel()
        self.service.pause()


def main():
    """Main entry point for the application."""
    SchnitzeljagdApp().run()
