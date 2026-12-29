# Architecture

## Layers

```
ui/screens.py                 renders AppState, forwards user actions
        │
services/HuntService          load state, track location, capture, complete, upload
        │
        ├── utils/HuntManager         domain rules: verification, completion, score
        ├── map/LocationService       ── GPS provider    (map/gps_provider.py)
        ├── camera/CameraManager      ── camera provider (camera/providers.py)
        │       └── camera/PhotoStorage   files: compression, thumbnails
        └── services/UploadService    ── utils/APIClient (HTTP)
                                  utils/LocalRepository (SQLite)
```

`bootstrap.create_service()` is the only place that builds these objects. The GPS provider,
camera provider and API client can be passed in, which is how the tests use fakes.

`map/MapManager` is a standalone helper for map state. The app does not use it at the moment.

## Capture flow

1. `HuntManager.verify()` checks the current fix: challenge open, fix at most 60 s old, accuracy
   within `MAX_GPS_ACCURACY`, geodesic distance within the checkpoint radius. Otherwise the camera
   does not open.
2. The camera provider writes a raw picture.
3. `PhotoStorage` rotates, downscales and re-encodes it, drops EXIF data and makes a thumbnail.
4. `LocalRepository` saves the completion, photo metadata and upload task in one transaction,
   using the fix from step 1.
5. `UploadService` sends the queue from a background thread: after a capture, on start and resume,
   and every minute.

Failures are returned as values (`Result`, `ApiResult`) with a message the screens can show.

## Persistence

`schnitzeljagd.db` in the app's data directory holds `completions`, `photos` and `upload_tasks`.
The score is derived from the completions and the hunt definition. `PRAGMA user_version` records
the schema version; add migrations in `utils/repository.py` when the schema changes.

## Sync and conflict policy

The app is local first.

- A completion is never revoked. A future server sync should merge completions as a union.
- Each upload sends the photo id as `Idempotency-Key`. The server must treat a repeat as success.
- Upload tasks are `pending`, `uploaded` or `failed`.
  - Unreachable server, 408, 425, 429 and 5xx: stay pending, with backoff from 30 s up to 1 h.
  - 401 and 403: stay pending; processing stops.
  - Other 4xx, or a missing file: `failed` until the user taps "Retry uploads".
  - Redirects are not followed and never count as success.

## Provisional API contract

No server implements this yet. It exists so the client and its failure handling can be tested.

| Method | Path | Request | Response |
| --- | --- | --- | --- |
| POST | `/v1/auth/login` | `{username, password}` | `{token}` |
| GET | `/v1/hunts` | | list |
| GET | `/v1/hunts/{id}` | | object |
| GET | `/v1/hunts/{id}/leaderboard` | | list |
| PUT | `/v1/hunts/{id}/progress` | `{completed_challenges, score}` | any 2xx |
| POST | `/v1/photos` | multipart `photo`, `challenge_id`, `latitude`, `longitude` | any 2xx |

## Platform notes

- **Camera (Android):** `AndroidCameraProvider` opens the system camera with a temporary MediaStore
  URI and copies the result into app storage. `plyer.camera` is not used on Android because it
  passes a `file://` URI, which Android 7+ rejects. No camera or storage permission is needed.
- **GPS:** `plyer.gps`, with precise location permission on Android. Tracking stops while the app
  is paused.
- **Trust:** location checks run on the device and can be defeated by mock locations. A backend
  that awards anything of value must verify completions itself.
