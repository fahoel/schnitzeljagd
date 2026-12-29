"""
Camera Providers

A provider writes one picture to a given path and then calls on_done(error) on the
Kivy main thread, with error None on success.
"""

import os
import shutil
import uuid
from typing import Callable, Optional

from kivy.clock import mainthread
from kivy.utils import platform

OnDone = Callable[[Optional[str]], None]


class AndroidCameraProvider:
    """
    The system camera app, writing into a temporary MediaStore entry.

    plyer.camera is not used here: it passes a file:// URI, which Android 7+ rejects.
    Needs Android 10 or later and no permission.
    """

    REQUEST_CODE = 0x5343

    def __init__(self):
        self._pending = None

    def is_available(self) -> bool:
        return True

    def capture(self, destination: str, on_done: OnDone) -> None:
        from android import activity
        from jnius import autoclass, cast

        if self._pending:
            on_done("A capture is already in progress")
            return

        Intent = autoclass("android.content.Intent")
        MediaStore = autoclass("android.provider.MediaStore")
        Images = autoclass("android.provider.MediaStore$Images$Media")
        ContentValues = autoclass("android.content.ContentValues")
        current = autoclass("org.kivy.android.PythonActivity").mActivity

        values = ContentValues()
        values.put("_display_name", f"schnitzeljagd_{uuid.uuid4().hex}.jpg")
        values.put("mime_type", "image/jpeg")
        uri = current.getContentResolver().insert(Images.EXTERNAL_CONTENT_URI, values)
        if uri is None:
            on_done("Could not prepare the photo file")
            return

        intent = Intent(MediaStore.ACTION_IMAGE_CAPTURE)
        intent.putExtra(MediaStore.EXTRA_OUTPUT, cast("android.os.Parcelable", uri))
        intent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION)

        self._pending = (uri, destination, on_done)
        activity.bind(on_activity_result=self._on_activity_result)
        try:
            current.startActivityForResult(intent, self.REQUEST_CODE)
        except Exception:  # ActivityNotFoundException
            self._finish("No camera app found", copy=False)

    def _on_activity_result(self, request_code, result_code, intent):
        if request_code == self.REQUEST_CODE:
            succeeded = result_code == -1  # Activity.RESULT_OK
            self._finish(None if succeeded else "Capture cancelled", copy=succeeded)

    @mainthread
    def _finish(self, error: Optional[str], copy: bool) -> None:
        from android import activity
        from jnius import autoclass

        if not self._pending:
            return
        uri, destination, on_done = self._pending
        self._pending = None
        activity.unbind(on_activity_result=self._on_activity_result)

        resolver = autoclass("org.kivy.android.PythonActivity").mActivity.getContentResolver()
        try:
            if copy:
                descriptor = resolver.openFileDescriptor(uri, "r").detachFd()
                with os.fdopen(descriptor, "rb") as source, open(destination, "wb") as target:
                    shutil.copyfileobj(source, target)
        except Exception as exception:
            error = f"Could not read the photo: {exception}"
        finally:
            resolver.delete(uri, None, None)
        on_done(error)


class PlyerCameraProvider:
    """plyer.camera, used on platforms other than Android."""

    def is_available(self) -> bool:
        return platform == "ios"

    def capture(self, destination: str, on_done: OnDone) -> None:
        from plyer import camera

        finish = mainthread(on_done)

        def on_complete(path):
            finish(None if os.path.exists(path) else "Capture cancelled")
            return False  # True would make plyer delete the file

        camera.take_picture(filename=destination, on_complete=on_complete)
