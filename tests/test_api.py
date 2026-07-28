import pytest
from fastapi.testclient import TestClient
import os
import yaml
import asyncio
from unittest.mock import patch

from vae.api.app import create_app
from vae.rules.rule_engine import Event

@pytest.fixture(scope="module")
def test_config():
    config = {
        "cameras": [
            {
                "id": "cam_test",
                "name": "Test Camera",
                "source_type": "file",
                "source_value": "dummy.mp4",
                "enabled": True,
                "zones": [
                    {
                        "id": "zone_test",
                        "name": "Test Zone",
                        "polygon": [[0, 0], [10, 0], [10, 10], [0, 10]]
                    }
                ],
                "rules": [
                    {"type": "zone_enter", "zone_id": "zone_test"}
                ]
            }
        ]
    }
    
    os.makedirs("tests", exist_ok=True)
    with open("tests/test_cameras.yaml", "w") as f:
        yaml.dump(config, f)
        
    yield
    
    if os.path.exists("tests/test_cameras.yaml"):
        os.remove("tests/test_cameras.yaml")
    if os.path.exists("test_events.db"):
        try:
            os.remove("test_events.db")
        except Exception:
            pass

@patch("vae.tracking.tracker.YOLO")
def test_api_endpoints(mock_yolo_class, test_config):
    app = create_app()
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
        
        response = client.get("/api/v1/cameras")
        assert response.status_code == 200
        cameras = response.json()
        assert len(cameras) == 1
        assert cameras[0]["id"] == "cam_test"
        assert cameras[0]["is_running"] is False
        
        response = client.get("/api/v1/events")
        assert response.status_code == 200
        assert response.json() == []
        
        engine = app.state.engine
        
        event = Event(
            camera_id="cam_test",
            event_type="zone_enter",
            person_id=99,
            zone_id="zone_test",
            zone_name="Test Zone",
            timestamp="2026-07-04T22:00:00Z"
        )
        
        loop = asyncio.get_event_loop()
        loop.run_until_complete(engine.store.init_db())
        loop.run_until_complete(engine.store.insert(event))
        
        response = client.get("/api/v1/events")
        assert response.status_code == 200
        events_list = response.json()
        assert len(events_list) == 1
        assert events_list[0]["camera_id"] == "cam_test"
        assert events_list[0]["event"] == "zone_enter"
        assert events_list[0]["person_id"] == 99

        event_id = events_list[0]["id"]
        response = client.get(f"/api/v1/events/{event_id}")
        assert response.status_code == 200
        assert response.json()["id"] == event_id

        response = client.get("/api/v1/events/999999")
        assert response.status_code == 404

        response = client.post("/api/v1/cameras/does_not_exist/start")
        assert response.status_code == 404

        # cam_test's source (dummy.mp4) doesn't exist, so the pipeline thread
        # fails to open it almost immediately - only the request/response
        # contract is asserted here, not the exact running state (racy).
        response = client.post("/api/v1/cameras/cam_test/start")
        assert response.status_code == 200
        assert response.json()["status"] in ("started", "already running")

        response = client.post("/api/v1/cameras/cam_test/stop")
        assert response.status_code == 200
        assert response.json()["status"] in ("stopped", "not running")
