import cv2
import numpy as np
from vae.input.source import FrameSource

class FileSource(FrameSource):
    def __init__(self, camera_id: str, file_path: str):
        self._camera_id = camera_id
        self._file_path = file_path
        self._cap = None

    def open(self) -> None:
        if self._cap is not None:
            self.release()
        self._cap = cv2.VideoCapture(self._file_path)
        if not self._cap.isOpened():
            raise RuntimeError(f"Failed to open video file {self._file_path} for camera {self._camera_id}")

    def read(self) -> tuple[bool, np.ndarray]:
        if self._cap is None or not self._cap.isOpened():
            return False, np.empty((0, 0, 3), dtype=np.uint8)
        ret, frame = self._cap.read()
        return ret, frame

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    @property
    def camera_id(self) -> str:
        return self._camera_id
