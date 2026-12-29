"""Typed domain models."""

import math
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Tuple


def validate_coordinates(latitude: float, longitude: float) -> None:
    """Raise ValueError unless the pair is a real point on earth."""
    if not (math.isfinite(latitude) and -90 <= latitude <= 90):
        raise ValueError(f"Invalid latitude: {latitude}")
    if not (math.isfinite(longitude) and -180 <= longitude <= 180):
        raise ValueError(f"Invalid longitude: {longitude}")


@dataclass(frozen=True)
class Location:
    """A position fix."""

    latitude: float
    longitude: float
    accuracy: Optional[float] = None  # metres, None if unknown
    timestamp: float = field(default_factory=time.time)

    def __post_init__(self):
        validate_coordinates(self.latitude, self.longitude)


@dataclass(frozen=True)
class Challenge:
    """A checkpoint of a hunt."""

    id: str
    name: str
    description: str
    latitude: float
    longitude: float
    points: int = 10
    radius: Optional[float] = None  # metres, None uses the configured default

    def __post_init__(self):
        validate_coordinates(self.latitude, self.longitude)
        if self.points < 0:
            raise ValueError("points must not be negative")
        if self.radius is not None and self.radius <= 0:
            raise ValueError("radius must be positive")


@dataclass(frozen=True)
class Hunt:
    """A named set of challenges."""

    id: str
    name: str
    challenges: Tuple[Challenge, ...]

    def __post_init__(self):
        ids = [challenge.id for challenge in self.challenges]
        if len(ids) != len(set(ids)):
            raise ValueError("Challenge ids must be unique")


@dataclass(frozen=True)
class Progress:
    total_challenges: int
    completed_challenges: int
    current_score: int

    @property
    def remaining_challenges(self) -> int:
        return self.total_challenges - self.completed_challenges

    @property
    def completion_percentage(self) -> float:
        if not self.total_challenges:
            return 0.0
        return self.completed_challenges / self.total_challenges * 100


@dataclass(frozen=True)
class Photo:
    """Metadata of a stored photo. File names are relative to the photo directory."""

    id: str
    hunt_id: str
    challenge_id: str
    filename: str
    thumbnail: str
    latitude: float
    longitude: float
    accuracy: Optional[float]
    taken_at: float


class UploadStatus(str, Enum):
    PENDING = "pending"
    UPLOADED = "uploaded"
    FAILED = "failed"  # rejected permanently, needs a manual retry


@dataclass(frozen=True)
class UploadTask:
    """Sync record for one photo."""

    photo_id: str
    status: UploadStatus = UploadStatus.PENDING
    attempts: int = 0
    next_attempt_at: float = 0.0
    last_error: Optional[str] = None
