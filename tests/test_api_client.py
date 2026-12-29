import pytest
import requests

from src.utils.api_client import APIClient
from tests.fakes import api_with, response


@pytest.mark.parametrize("url", ["", "http://api.example.com", "ftp://x"])
def test_without_secure_server_nothing_succeeds(url):
    client = APIClient(url)

    assert not client.authenticate("user", "secret").ok
    assert not client.get_hunts().ok
    assert not client.sync_progress("hunt", [], 0).ok


def test_transient_errors_are_retried():
    client, session = api_with(
        requests.ConnectionError(), response(503), response(200, [{"id": "h"}])
    )

    result = client.get_hunts()

    assert result.ok and result.data == [{"id": "h"}]
    assert len(session.requests) == 3
    assert session.requests[0][2]["timeout"] == 10


@pytest.mark.parametrize("status", [302, 400, 404])
def test_redirects_and_client_errors_fail_without_retry(status):
    client, session = api_with(response(status))

    result = client.get_hunts()

    assert not result.ok and result.status_code == status
    assert len(session.requests) == 1


def test_token_is_used_and_dropped_after_401():
    client, session = api_with(response(200, {"token": "abc"}), response(401))

    assert client.authenticate("user", "secret").ok
    assert not client.get_hunts().ok

    assert session.requests[1][2]["headers"]["Authorization"] == "Bearer abc"
    assert client.auth_token is None


def test_login_without_token_is_a_failure():
    client, _ = api_with(response(200, {}))

    assert not client.authenticate("user", "secret").ok
