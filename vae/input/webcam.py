import cv2
import numpy as np
from vae.input.source import FrameSource

class WebcamSource(FrameSource):
    def __init__(self, camera_id: str, device_index: int):
        self._camera_id = camera_id
        self._device_index = device_index
        self._cap = None

    def open(self) -> None:
        if self._cap is not None:
            self.release()
        self._cap = cv2.VideoCapture(self._device_index)
        if not self._cap.isOpened():
            raise RuntimeError(f"Failed to open webcam index {self._device_index} for camera {self._camera_id}")

    def read(self) -> tuple[bool, np.ndarray]:
        if self._cap is None or not self._cap.isOpened():
            return False, np.empty((0, 0, 3), dtype=np.uint8)
        return self._cap.read()

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    @property
    def camera_id(self) -> str:
        return self._camera_id
