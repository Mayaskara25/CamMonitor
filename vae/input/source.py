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
