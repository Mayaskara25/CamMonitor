import pytest
from fastapi.testclient import TestClient
import os
import yaml
from unittest.mock import patch

from vae.api.app import create_app

CAMERA_YAML_PATH = "tests/test_cameras.yaml"


@pytest.fixture
def empty_config():
    os.makedirs("tests", exist_ok=True)
    with open(CAMERA_YAML_PATH, "w") as f:
        yaml.dump({"cameras": []}, f)

    yield

    if os.path.exists(CAMERA_YAML_PATH):
        os.remove(CAMERA_YAML_PATH)
    if os.path.exists("test_events.db"):
        try:
            os.remove("test_events.db")
        except Exception:
            pass


CAMERA_BODY = {
    "id": "cam_write_test",
    "name": "Write API Camera",
    "source_type": "file",
    "source_value": "dummy.mp4",
    "enabled": True,
    "zones": [
        {"id": "zone_a", "name": "Zone A", "polygon": [[0, 0], [10, 0], [10, 10], [0, 10]]}
    ],
    "rules": [
        {"type": "zone_enter", "zone_id": "zone_a"}
    ],
}


@patch("vae.tracking.tracker.YOLO")
def test_camera_crud_and_reload(mock_yolo_class, empty_config):
    app = create_app()
    with TestClient(app) as client:
        # Create
        response = client.post("/api/v1/cameras", json=CAMERA_BODY)
        assert response.status_code == 201
        result = response.json()
        assert "cam_write_test" in result["applied"]
        assert result["errors"] == []

        # Creating the same id again is a conflict
        response = client.post("/api/v1/cameras", json=CAMERA_BODY)
        assert response.status_code == 409

        # Detail includes zones/rules
        response = client.get("/api/v1/cameras/cam_write_test")
        assert response.status_code == 200
        detail = response.json()
        assert detail["zones"][0]["id"] == "zone_a"
        assert detail["rules"][0]["type"] == "zone_enter"

        # List includes it too
        response = client.get("/api/v1/cameras")
        assert any(c["id"] == "cam_write_test" for c in response.json())

        # Update: change the zone polygon
        updated_body = {
            **CAMERA_BODY,
            "zones": [
                {"id": "zone_a", "name": "Zone A (moved)", "polygon": [[5, 5], [20, 5], [20, 20], [5, 20]]}
            ],
        }
        response = client.put("/api/v1/cameras/cam_write_test", json=updated_body)
        assert response.status_code == 200

        response = client.get("/api/v1/cameras/cam_write_test")
        assert response.json()["zones"][0]["name"] == "Zone A (moved)"
        assert response.json()["zones"][0]["polygon"] == [[5, 5], [20, 5], [20, 20], [5, 20]]

        # Update with mismatched id in body is rejected
        response = client.put("/api/v1/cameras/cam_write_test", json={**CAMERA_BODY, "id": "someone_else"})
        assert response.status_code == 400

        # Update on unknown camera is 404 (body id matches the URL so this
        # actually reaches the not-found check, not the id-mismatch check)
        response = client.put(
            "/api/v1/cameras/does_not_exist",
            json={**CAMERA_BODY, "id": "does_not_exist"},
        )
        assert response.status_code == 404

        # Config change persisted to disk - reread the YAML file directly
        with open(CAMERA_YAML_PATH) as f:
            persisted = yaml.safe_load(f)
        persisted_cam = next(c for c in persisted["cameras"] if c["id"] == "cam_write_test")
        assert persisted_cam["zones"][0]["name"] == "Zone A (moved)"

        # An invalid update is rejected outright (400) and doesn't get persisted
        invalid_body = {**CAMERA_BODY, "zones": [{"id": "zone_a", "name": "Too small", "polygon": [[0, 0], [1, 1]]}]}
        response = client.put("/api/v1/cameras/cam_write_test", json=invalid_body)
        assert response.status_code == 400

        response = client.get("/api/v1/cameras/cam_write_test")
        assert response.json()["zones"][0]["name"] == "Zone A (moved)"  # unchanged

        # Manually edit the YAML out-of-band, then reload
        with open(CAMERA_YAML_PATH) as f:
            on_disk = yaml.safe_load(f)
        on_disk["cameras"].append({
            "id": "cam_manual",
            "name": "Manually Added",
            "source_type": "file",
            "source_value": "dummy2.mp4",
            "enabled": True,
            "zones": [],
            "rules": [],
        })
        with open(CAMERA_YAML_PATH, "w") as f:
            yaml.dump(on_disk, f)

        response = client.post("/api/v1/config/reload")
        assert response.status_code == 200
        assert "cam_manual" in response.json()["applied"]

        response = client.get("/api/v1/cameras/cam_manual")
        assert response.status_code == 200

        # Delete
        response = client.delete("/api/v1/cameras/cam_write_test")
        assert response.status_code == 204

        response = client.get("/api/v1/cameras/cam_write_test")
        assert response.status_code == 404

        # Deleting again is 404
        response = client.delete("/api/v1/cameras/cam_write_test")
        assert response.status_code == 404


@patch("vae.tracking.tracker.YOLO")
def test_mutating_routes_require_api_key_when_configured(mock_yolo_class, empty_config, monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", "test-secret")
    app = create_app()
    with TestClient(app) as client:
        # No header -> 401
        response = client.post("/api/v1/cameras", json=CAMERA_BODY)
        assert response.status_code == 401

        # Wrong header -> 401
        response = client.post("/api/v1/cameras", json=CAMERA_BODY, headers={"X-API-Key": "nope"})
        assert response.status_code == 401

        # Correct header -> succeeds
        response = client.post("/api/v1/cameras", json=CAMERA_BODY, headers={"X-API-Key": "test-secret"})
        assert response.status_code == 201

        # Read endpoints stay open regardless of the key
        response = client.get("/api/v1/cameras")
        assert response.status_code == 200

        # Start/stop are gated too
        response = client.post("/api/v1/cameras/cam_write_test/start")
        assert response.status_code == 401
        response = client.post("/api/v1/cameras/cam_write_test/start", headers={"X-API-Key": "test-secret"})
        assert response.status_code == 200
