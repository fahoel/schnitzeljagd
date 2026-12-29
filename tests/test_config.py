import pytest

from src.utils.config import Config


def test_env_file_is_read_at_load_time_and_environment_wins(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("API_BASE_URL=https://file.test\nPROXIMITY_THRESHOLD=75\n")

    config = Config.load(str(env_file), environ={"API_BASE_URL": "https://env.test"})

    assert config.api_base_url == "https://env.test"
    assert config.proximity_threshold == 75


@pytest.mark.parametrize(
    "environ", [{"PHOTO_QUALITY": "high"}, {"PHOTO_QUALITY": "0"}, {"DEFAULT_LATITUDE": "200"}]
)
def test_invalid_values_fail_at_startup(tmp_path, environ):
    with pytest.raises(ValueError):
        Config.load(str(tmp_path / "missing"), environ=environ)
