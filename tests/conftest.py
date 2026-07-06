import pytest
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("CAMERA_CONFIG", "tests/test_cameras.yaml")
    monkeypatch.setenv("DB_PATH", "test_events.db")
    yield
