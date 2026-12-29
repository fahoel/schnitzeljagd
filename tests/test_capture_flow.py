"""capture -> save -> complete -> queue -> upload, with fake providers."""

import os

import pytest
import requests

from src.models import UploadStatus
from tests.fakes import MARKTKIRCHE, FakeCamera, api_with, make_service, response


def capture(service, challenge_id="marktkirche"):
    results = []
    service.capture_challenge(challenge_id, results.append)
    return results[0]


def at_marktkirche(tmp_path, **kwargs):
    service, gps, camera = make_service(tmp_path, **kwargs)
    service.start()
    gps.fix(*MARKTKIRCHE)
    return service, gps, camera


def test_capture_is_saved_queued_and_uploaded(tmp_path):
    api, session = api_with(response(201))
    service, _, _ = at_marktkirche(tmp_path, api=api)

    assert capture(service).ok

    state = service.state()
    assert state.progress.current_score == 10
    assert state.photos[0].upload.status is UploadStatus.UPLOADED
    method, url, sent = session.requests[0]
    assert (method, url) == ("POST", "https://api.test/v1/photos")
    assert sent["headers"]["Idempotency-Key"] == state.photos[0].photo.id
    assert sent["data"]["challenge_id"] == "marktkirche"


def test_offline_upload_waits_and_is_sent_after_restart(tmp_path):
    api, session = api_with(*[requests.ConnectionError()] * 3)
    service, _, _ = at_marktkirche(tmp_path, api=api)
    capture(service)

    state = service.state()
    assert state.upload_error == "Server not reachable"
    assert state.photos[0].upload.status is UploadStatus.PENDING
    service.upload_pending()  # backoff: nothing is sent yet
    assert len(session.requests) == 3

    api, session = api_with(response(200))
    restarted, _, _ = make_service(tmp_path, api=api)
    assert restarted.state().progress.completed_challenges == 1
    restarted.upload_pending(force=True)

    assert restarted.state().photos[0].upload.status is UploadStatus.UPLOADED
    assert os.path.isfile(restarted.state().photos[0].thumbnail_path)


def test_rejected_upload_needs_a_manual_retry(tmp_path):
    api, session = api_with(response(422), response(201))
    service, _, _ = at_marktkirche(tmp_path, api=api)
    capture(service)

    assert service.state().photos[0].upload.status is UploadStatus.FAILED
    service.upload_pending(force=True)
    assert len(session.requests) == 1

    service.retry_uploads()
    assert service.state().photos[0].upload.status is UploadStatus.UPLOADED


def test_without_server_the_photo_stays_pending(tmp_path):
    service, _, _ = at_marktkirche(tmp_path)
    capture(service)

    state = service.state()
    assert state.photos[0].upload.status is UploadStatus.PENDING
    assert "No server configured" in state.upload_error


def test_camera_does_not_open_when_too_far_away(tmp_path):
    service, gps, camera = make_service(tmp_path)
    service.start()
    gps.fix(52.38, 9.74)

    assert "away" in capture(service).error
    assert camera.captures == 0


@pytest.mark.parametrize("error", ["Capture cancelled", None])
def test_failed_capture_completes_nothing(tmp_path, error):
    camera = FakeCamera(error)
    if error is None:  # the camera claims success but writes no file
        camera.capture = lambda destination, on_done: on_done(None)
    service, _, _ = at_marktkirche(tmp_path, camera=camera)

    assert not capture(service).ok

    state = service.state()
    assert state.progress.completed_challenges == 0
    assert state.photos == ()
    assert os.listdir(tmp_path / "photos") == []
