# Schnitzeljagd - Scavenger Hunt Mobile App

A location-based scavenger hunt through the city centre of Hannover, built with Python and Kivy.
Walk to a checkpoint, take a photo there, and collect points.

## Status

This is an MVP: one built-in hunt, usable offline, without a backend.

### Implemented

- One hunt with three checkpoints (Marktkirche, Aegidienkirche, Neues Rathaus)
- OpenStreetMap map with checkpoints and your position
- Location check on the WGS-84 ellipsoid, rejecting imprecise or outdated GPS fixes
- Photo capture, rotation, compression, EXIF removal and thumbnails
- Progress, photos and the upload queue survive restarts (SQLite)
- Upload queue with backoff and manual retry; an HTTP client for a provisional API

### Not yet implemented

- **A backend.** Without `API_BASE_URL`, photos stay on the device and are shown as not uploaded.
  The API contract in [ARCHITECTURE.md](ARCHITECTURE.md) has never run against a real server.
- Login screen, leaderboard, downloading hunts, syncing progress
- Multiple hunts, deleting photos, settings screen
- CI (formatting, linting, tests, Android build)
- iOS build

### Not yet verified

The Android build configuration has never been built, and the Android GPS and camera adapters
have not been run on a device. Work through the
[device test checklist](docs/device-testing.md) before relying on them.

## Requirements

- Python 3.10 to 3.13
- Android 10 or later for the mobile app

## Running on a desktop

```bash
git clone https://github.com/fahoel/schnitzeljagd.git
cd schnitzeljagd
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Desktops have no GPS or camera support here, so the app reports both as unavailable. Map,
gallery and progress work. The tests use fake providers to exercise the whole capture flow.

## Building for Android

On Linux or WSL, with the
[Buildozer prerequisites](https://buildozer.readthedocs.io/en/latest/installation.html):

```bash
pip install buildozer==1.6.0 cython==3.0.12
buildozer -v android debug
```

The APK is written to `bin/`.

## Configuration

Copy `.env.example` to `.env`. All settings are optional, and environment variables override the
file. `.env` is read once at startup and is not packaged into the APK, so the Android build
currently always runs with the defaults.

| Variable | Default | Meaning |
| --- | --- | --- |
| `API_BASE_URL` | empty | Backend URL (`https://`, or `http://localhost`) |
| `API_KEY` | empty | Sent as `X-API-Key` |
| `DEFAULT_LATITUDE`, `DEFAULT_LONGITUDE`, `DEFAULT_ZOOM` | Hannover, 14 | Initial map view |
| `PHOTO_STORAGE_DIR` | `photos` | Relative to the app's data directory |
| `PHOTO_QUALITY` | 85 | JPEG quality, 1-100 |
| `PROXIMITY_THRESHOLD` | 50 | Radius in metres for checkpoints without their own |
| `MAX_GPS_ACCURACY` | 50 | Worst accepted GPS accuracy in metres |
| `GPS_UPDATE_INTERVAL` | 5 | Seconds between position updates |

## Development

```bash
pytest            # on headless Linux: xvfb-run -a pytest
black .
flake8
```

## Project structure

```
main.py             Entry point
buildozer.spec      Android packaging
src/
  models.py         Typed domain models
  services/         Application layer used by the screens
  ui/               Screens
  map/              GPS provider and location service
  camera/           Camera providers and photo files
  utils/            Hunt rules, geodesy, repository, API client, configuration
  bootstrap.py      Wires everything together
tests/              Unit, integration and UI tests with fake providers
```

See [ARCHITECTURE.md](ARCHITECTURE.md), [CONTRIBUTING.md](CONTRIBUTING.md) and the roadmap in
[NEXT_STEPS.md](NEXT_STEPS.md).

## License

This project is licensed under the MIT License - see the LICENSE file for details.

Map data © OpenStreetMap contributors.
