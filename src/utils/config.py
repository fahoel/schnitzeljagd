"""
Configuration Module

A typed configuration object, resolved once during app startup.
"""

import os
from dataclasses import dataclass
from typing import Mapping, Optional, Tuple

from dotenv import dotenv_values

from src.models import validate_coordinates


@dataclass(frozen=True)
class Config:
    """Application configuration."""

    api_base_url: str = ""  # empty: no backend, uploads stay queued
    api_key: str = ""
    default_latitude: float = 52.3759  # Hannover
    default_longitude: float = 9.7320
    default_zoom: int = 14
    photo_storage_dir: str = "photos"
    photo_quality: int = 85
    thumbnail_size: Tuple[int, int] = (200, 200)
    proximity_threshold: float = 50  # metres
    max_gps_accuracy: float = 50  # metres
    gps_update_interval: int = 5  # seconds

    def __post_init__(self):
        validate_coordinates(self.default_latitude, self.default_longitude)
        if not 1 <= self.photo_quality <= 100:
            raise ValueError("PHOTO_QUALITY must be between 1 and 100")
        if min(self.proximity_threshold, self.max_gps_accuracy, self.gps_update_interval) <= 0:
            raise ValueError("Location settings must be positive")

    @classmethod
    def load(cls, env_file: str = ".env", environ: Optional[Mapping[str, str]] = None) -> "Config":
        """
        Build the configuration from an optional .env file and the environment.

        Environment variables take precedence over the file.

        Raises:
            ValueError: if a value cannot be parsed or is out of range
        """
        values = {}
        if os.path.isfile(env_file):
            values.update({k: v for k, v in dotenv_values(env_file).items() if v is not None})
        values.update(os.environ if environ is None else environ)

        converters = {
            "api_base_url": str,
            "api_key": str,
            "default_latitude": float,
            "default_longitude": float,
            "default_zoom": int,
            "photo_storage_dir": str,
            "photo_quality": int,
            "proximity_threshold": float,
            "max_gps_accuracy": float,
            "gps_update_interval": int,
        }
        settings = {}
        for name, convert in converters.items():
            raw = values.get(name.upper(), "").strip()
            if not raw:
                continue
            try:
                settings[name] = convert(raw)
            except ValueError as error:
                raise ValueError(f"Invalid value for {name.upper()}: {raw!r}") from error
        return cls(**settings)
