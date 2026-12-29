"""Fake GPS, camera and HTTP providers."""

import json

import requests
from PIL import Image

from src.bootstrap import create_service
from src.utils.api_client import APIClient
from src.utils.config import Config

MARKTKIRCHE = (52.37167, 9.73500)


class FakeGps:
    def __init__(self, granted=True, start_error=None):
        self.granted = granted
        self.start_error = start_error
        self.on_location = None
        self.running = False

    def request_permission(self, on_result):
        on_result(self.granted)

    def start(self, on_location, on_error, interval_seconds):
        if self.start_error:
            raise self.start_error
        self.on_location = on_location
        self.running = True

    def stop(self):
        self.running = False

    def fix(self, latitude, longitude, accuracy=5):
        self.on_location(latitude, longitude, accuracy)


class FakeCamera:
    def __init__(self, error=None):
        self.error = error
        self.captures = 0

    def is_available(self):
        return True

    def capture(self, destination, on_done):
        self.captures += 1
        if not self.error:
            Image.new("RGB", (2400, 1200), "red").save(destination, "JPEG")
        on_done(self.error)


def response(status, body=None):
    result = requests.Response()
    result.status_code = status
    result._content = b"" if body is None else json.dumps(body).encode()
    return result


class FakeSession:
    """Plays back responses (or raises exceptions) and records the requests."""

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.requests = []

    def request(self, method, url, **kwargs):
        self.requests.append((method, url, kwargs))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def api_with(*outcomes, **kwargs):
    session = FakeSession(*outcomes)
    client = APIClient("https://api.test", session=session, sleep=lambda _: None, **kwargs)
    return client, session


def make_service(data_dir, gps=None, camera=None, api=None):
    gps = gps or FakeGps()
    camera = camera or FakeCamera()
    service = create_service(
        Config(),
        str(data_dir),
        gps_provider=gps,
        camera_provider=camera,
        api_client=api or APIClient(""),
    )
    return service, gps, camera
