from PIL import Image

from src.camera.photo_storage import PhotoStorage


def test_capture_is_rotated_downscaled_and_stripped_of_exif(tmp_path):
    storage = PhotoStorage(str(tmp_path))
    exif = Image.Exif()
    exif[0x0112] = 6  # orientation: rotate 90 degrees
    exif[0x010F] = "SecretCam"
    Image.new("RGB", (3200, 1600)).save(storage.capture_path("p"), "JPEG", exif=exif)

    filename, thumbnail = storage.process_capture("p").value

    with Image.open(storage.path(filename)) as image:
        assert image.size == (800, 1600)
        assert not image.getexif()
    with Image.open(storage.path(thumbnail)) as image:
        assert image.size == (100, 200)
    assert sorted(f.name for f in tmp_path.iterdir()) == ["p.jpg", "p_thumb.jpg"]


def test_corrupt_capture_is_an_error_and_leaves_no_files(tmp_path):
    storage = PhotoStorage(str(tmp_path))
    with open(storage.capture_path("p"), "wb") as capture:
        capture.write(b"not an image")

    assert not storage.process_capture("p").ok
    assert list(tmp_path.iterdir()) == []
