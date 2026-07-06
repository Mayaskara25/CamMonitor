import cv2
import numpy as np
import time
import os
import logging
from vae.input.source import FrameSource

logger = logging.getLogger("vae.input.rtsp")

# Set FFmpeg options at module import time (once), not on every open() call.
# This avoids global environ mutations on reconnect and allows user override via .env.
if "OPENCV_FFMPEG_CAPTURE_OPTIONS" not in os.environ:
    os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;udp|rtsp_flags;low_delay"

class RTSPSource(FrameSource):
    def __init__(self, camera_id: str, rtsp_url: str):
        self._camera_id = camera_id
        self._rtsp_url = rtsp_url
        self._cap = None

    def open(self) -> None:
        if self._cap is not None:
            self.release()

        self._cap = cv2.VideoCapture(self._rtsp_url)
        if not self._cap.isOpened():
            raise RuntimeError(f"Failed to open RTSP stream {self._rtsp_url} for camera {self._camera_id}")

    def read(self) -> tuple[bool, np.ndarray]:
        if self._cap is None or not self._cap.isOpened():
            return False, np.empty((0, 0, 3), dtype=np.uint8)

        ret, frame = self._cap.read()
        if not ret:
            time.sleep(1.0)
            try:
                self.open()
            except Exception as e:
                logger.error(f"RTSP reconnect failed for camera {self._camera_id}: {e}")
        return ret, frame

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    @property
    def camera_id(self) -> str:
        return self._camera_id
