from vae.input.source import FrameSource
from vae.input.webcam import WebcamSource
from vae.input.file import FileSource
from vae.input.rtsp import RTSPSource

SOURCE_TYPES = ("webcam", "file", "rtsp")


def create_source(camera_id: str, source_type: str, source_value) -> FrameSource:
    if source_type == "webcam":
        return WebcamSource(camera_id, int(source_value))
    elif source_type == "file":
        return FileSource(camera_id, str(source_value))
    elif source_type == "rtsp":
        return RTSPSource(camera_id, str(source_value))
    raise ValueError(f"Unknown source type '{source_type}'")
