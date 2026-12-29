"""
Screens

They render AppState snapshots and forward user actions to the HuntService.
No GPS, HTTP, storage or distance logic belongs here.
"""

import os
from datetime import datetime
from typing import Optional

from kivy.metrics import dp
from kivy.uix.button import Button
from kivy.uix.image import Image
from kivy.uix.scrollview import ScrollView
from kivy_garden.mapview import MapMarker, MapMarkerPopup, MapView
from kivymd.uix.bottomnavigation import MDBottomNavigationItem
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.button import MDRaisedButton
from kivymd.uix.label import MDLabel
from kivymd.uix.progressbar import MDProgressBar

from src.models import UploadStatus

ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "assets")
USER_MARKER = os.path.join(ASSETS_DIR, "icons", "user_location.png")


def format_distance(distance: Optional[float]) -> str:
    if distance is None:
        return "Distance unknown"
    if distance < 1000:
        return f"{distance:.0f} m away"
    return f"{distance / 1000:.1f} km away"


def upload_status_text(task) -> str:
    if task.status is UploadStatus.UPLOADED:
        return "Uploaded"
    if task.status is UploadStatus.FAILED:
        return f"Upload rejected: {task.last_error}"
    if task.last_error:
        return f"Waiting to retry: {task.last_error}"
    return "Waiting for upload"


def _label(text: str = "", **kwargs) -> MDLabel:
    return MDLabel(text=text, adaptive_height=True, **kwargs)


def _column(**kwargs) -> MDBoxLayout:
    return MDBoxLayout(orientation="vertical", spacing=dp(8), padding=dp(12), **kwargs)


def _scrolling(content: MDBoxLayout) -> ScrollView:
    scroll = ScrollView()
    scroll.add_widget(content)
    return scroll


class MapTab(MDBottomNavigationItem):
    """Map with the challenge locations and the user's position."""

    def __init__(self, service, latitude: float, longitude: float, zoom: int, cache_dir: str):
        super().__init__(name="map", text="Map", icon="map")
        self.markers = {}
        self.user_marker = None

        self.status = _label()
        self.location_button = MDRaisedButton(
            text="Enable location", on_release=lambda _: service.enable_location()
        )
        header = _column(adaptive_height=True)
        header.add_widget(self.status)
        header.add_widget(self.location_button)

        os.makedirs(cache_dir, exist_ok=True)
        self.map = MapView(lat=latitude, lon=longitude, zoom=zoom, cache_dir=cache_dir)
        # MapView hands the source its default directory before applying cache_dir
        self.map.map_source.cache_dir = cache_dir
        layout = MDBoxLayout(orientation="vertical")
        layout.add_widget(header)
        layout.add_widget(self.map)
        self.add_widget(layout)

    def render(self, state):
        for view in state.challenges:
            marker = self.markers.get(view.challenge.id)
            if marker is None:
                marker = self._add_challenge_marker(view.challenge)
            marker.opacity = 0.4 if view.completed else 1
        self._move_user_marker(state.location)

        if state.location_error:
            self.status.text = state.location_error
        elif state.location is None:
            self.status.text = "Waiting for your location…"
        elif state.location.accuracy:
            self.status.text = f"Location found (±{state.location.accuracy:.0f} m)"
        else:
            self.status.text = "Location found"
        self.location_button.disabled = state.location_error is None
        self.location_button.opacity = 0 if state.location_error is None else 1

    def _add_challenge_marker(self, challenge):
        marker = MapMarkerPopup(
            lat=challenge.latitude, lon=challenge.longitude, popup_size=(dp(180), dp(40))
        )
        marker.add_widget(Button(text=challenge.name))
        self.map.add_marker(marker)
        self.markers[challenge.id] = marker
        return marker

    def _move_user_marker(self, location):
        if location is None:
            return
        if self.user_marker is not None:
            if (self.user_marker.lat, self.user_marker.lon) == (
                location.latitude,
                location.longitude,
            ):
                return
            self.map.remove_marker(self.user_marker)
        self.user_marker = MapMarker(
            lat=location.latitude, lon=location.longitude, source=USER_MARKER, anchor_y=0.5
        )
        self.map.add_marker(self.user_marker)


class CameraTab(MDBottomNavigationItem):
    """Take the photo that completes a challenge."""

    def __init__(self, service):
        super().__init__(name="camera", text="Camera", icon="camera")
        self.service = service
        self.rows = {}
        self.status = _label("Go to a checkpoint and take a photo.")
        self.content = _column(adaptive_height=True)
        self.content.add_widget(self.status)
        self.add_widget(_scrolling(self.content))

    def render(self, state):
        for view in state.challenges:
            if view.challenge.id not in self.rows:
                self._add_row(view.challenge)
            details, button = self.rows[view.challenge.id]
            info = "Completed" if view.completed else format_distance(view.distance)
            details.text = f"{view.challenge.description}\n{info}"
            button.disabled = view.completed

    def capture(self, challenge_id: str):
        self.status.text = "Opening camera…"
        self.service.capture_challenge(challenge_id, self._on_captured)

    def _on_captured(self, result):
        if result.ok:
            self.status.text = f"{result.value.name} completed! +{result.value.points} points"
        else:
            self.status.text = result.error

    def _add_row(self, challenge):
        self.content.add_widget(_label(challenge.name, font_style="H6"))
        details = _label(theme_text_color="Secondary")
        button = MDRaisedButton(text="Take photo", on_release=lambda _: self.capture(challenge.id))
        self.content.add_widget(details)
        self.content.add_widget(button)
        self.rows[challenge.id] = (details, button)


class GalleryTab(MDBottomNavigationItem):
    """Captured photos and their upload state."""

    def __init__(self, service):
        super().__init__(name="gallery", text="Gallery", icon="image-multiple")
        self._rendered = None
        self.status = _label()
        self.retry_button = MDRaisedButton(
            text="Retry uploads", on_release=lambda _: service.retry_uploads()
        )
        self.photo_list = _column(adaptive_height=True)
        content = _column(adaptive_height=True)
        content.add_widget(self.status)
        content.add_widget(self.retry_button)
        content.add_widget(self.photo_list)
        self.add_widget(_scrolling(content))

    def render(self, state):
        waiting = sum(1 for p in state.photos if p.upload.status is not UploadStatus.UPLOADED)
        if not state.photos:
            self.status.text = "No photos yet"
        elif not waiting:
            self.status.text = "All photos uploaded"
        else:
            self.status.text = state.upload_error or f"{waiting} photo(s) not uploaded"
        self.retry_button.disabled = not waiting

        signature = tuple((p.photo.id, p.upload) for p in state.photos)
        if signature == self._rendered:
            return
        self._rendered = signature
        self.photo_list.clear_widgets()
        for view in state.photos:
            row = MDBoxLayout(size_hint_y=None, height=dp(96), spacing=dp(12))
            row.add_widget(Image(source=view.thumbnail_path, size_hint_x=None, width=dp(96)))
            taken = datetime.fromtimestamp(view.photo.taken_at).strftime("%d.%m.%Y %H:%M")
            row.add_widget(
                MDLabel(text=f"{view.challenge_name}\n{taken}\n{upload_status_text(view.upload)}")
            )
            self.photo_list.add_widget(row)


class ProgressTab(MDBottomNavigationItem):
    """Score and completion state of the hunt."""

    def __init__(self):
        super().__init__(name="progress", text="Progress", icon="trophy")
        self.rows = {}
        self.title = _label(font_style="H5")
        self.summary = _label()
        self.bar = MDProgressBar(size_hint_y=None, height=dp(8))
        self.content = _column(adaptive_height=True)
        for widget in (self.title, self.summary, self.bar):
            self.content.add_widget(widget)
        self.add_widget(_scrolling(self.content))

    def render(self, state):
        progress = state.progress
        self.title.text = state.hunt_name
        self.summary.text = (
            f"{progress.completed_challenges} of {progress.total_challenges} challenges, "
            f"{progress.current_score} points"
        )
        if not progress.remaining_challenges:
            self.summary.text += " — hunt complete!"
        self.bar.value = progress.completion_percentage
        for view in state.challenges:
            if view.challenge.id not in self.rows:
                self.rows[view.challenge.id] = _label()
                self.content.add_widget(self.rows[view.challenge.id])
            status = "completed" if view.completed else "open"
            self.rows[view.challenge.id].text = (
                f"{view.challenge.name} ({view.challenge.points} points): {status}"
            )
