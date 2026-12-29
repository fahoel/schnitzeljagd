import pytest

from src.map.location_service import LocationService
from tests.fakes import FakeGps


@pytest.mark.parametrize(
    "gps, message",
    [
        (FakeGps(granted=False), "permission"),
        (FakeGps(start_error=NotImplementedError()), "not available"),
    ],
)
def test_failures_are_reported(gps, message):
    service = LocationService(gps)
    service.start()

    assert not service.is_tracking
    assert message in service.error
    assert service.get_current_location() is None


def test_denied_permission_is_only_requested_again_on_demand():
    gps = FakeGps(granted=False)
    service = LocationService(gps)
    service.start()
    gps.granted = True

    service.start()
    assert not service.is_tracking
    service.start(retry_denied=True)
    assert service.is_tracking and service.error is None


def test_coarse_fix_does_not_replace_a_recent_precise_one():
    now = [100.0]
    gps = FakeGps()
    service = LocationService(gps, clock=lambda: now[0])
    service.start()

    gps.fix(52.0, 9.0, accuracy=5)
    gps.fix(53.0, 9.0, accuracy=900)
    assert service.get_current_location().latitude == 52.0

    now[0] += 30
    gps.fix(53.0, 9.0, accuracy=900)
    assert service.get_current_location().latitude == 53.0
