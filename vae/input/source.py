from abc import ABC, abstractmethod
import numpy as np

class FrameSource(ABC):
    @abstractmethod
    def open(self) -> None:
        """Open the frame source."""
        pass

    @abstractmethod
    def read(self) -> tuple[bool, np.ndarray]:
        """Read a frame. Returns (success, frame)."""
        pass

    @abstractmethod
    def release(self) -> None:
        """Release the frame source."""
        pass

    @property
    @abstractmethod
    def camera_id(self) -> str:
        """Get the camera ID associated with this source."""
        pass

    def set_stop_event(self, stop_event) -> None:
        """Optional hook: sources that sleep/block during read() (e.g. RTSP
        reconnect backoff) can use this threading.Event to bail out early
        when a stop is requested. Default is a no-op for sources that never
        block long enough for it to matter."""
        pass
