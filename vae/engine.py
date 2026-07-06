import yaml
import os
import logging
from typing import Optional

from vae.store.event_store import EventStore
from vae.pipeline import CameraPipeline
from vae.input.webcam import WebcamSource
from vae.input.file import FileSource
from vae.input.rtsp import RTSPSource

logger = logging.getLogger("vae.engine")

class AnalyticsEngine:
    def __init__(self, config_path: str = None):
        self.config_path = config_path or os.getenv("CAMERA_CONFIG", "config/cameras.yaml")
        db_path = os.getenv("DB_PATH", "events.db")
        self._store = EventStore(db_path)
        self.pipelines = {}
        self._cameras_cfg: list[dict] = []

    @property
    def store(self) -> EventStore:
        return self._store

    async def start(self) -> None:
        await self._store.init_db()

        if not os.path.exists(self.config_path):
            logger.error(f"Configuration file not found: {self.config_path}")
            return

        with open(self.config_path, 'r') as f:
            config = yaml.safe_load(f)

        cameras_cfg = config.get("cameras", [])
        self._cameras_cfg = cameras_cfg
        for cam_cfg in cameras_cfg:
            camera_id = cam_cfg["id"]
            enabled = cam_cfg.get("enabled", True)
            if not enabled:
                logger.info(f"Camera {camera_id} is disabled. Skipping.")
                continue
                
            source_type = cam_cfg.get("source_type")
            source_value = cam_cfg.get("source_value")
            
            try:
                if source_type == "webcam":
                    source = WebcamSource(camera_id, int(source_value))
                elif source_type == "file":
                    source = FileSource(camera_id, str(source_value))
                elif source_type == "rtsp":
                    source = RTSPSource(camera_id, str(source_value))
                else:
                    logger.error(f"Unknown source type '{source_type}' for camera {camera_id}")
                    continue
                    
                pipeline = CameraPipeline(cam_cfg, source, self._store)
                self.pipelines[camera_id] = pipeline
                await pipeline.start()
            except Exception as e:
                logger.error(f"Failed to start pipeline for camera {camera_id}: {e}", exc_info=True)

    async def stop(self) -> None:
        for camera_id, pipeline in list(self.pipelines.items()):
            try:
                await pipeline.stop()
            except Exception as e:
                logger.error(f"Error stopping pipeline for camera {camera_id}: {e}")
        self.pipelines.clear()

    def get_pipeline(self, camera_id: str) -> Optional[CameraPipeline]:
        return self.pipelines.get(camera_id)

    def get_camera_config(self, camera_id: str) -> Optional[dict]:
        return next((c for c in self._cameras_cfg if c["id"] == camera_id), None)

    @property
    def cameras_config(self) -> list[dict]:
        return self._cameras_cfg
