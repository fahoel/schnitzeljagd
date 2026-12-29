"""
Tests for HuntManager
"""

import pytest
from geopy.distance import geodesic

from src.models import Challenge, Hunt, Location, Photo
from src.utils.hunt_manager import HuntManager
from src.utils.repository import LocalRepository

TARGET = (52.37167, 9.73500)
NOW = 1000.0


def make_manager(tmp_path, latitude=TARGET[0], longitude=TARGET[1]):
    hunt = Hunt(
        "hunt",
        "Hunt",
        (
            Challenge("ch1", "Challenge 1", "Desc", latitude, longitude, points=10),
            Challenge("ch2", "Challenge 2", "Desc", 52.1, 9.1, points=20),
        ),
    )
    repository = LocalRepository(str(tmp_path / "db.sqlite"))
    return HuntManager(hunt, repository, clock=lambda: NOW)


def fix(latitude, longitude, accuracy=5.0, timestamp=NOW):
    return Location(latitude, longitude, accuracy, timestamp)


def photo(challenge_id, photo_id="p1"):
    return Photo(photo_id, "hunt", challenge_id, "p.jpg", "t.jpg", *TARGET, 5.0, NOW)


@pytest.mark.parametrize("bearing", [0, 90, 180, 270])
def test_proximity_threshold_is_the_same_in_every_direction(tmp_path, bearing):
    manager = make_manager(tmp_path)
    inside = geodesic(meters=49.9).destination(TARGET, bearing)
    outside = geodesic(meters=50.1).destination(TARGET, bearing)

    assert manager.verify("ch1", fix(inside.latitude, inside.longitude)).ok
    assert not manager.verify("ch1", fix(outside.latitude, outside.longitude)).ok


def test_longitude_degrees_are_shorter_than_latitude_degrees(tmp_path):
    manager = make_manager(tmp_path)
    challenge = manager.get_challenge("ch1")

    east = manager.distance_to(challenge, fix(TARGET[0], TARGET[1] + 0.001))
    north = manager.distance_to(challenge, fix(TARGET[0] + 0.001, TARGET[1]))

    assert east == pytest.approx(68, abs=1)
    assert north == pytest.approx(111, abs=1)


def test_proximity_across_the_antimeridian(tmp_path):
    manager = make_manager(tmp_path, latitude=0.0, longitude=179.9999)

    assert manager.verify("ch1", fix(0.0, -179.9999)).ok


@pytest.mark.parametrize(
    "location, message",
    [
        (None, "Waiting"),
        (fix(*TARGET, accuracy=200), "imprecise"),
        (fix(*TARGET, timestamp=NOW - 120), "outdated"),
    ],
)
def test_unreliable_location_cannot_complete(tmp_path, location, message):
    assert message in make_manager(tmp_path).verify("ch1", location).error


def test_completion_is_scored_once_and_survives_restart(tmp_path):
    manager = make_manager(tmp_path)

    assert manager.complete_with_photo(photo("ch1")).ok
    assert not manager.complete_with_photo(photo("ch1", "p2")).ok

    restarted = make_manager(tmp_path)
    progress = restarted.progress()
    assert progress.completed_challenges == 1
    assert progress.remaining_challenges == 1
    assert progress.completion_percentage == 50.0
    assert progress.current_score == 10
    assert [p.id for p in restarted.repository.photos()] == ["p1"]
    assert not restarted.is_hunt_complete()


def test_unknown_challenge(tmp_path):
    manager = make_manager(tmp_path)

    assert not manager.verify("nope", fix(*TARGET)).ok
    assert not manager.complete_with_photo(photo("nope")).ok
    assert manager.repository.photos() == []


@pytest.mark.parametrize("latitude, longitude", [(91, 0), (0, 181), (float("nan"), 0)])
def test_invalid_coordinates_are_rejected(latitude, longitude):
    with pytest.raises(ValueError):
        Location(latitude, longitude)
