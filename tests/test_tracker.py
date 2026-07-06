from unittest.mock import MagicMock, patch
import numpy as np
from vae.tracking.tracker import ByteTracker

@patch("vae.tracking.tracker.YOLO")
def test_byte_tracker(mock_yolo_class):
    mock_names = {0: "person"}
    
    mock_box = MagicMock()
    mock_box.id = [np.array(42)]
    mock_box.xyxy = [np.array([50.0, 60.0, 150.0, 160.0])]
    mock_box.conf = [np.array(0.95)]
    mock_box.cls = [np.array(0)]
    
    mock_result = MagicMock()
    mock_result.boxes = [mock_box]
    
    mock_yolo_instance = MagicMock()
    mock_yolo_instance.names = mock_names
    mock_yolo_instance.track.return_value = [mock_result]
    mock_yolo_class.return_value = mock_yolo_instance
    
    tracker = ByteTracker(model_or_path="dummy.pt", confidence=0.5, device="cpu")
    
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    tracked_objs = tracker.update(dummy_frame)
    
    assert len(tracked_objs) == 1
    assert tracked_objs[0].track_id == 42
    assert tracked_objs[0].bbox == (50, 60, 150, 160)
    assert tracked_objs[0].confidence == 0.95
    assert tracked_objs[0].label == "person"
    assert tracked_objs[0].centroid == (100, 110)
    
    mock_yolo_instance.track.assert_called_once()
    _, kwargs = mock_yolo_instance.track.call_args
    assert kwargs["classes"] == [0]
    assert kwargs["tracker"] == "bytetrack.yaml"
