import cv2
import numpy as np
import re
import time
import os
import logging
from vae.input.source import FrameSource

logger = logging.getLogger("vae.input.rtsp")

# Set FFmpeg options at module import time (once), not on every open() call.
# This avoids global environ mutations on reconnect and allows user override via .env.
if "OPENCV_FFMPEG_CAPTURE_OPTIONS" not in os.environ:
    os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;udp|rtsp_flags;low_delay"

_INITIAL_BACKOFF_SECONDS = 1.0
_MAX_BACKOFF_SECONDS = 30.0


def _mask_credentials(url: str) -> str:
    return re.sub(r'://([^:/@]+):([^@/]+)@', r'://\1:***@', url)


class RTSPSource(FrameSource):
    def __init__(self, camera_id: str, rtsp_url: str):
        self._camera_id = camera_id
        self._rtsp_url = rtsp_url
        self._cap = None
        self._backoff_seconds = _INITIAL_BACKOFF_SECONDS
        self._stop_event = None

    def set_stop_event(self, stop_event) -> None:
        self._stop_event = stop_event

    def open(self) -> None:
        if self._cap is not None:
            self.release()

        self._cap = cv2.VideoCapture(self._rtsp_url)
        if not self._cap.isOpened():
            raise RuntimeError(
                f"Failed to open RTSP stream {_mask_credentials(self._rtsp_url)} for camera {self._camera_id}"
            )
        self._backoff_seconds = _INITIAL_BACKOFF_SECONDS

    def read(self) -> tuple[bool, np.ndarray]:
        if self._cap is None or not self._cap.isOpened():
            return False, np.empty((0, 0, 3), dtype=np.uint8)

        ret, frame = self._cap.read()
        if not ret:
            if self._stop_event is not None and self._stop_event.wait(timeout=self._backoff_seconds):
                # Stop was requested while waiting to reconnect - bail out
                # immediately instead of attempting another open().
                return False, frame
            elif self._stop_event is None:
                time.sleep(self._backoff_seconds)
            try:
                self.open()
            except Exception as e:
                logger.error(
                    f"RTSP reconnect failed for camera {self._camera_id} "
                    f"(retrying in {self._backoff_seconds:.0f}s): {e}"
                )
                self._backoff_seconds = min(self._backoff_seconds * 2, _MAX_BACKOFF_SECONDS)
        return ret, frame

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    @property
    def camera_id(self) -> str:
        return self._camera_id
