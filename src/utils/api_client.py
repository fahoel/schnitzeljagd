"""
API Client

HTTP adapter for the Schnitzeljagd backend. The /v1 contract it speaks is provisional,
no server implementation exists yet (see ARCHITECTURE.md).
"""

import os
import time
from dataclasses import dataclass
from typing import Any, Callable, List, Optional
from urllib.parse import quote, urlsplit

import requests

from src.utils.logger import logger

RETRYABLE_STATUS = {408, 425, 429}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


@dataclass(frozen=True)
class ApiResult:
    """Outcome of an API call. `ok` is only True if the server confirmed it."""

    ok: bool
    data: Any = None
    error: Optional[str] = None
    status_code: Optional[int] = None  # None if the server was not reached
    retryable: bool = False


class APIClient:
    """Client for communicating with the Schnitzeljagd backend API."""

    def __init__(
        self,
        base_url: str,
        api_key: Optional[str] = None,
        session: Optional[requests.Session] = None,
        timeout: float = 10,
        max_retries: int = 2,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.auth_token = None
        self.session = session or requests.Session()
        self.timeout = timeout
        self.max_retries = max_retries
        self.sleep = sleep

    @property
    def is_configured(self) -> bool:
        """True if an HTTPS (or localhost HTTP) base URL is set."""
        url = urlsplit(self.base_url)
        if url.scheme == "https":
            return bool(url.hostname)
        return url.scheme == "http" and url.hostname in LOCAL_HOSTS

    def authenticate(self, username: str, password: str) -> ApiResult:
        """Log in and keep the returned token for later requests."""
        self.auth_token = None
        result = self._request(
            "POST", "/v1/auth/login", json={"username": username, "password": password}
        )
        if not result.ok:
            return result
        token = result.data.get("token") if isinstance(result.data, dict) else None
        if not token:
            return ApiResult(False, error="Server sent no token", status_code=result.status_code)
        self.auth_token = token
        return result

    def get_hunts(self) -> ApiResult:
        return self._expect(self._request("GET", "/v1/hunts", idempotent=True), list)

    def get_hunt_details(self, hunt_id: str) -> ApiResult:
        path = f"/v1/hunts/{quote(hunt_id, safe='')}"
        return self._expect(self._request("GET", path, idempotent=True), dict)

    def get_leaderboard(self, hunt_id: str) -> ApiResult:
        path = f"/v1/hunts/{quote(hunt_id, safe='')}/leaderboard"
        return self._expect(self._request("GET", path, idempotent=True), list)

    def sync_progress(self, hunt_id: str, completed_challenges: List[str], score: int) -> ApiResult:
        path = f"/v1/hunts/{quote(hunt_id, safe='')}/progress"
        body = {"completed_challenges": sorted(completed_challenges), "score": score}
        return self._request("PUT", path, idempotent=True, json=body)

    def upload_photo(
        self,
        photo_path: str,
        photo_id: str,
        challenge_id: str,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
    ) -> ApiResult:
        """
        Upload a photo.

        The photo id is sent as Idempotency-Key, so repeating an upload is safe.
        """
        try:
            with open(photo_path, "rb") as photo:
                content = photo.read()
        except OSError as error:
            return ApiResult(False, error=f"Cannot read photo: {error.strerror}")

        fields = {"challenge_id": challenge_id}
        if latitude is not None and longitude is not None:
            fields.update(latitude=str(latitude), longitude=str(longitude))
        return self._request(
            "POST",
            "/v1/photos",
            idempotent=True,
            headers={"Idempotency-Key": photo_id},
            data=fields,
            files={"photo": (os.path.basename(photo_path), content, "image/jpeg")},
        )

    @staticmethod
    def _expect(result: ApiResult, kind: type) -> ApiResult:
        if result.ok and not isinstance(result.data, kind):
            return ApiResult(False, error="Unexpected response", status_code=result.status_code)
        return result

    def _request(
        self, method: str, path: str, idempotent: bool = False, headers=None, **kwargs
    ) -> ApiResult:
        if not self.is_configured:
            return ApiResult(False, error="No server configured")

        headers = dict(headers or {})
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"

        attempts = self.max_retries + 1 if idempotent else 1
        for attempt in range(attempts):
            result = self._send(method, path, headers, **kwargs)
            if result.ok or not result.retryable or attempt == attempts - 1:
                break
            self.sleep(2**attempt)

        if not result.ok:
            logger.warning(f"{method} {path} failed: {result.error}")
        return result

    def _send(self, method: str, path: str, headers: dict, **kwargs) -> ApiResult:
        try:
            response = self.session.request(
                method,
                self.base_url + path,
                headers=headers,
                timeout=self.timeout,
                # a redirected POST would turn into a GET and look like a success
                allow_redirects=False,
                **kwargs,
            )
        except (requests.ConnectionError, requests.Timeout):
            return ApiResult(False, error="Server not reachable", retryable=True)
        except requests.RequestException as error:
            return ApiResult(False, error=f"Request failed: {type(error).__name__}")

        status = response.status_code
        if status == 401:
            self.auth_token = None
        if not 200 <= status < 300:
            return ApiResult(
                False,
                error=f"Server returned HTTP {status}",
                status_code=status,
                retryable=status >= 500 or status in RETRYABLE_STATUS,
            )
        try:
            data = response.json() if response.content else None
        except ValueError:
            return ApiResult(False, error="Unexpected response", status_code=status)
        return ApiResult(True, data=data, status_code=status)
