"""Shared geodesic calculations (WGS-84)."""

from geopy.distance import geodesic


def distance_meters(
    latitude_a: float, longitude_a: float, latitude_b: float, longitude_b: float
) -> float:
    """Return the shortest distance over the earth's surface in metres."""
    return geodesic((latitude_a, longitude_a), (latitude_b, longitude_b)).meters
