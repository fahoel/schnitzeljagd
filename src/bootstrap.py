"""Composition root: wires infrastructure into the application service."""

import os

from kivy.utils import platform

from src.camera.manager import CameraManager
from src.camera.photo_storage import PhotoStorage
from src.camera.providers import AndroidCameraProvider, PlyerCameraProvider
from src.map.gps_provider import PlyerGpsProvider
from src.map.location_service import LocationService
from src.services.hunt_service import HuntService
from src.services.upload_service import UploadService
from src.utils.api_client import APIClient
from src.utils.config import Config
from src.utils.hannover_hunt import HANNOVER_HUNT
from src.utils.hunt_manager import HuntManager
from src.utils.repository import LocalRepository


def create_service(
    config: Config,
    data_dir: str,
    gps_provider=None,
    camera_provider=None,
    api_client=None,
    **service_options,
) -> HuntService:
    """
    Build the service. Providers and the API client can be replaced, e.g. with fakes.

    Args:
        config: Application configuration
        data_dir: Writable directory for the database and photos
        service_options: Passed on to HuntService
    """
    os.makedirs(data_dir, exist_ok=True)
    repository = LocalRepository(os.path.join(data_dir, "schnitzeljagd.db"))
    storage = PhotoStorage(
        os.path.join(data_dir, config.photo_storage_dir),
        config.photo_quality,
        config.thumbnail_size,
    )
    if camera_provider is None:
        camera_provider = (
            AndroidCameraProvider() if platform == "android" else PlyerCameraProvider()
        )
    if api_client is None:
        api_client = APIClient(config.api_base_url, config.api_key or None)
    hunt_manager = HuntManager(
        HANNOVER_HUNT,
        repository,
        default_radius=config.proximity_threshold,
        max_accuracy=config.max_gps_accuracy,
    )
    return HuntService(
        hunt_manager,
        LocationService(gps_provider or PlyerGpsProvider(), config.gps_update_interval),
        CameraManager(camera_provider, storage),
        UploadService(repository, api_client, storage),
        **service_options,
    )
