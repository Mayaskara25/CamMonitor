from dataclasses import dataclass
import numpy as np
from ultralytics import YOLO

@dataclass
class TrackedObject:
    track_id: int
    bbox: tuple[int, int, int, int]  # x1, y1, x2, y2
    confidence: float
    label: str
    centroid: tuple[int, int]

class ByteTracker:
    def __init__(self, model_or_path: YOLO | str = "yolo11n.pt", confidence: float = 0.25, device: str = "cpu", iou: float = 0.45):
        if isinstance(model_or_path, str):
            self.model = YOLO(model_or_path)
        else:
            self.model = model_or_path
        self.confidence = confidence
        self.device = device
        self.iou = iou
        self.class_names = self.model.names

    def update(self, frame: np.ndarray) -> list[TrackedObject]:
        results = self.model.track(
            source=frame,
            persist=True,
            tracker="bytetrack.yaml",
            conf=self.confidence,
            iou=self.iou,
            device=self.device,
            classes=[0],
            verbose=False
        )
        
        tracked_objects = []
        if not results:
            return tracked_objects
            
        result = results[0]
        boxes = result.boxes
        if boxes is None:
            return tracked_objects
        if hasattr(boxes, "id") and boxes.id is None:
            return tracked_objects
            
        for box in boxes:
            if box.id is None:
                continue
            xyxy_val = box.xyxy[0]
            xyxy = xyxy_val.cpu().numpy() if hasattr(xyxy_val, "cpu") else np.array(xyxy_val)
            x1, y1, x2, y2 = map(int, xyxy)
            
            conf_val = box.conf[0]
            conf = float(conf_val.cpu().numpy()) if hasattr(conf_val, "cpu") else float(conf_val)
            
            cls_val = box.cls[0]
            cls = int(cls_val.cpu().numpy()) if hasattr(cls_val, "cpu") else int(cls_val)
            
            label = self.class_names.get(cls, str(cls))
            
            track_id_val = box.id[0]
            track_id = int(track_id_val.cpu().numpy()) if hasattr(track_id_val, "cpu") else int(track_id_val)
            
            centroid = ((x1 + x2) // 2, (y1 + y2) // 2)
            
            tracked_objects.append(TrackedObject(
                track_id=track_id,
                bbox=(x1, y1, x2, y2),
                confidence=conf,
                label=label,
                centroid=centroid
            ))
            
        return tracked_objects
