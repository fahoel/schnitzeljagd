"""
Local Repository

SQLite persistence for challenge completions, photo metadata and the upload queue.
"""

import sqlite3
import time
from contextlib import contextmanager
from typing import Dict, List, Optional, Set

from src.models import Photo, UploadStatus, UploadTask

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS completions (
    hunt_id TEXT NOT NULL,
    challenge_id TEXT NOT NULL,
    completed_at REAL NOT NULL,
    PRIMARY KEY (hunt_id, challenge_id)
);
CREATE TABLE IF NOT EXISTS photos (
    id TEXT PRIMARY KEY,
    hunt_id TEXT NOT NULL,
    challenge_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    thumbnail TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    accuracy REAL,
    taken_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS upload_tasks (
    photo_id TEXT PRIMARY KEY REFERENCES photos(id),
    status TEXT NOT NULL,
    attempts INTEGER NOT NULL,
    next_attempt_at REAL NOT NULL,
    last_error TEXT
);
"""


class LocalRepository:
    """Stores app state. Each call uses its own connection, so it is thread-safe."""

    def __init__(self, path: str):
        self.path = path
        with self._connect() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise RuntimeError(f"Database {path} was created by a newer app version")
            connection.executescript(SCHEMA)
            connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:  # commits on success, rolls back on error
                yield connection
        finally:
            connection.close()

    def completed_ids(self, hunt_id: str) -> Set[str]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT challenge_id FROM completions WHERE hunt_id = ?", (hunt_id,)
            ).fetchall()
        return {row["challenge_id"] for row in rows}

    def add_completion_photo(self, photo: Photo) -> bool:
        """
        Atomically complete a challenge, store its photo and queue the upload.

        Returns:
            False, without storing anything, if the challenge was already completed.
        """
        with self._connect() as connection:
            inserted = connection.execute(
                "INSERT OR IGNORE INTO completions VALUES (?, ?, ?)",
                (photo.hunt_id, photo.challenge_id, time.time()),
            ).rowcount
            if not inserted:
                return False
            connection.execute(
                "INSERT INTO photos VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    photo.id,
                    photo.hunt_id,
                    photo.challenge_id,
                    photo.filename,
                    photo.thumbnail,
                    photo.latitude,
                    photo.longitude,
                    photo.accuracy,
                    photo.taken_at,
                ),
            )
            self._write_task(connection, UploadTask(photo.id))
        return True

    def photos(self) -> List[Photo]:
        """Return all photos, newest first."""
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM photos ORDER BY taken_at DESC").fetchall()
        return [Photo(**dict(row)) for row in rows]

    def get_photo(self, photo_id: str) -> Optional[Photo]:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM photos WHERE id = ?", (photo_id,)).fetchone()
        return Photo(**dict(row)) if row else None

    def upload_tasks(self) -> Dict[str, UploadTask]:
        """Return the upload queue, oldest photo first, keyed by photo id."""
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT upload_tasks.* FROM upload_tasks "
                "JOIN photos ON photos.id = upload_tasks.photo_id ORDER BY photos.taken_at"
            ).fetchall()
        return {
            row["photo_id"]: UploadTask(
                photo_id=row["photo_id"],
                status=UploadStatus(row["status"]),
                attempts=row["attempts"],
                next_attempt_at=row["next_attempt_at"],
                last_error=row["last_error"],
            )
            for row in rows
        }

    def save_upload_task(self, task: UploadTask) -> None:
        with self._connect() as connection:
            self._write_task(connection, task)

    @staticmethod
    def _write_task(connection: sqlite3.Connection, task: UploadTask) -> None:
        connection.execute(
            "INSERT OR REPLACE INTO upload_tasks VALUES (?, ?, ?, ?, ?)",
            (
                task.photo_id,
                task.status.value,
                task.attempts,
                task.next_attempt_at,
                task.last_error,
            ),
        )
