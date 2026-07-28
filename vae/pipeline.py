import asyncio
import cv2
import numpy as np
import logging
import os
from datetime import datetime, timezone
import threading
import time
from typing import Optional
from concurrent.futures import Future

from vae.input.source import FrameSource
from vae.tracking.tracker import ByteTracker, TrackedObject
from vae.zones.zone_manager import ZoneManager, ZoneConfig
from vae.rules.rule_engine import RuleEngine, RuleConfig
from vae.store.event_store import EventStore

logger = logging.getLogger("vae.pipeline")

class CameraPipeline:
    def __init__(self, camera_cfg: dict, source: FrameSource, store: EventStore):
        self.camera_cfg = camera_cfg
        self.camera_id = camera_cfg["id"]
        self.camera_name = camera_cfg.get("name", self.camera_id)
        self.source = source
        self.store = store
        
        zones_cfg = camera_cfg.get("zones", [])
        self.zone_configs = [
            ZoneConfig(id=z["id"], name=z["name"], polygon=z["polygon"])
            for z in zones_cfg
        ]
        self.zone_manager = ZoneManager(self.zone_configs)
        
        zone_id_to_name = {z.id: z.name for z in self.zone_configs}
        
        rules_cfg = camera_cfg.get("rules", [])
        self.rule_configs = [
            RuleConfig(
                type=r["type"],
                zone_id=r["zone_id"],
                threshold_seconds=float(r.get("threshold_seconds", 30.0))
            )
            for r in rules_cfg
        ]
        self.rule_engine = RuleEngine(self.rule_configs, zone_id_to_name)

        model_path = os.getenv("YOLO_MODEL", "yolo11n.pt")
        conf = float(os.getenv("YOLO_CONFIDENCE", "0.4"))
        iou = float(os.getenv("YOLO_IOU", "0.45"))
        device = os.getenv("YOLO_DEVICE", "cpu")
        self.tracker = ByteTracker(model_or_path=model_path, confidence=conf, iou=iou, device=device)

        self._running_event = threading.Event()
        self._stop_event = threading.Event()
        self.source.set_stop_event(self._stop_event)
        self._thread = None
        self._latest_annotated_frame_bytes = None
        self._frame_lock = threading.Lock()
        self._loop = None

    @property
    def running(self) -> bool:
        return self._running_event.is_set()

    async def start(self) -> None:
        if self.running:
            return
        self._stop_event.clear()
        self._running_event.set()
        self._loop = asyncio.get_running_loop()

        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info(f"Started pipeline for camera {self.camera_id}")

    async def stop(self) -> None:
        if not self.running:
            return
        self._running_event.clear()
        self._stop_event.set()
        if self._thread:
            await asyncio.to_thread(self._thread.join)
            self._thread = None
        logger.info(f"Stopped pipeline for camera {self.camera_id}")

    def get_latest_frame(self) -> Optional[bytes]:
        with self._frame_lock:
            return self._latest_annotated_frame_bytes

    def _log_insert_failure(self, future: Future) -> None:
        exc = future.exception()
        if exc is not None:
            logger.error(f"Failed to persist event for camera {self.camera_id}: {exc}", exc_info=exc)

    def _run_loop(self) -> None:
        try:
            self.source.open()
        except Exception as e:
            logger.error(f"Failed to open source for camera {self.camera_id}: {e}")
            self._running_event.clear()
            return
            
        while self.running:
            try:
                ret, frame = self.source.read()
                if not ret or frame is None or frame.size == 0:
                    if self.camera_cfg.get("source_type") == "file":
                        logger.info(f"Video file source finished for camera {self.camera_id}")
                        break
                    time.sleep(0.1)
                    continue
                
                timestamp = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
                
                tracked_objects = self.tracker.update(frame)
                
                zone_map = {}
                for obj in tracked_objects:
                    assigned_zones = self.zone_manager.get_zones_for_object(obj)
                    zone_map[obj.track_id] = assigned_zones
                    
                events = self.rule_engine.process(self.camera_id, tracked_objects, zone_map, timestamp)

                if events and self._loop and self._loop.is_running():
                    for event in events:
                        future = asyncio.run_coroutine_threadsafe(
                            self.store.insert(event),
                            self._loop
                        )
                        future.add_done_callback(self._log_insert_failure)

                annotated_frame = self._annotate_frame(frame, tracked_objects, zone_map)
                
                ret_encode, jpeg_bytes = cv2.imencode(".jpg", annotated_frame)
                if ret_encode:
                    with self._frame_lock:
                        self._latest_annotated_frame_bytes = jpeg_bytes.tobytes()
                        
            except Exception as e:
                logger.error(f"Error in frame processing loop for camera {self.camera_id}: {e}", exc_info=True)
                time.sleep(0.1)
                
        try:
            self.source.release()
        except Exception as e:
            logger.error(f"Error releasing source for camera {self.camera_id}: {e}")

    def _annotate_frame(self, frame: np.ndarray, tracked_objects: list[TrackedObject], zone_map: dict[int, list[str]]) -> np.ndarray:
        draw_frame = frame.copy()

        for zone in self.zone_configs:
            if not zone.polygon:
                continue
            poly_points = np.array(zone.polygon, dtype=np.int32)
            poly_points = poly_points.reshape((-1, 1, 2))

            is_occupied = any(zone.id in zone_map.get(obj.track_id, []) for obj in tracked_objects)

            color = (0, 0, 255) if is_occupied else (0, 255, 0)
            
            overlay = draw_frame.copy()
            cv2.fillPoly(overlay, [poly_points], color)
            cv2.addWeighted(overlay, 0.15, draw_frame, 0.85, 0, draw_frame)
            cv2.polylines(draw_frame, [poly_points], isClosed=True, color=color, thickness=2)
            
            if len(zone.polygon) > 0:
                lx, ly = zone.polygon[0]
                cv2.putText(draw_frame, zone.name, (lx, max(ly - 10, 20)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                            
        for obj in tracked_objects:
            x1, y1, x2, y2 = obj.bbox
            track_id = obj.track_id
            
            cv2.rectangle(draw_frame, (x1, y1), (x2, y2), (255, 255, 0), 2)
            
            cx, cy = obj.centroid
            cv2.circle(draw_frame, (cx, cy), 4, (0, 0, 255), -1)
            
            label_text = f"ID:{track_id} {obj.label} ({obj.confidence:.2f})"
            cv2.putText(draw_frame, label_text, (x1, max(y1 - 10, 20)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 2)
                        
        return draw_frame
