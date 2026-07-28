import yaml
import os
import asyncio
import tempfile
import logging
from dataclasses import dataclass, field
from typing import Optional

from vae.store.event_store import EventStore
from vae.pipeline import CameraPipeline
from vae.input.factory import create_source
from vae.config_validator import validate_camera_config, ConfigValidationError

logger = logging.getLogger("vae.engine")

_PIPELINE_STOP_TIMEOUT_SECONDS = 5


@dataclass
class ReconcileOutcome:
    applied: list[str] = field(default_factory=list)
    errors: list[tuple[str, str]] = field(default_factory=list)  # (camera_id, message)


class AnalyticsEngine:
    def __init__(self, config_path: str = None):
        self.config_path = config_path or os.getenv("CAMERA_CONFIG", "config/cameras.yaml")
        db_path = os.getenv("DB_PATH", "events.db")
        self._store = EventStore(db_path)
        self.pipelines = {}
        self._cameras_cfg: list[dict] = []
        self._config_lock = asyncio.Lock()

    @property
    def store(self) -> EventStore:
        return self._store

    async def start(self) -> None:
        await self._store.init_db()

        if not os.path.exists(self.config_path):
            logger.error(f"Configuration file not found: {self.config_path}")
            return

        with open(self.config_path, 'r') as f:
            config = yaml.safe_load(f) or {}

        cameras_cfg = config.get("cameras", [])
        outcome = await self.reconcile(cameras_cfg)
        for camera_id, error in outcome.errors:
            logger.error(f"Invalid configuration for camera {camera_id}: {error}")

    async def stop(self) -> None:
        for camera_id in list(self.pipelines.keys()):
            await self._stop_pipeline_safely(camera_id)
        await self._store.close()

    async def _stop_pipeline_safely(self, camera_id: str) -> None:
        pipeline = self.pipelines.pop(camera_id, None)
        if pipeline is None:
            return
        try:
            await asyncio.wait_for(pipeline.stop(), timeout=_PIPELINE_STOP_TIMEOUT_SECONDS)
        except asyncio.TimeoutError:
            logger.error(
                f"Timed out stopping pipeline for camera {camera_id} after "
                f"{_PIPELINE_STOP_TIMEOUT_SECONDS}s; abandoning its thread"
            )
        except Exception as e:
            logger.error(f"Error stopping pipeline for camera {camera_id}: {e}")

    async def reconcile(self, new_cameras_cfg: list[dict]) -> ReconcileOutcome:
        """Public, lock-guarded entrypoint. Diffs new_cameras_cfg against the
        current config and starts/stops/restarts only what changed."""
        async with self._config_lock:
            return await self._reconcile_locked(new_cameras_cfg)

    async def _reconcile_locked(self, new_cameras_cfg: list[dict]) -> ReconcileOutcome:
        applied: list[str] = []
        errors: list[tuple[str, str]] = []

        old_by_id = {c["id"]: c for c in self._cameras_cfg if c.get("id")}
        new_by_id: dict[str, dict] = {}
        for cam_cfg in new_cameras_cfg:
            camera_id = cam_cfg.get("id")
            if not camera_id:
                errors.append(("<unknown>", "Camera entry is missing required field 'id'"))
                continue
            new_by_id[camera_id] = cam_cfg

        # Stop pipelines for cameras that no longer exist in the new list.
        for camera_id in list(self.pipelines.keys()):
            if camera_id not in new_by_id:
                await self._stop_pipeline_safely(camera_id)

        for camera_id, cam_cfg in new_by_id.items():
            try:
                validate_camera_config(cam_cfg)
            except ConfigValidationError as e:
                errors.append((camera_id, str(e)))
                if camera_id in self.pipelines:
                    await self._stop_pipeline_safely(camera_id)
                continue

            enabled = cam_cfg.get("enabled", True)
            old_cfg = old_by_id.get(camera_id)
            config_changed = old_cfg != cam_cfg
            existing_pipeline = self.pipelines.get(camera_id)
            currently_running = existing_pipeline is not None and existing_pipeline.running

            if not enabled:
                if existing_pipeline is not None:
                    await self._stop_pipeline_safely(camera_id)
                applied.append(camera_id)
                continue

            if currently_running and not config_changed:
                applied.append(camera_id)
                continue

            if existing_pipeline is not None:
                # Either the config changed, or the old pipeline already died
                # (e.g. its source failed to open) - clear it before retrying.
                await self._stop_pipeline_safely(camera_id)

            try:
                source = create_source(camera_id, cam_cfg.get("source_type"), cam_cfg.get("source_value"))
                pipeline = CameraPipeline(cam_cfg, source, self._store)
                self.pipelines[camera_id] = pipeline
                await pipeline.start()
                applied.append(camera_id)
            except Exception as e:
                errors.append((camera_id, f"Failed to start pipeline: {e}"))
                logger.error(f"Failed to start pipeline for camera {camera_id}: {e}", exc_info=True)

        self._cameras_cfg = new_cameras_cfg
        return ReconcileOutcome(applied=applied, errors=errors)

    def persist_config(self) -> None:
        directory = os.path.dirname(os.path.abspath(self.config_path)) or "."
        fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".cameras_", suffix=".yaml.tmp")
        try:
            with os.fdopen(fd, "w") as f:
                yaml.safe_dump({"cameras": self._cameras_cfg}, f, sort_keys=False)
            os.replace(tmp_path, self.config_path)
        except Exception:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            raise

    async def create_camera(self, cam_cfg: dict) -> ReconcileOutcome:
        # Validated up front, outside the batch-tolerant reconcile path: a
        # single-camera write should be rejected outright on bad input, not
        # merged into persisted config with an error attached to it.
        validate_camera_config(cam_cfg)
        async with self._config_lock:
            camera_id = cam_cfg.get("id")
            if any(c.get("id") == camera_id for c in self._cameras_cfg):
                raise ValueError(f"Camera '{camera_id}' already exists")
            new_cfg = self._cameras_cfg + [cam_cfg]
            outcome = await self._reconcile_locked(new_cfg)
            self.persist_config()
            return outcome

    async def update_camera(self, camera_id: str, cam_cfg: dict) -> ReconcileOutcome:
        validate_camera_config(cam_cfg)
        async with self._config_lock:
            if not any(c.get("id") == camera_id for c in self._cameras_cfg):
                raise KeyError(f"Camera '{camera_id}' not found")
            new_cfg = [cam_cfg if c.get("id") == camera_id else c for c in self._cameras_cfg]
            outcome = await self._reconcile_locked(new_cfg)
            self.persist_config()
            return outcome

    async def delete_camera(self, camera_id: str) -> None:
        async with self._config_lock:
            if not any(c.get("id") == camera_id for c in self._cameras_cfg):
                raise KeyError(f"Camera '{camera_id}' not found")
            new_cfg = [c for c in self._cameras_cfg if c.get("id") != camera_id]
            await self._reconcile_locked(new_cfg)
            self.persist_config()

    async def reload_from_disk(self) -> ReconcileOutcome:
        async with self._config_lock:
            if not os.path.exists(self.config_path):
                raise FileNotFoundError(f"Configuration file not found: {self.config_path}")
            with open(self.config_path, 'r') as f:
                config = yaml.safe_load(f) or {}
            cameras_cfg = config.get("cameras", [])
            return await self._reconcile_locked(cameras_cfg)

    def get_pipeline(self, camera_id: str) -> Optional[CameraPipeline]:
        return self.pipelines.get(camera_id)

    def get_camera_config(self, camera_id: str) -> Optional[dict]:
        return next((c for c in self._cameras_cfg if c["id"] == camera_id), None)

    @property
    def cameras_config(self) -> list[dict]:
        return self._cameras_cfg
