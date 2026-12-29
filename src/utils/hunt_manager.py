"""
Hunt Manager

Domain rules for challenge verification, completion and scoring.
"""

import time
from typing import Callable, List, Optional, Set

from src.models import Challenge, Hunt, Location, Photo, Progress
from src.result import Result
from src.utils.geo import distance_meters
from src.utils.logger import logger
from src.utils.repository import LocalRepository


class HuntManager:
    """Manages the state of one hunt. Completions are persisted in the repository."""

    def __init__(
        self,
        hunt: Hunt,
        repository: LocalRepository,
        default_radius: float = 50,
        max_accuracy: float = 50,
        max_fix_age: float = 60,
        clock: Callable[[], float] = time.time,
    ):
        """
        Args:
            hunt: Hunt definition
            repository: Persistence for completions
            default_radius: Radius in metres for challenges without their own
            max_accuracy: Worst GPS accuracy in metres accepted for a completion
            max_fix_age: Oldest location fix in seconds accepted for a completion
            clock: Source of the current time
        """
        self.hunt = hunt
        self.repository = repository
        self.default_radius = default_radius
        self.max_accuracy = max_accuracy
        self.max_fix_age = max_fix_age
        self.clock = clock

    def get_challenge(self, challenge_id: str) -> Optional[Challenge]:
        return next((c for c in self.hunt.challenges if c.id == challenge_id), None)

    def completed_ids(self) -> Set[str]:
        return self.repository.completed_ids(self.hunt.id)

    def incomplete_challenges(self) -> List[Challenge]:
        completed = self.completed_ids()
        return [c for c in self.hunt.challenges if c.id not in completed]

    def radius_for(self, challenge: Challenge) -> float:
        return challenge.radius if challenge.radius is not None else self.default_radius

    def distance_to(self, challenge: Challenge, location: Location) -> float:
        return distance_meters(
            location.latitude, location.longitude, challenge.latitude, challenge.longitude
        )

    def verify(self, challenge_id: str, location: Optional[Location]) -> Result[Challenge]:
        """Check whether the challenge may be completed from the given location."""
        challenge = self.get_challenge(challenge_id)
        if challenge is None:
            return Result.failure("Unknown challenge")
        if challenge_id in self.completed_ids():
            return Result.failure("Challenge is already completed")
        if location is None:
            return Result.failure("Waiting for your location")
        if self.clock() - location.timestamp > self.max_fix_age:
            return Result.failure("Your location is outdated, wait for a new GPS fix")
        if location.accuracy is not None and location.accuracy > self.max_accuracy:
            return Result.failure(
                f"GPS is too imprecise (±{location.accuracy:.0f} m), move into the open"
            )
        distance = self.distance_to(challenge, location)
        if distance > self.radius_for(challenge):
            return Result.failure(f"You are {distance:.0f} m away from {challenge.name}")
        return Result.success(challenge)

    def complete_with_photo(self, photo: Photo) -> Result[Challenge]:
        """
        Complete the photo's challenge. Call verify() first.

        The completion, the photo metadata and the upload task are saved together.
        """
        challenge = self.get_challenge(photo.challenge_id)
        if challenge is None or photo.hunt_id != self.hunt.id:
            return Result.failure("Unknown challenge")
        if not self.repository.add_completion_photo(photo):
            return Result.failure("Challenge is already completed")
        logger.info(f"Challenge completed: {challenge.name} (+{challenge.points} points)")
        return Result.success(challenge)

    def progress(self) -> Progress:
        completed = self.completed_ids()
        done = [c for c in self.hunt.challenges if c.id in completed]
        return Progress(
            total_challenges=len(self.hunt.challenges),
            completed_challenges=len(done),
            current_score=sum(c.points for c in done),
        )

    def is_hunt_complete(self) -> bool:
        return not self.incomplete_challenges()
