import pytest
from vae.config_validator import validate_camera_config, ConfigValidationError

BASE_CAMERA = {
    "id": "cam_01",
    "source_type": "webcam",
    "source_value": 0,
    "zones": [
        {"id": "zone_a", "name": "Zone A", "polygon": [[0, 0], [10, 0], [10, 10]]}
    ],
    "rules": [
        {"type": "zone_enter", "zone_id": "zone_a"}
    ],
}


def test_valid_config_passes():
    validate_camera_config(dict(BASE_CAMERA))


def test_missing_id_rejected():
    cfg = dict(BASE_CAMERA)
    cfg.pop("id")
    with pytest.raises(ConfigValidationError):
        validate_camera_config(cfg)


def test_unknown_source_type_rejected():
    cfg = {**BASE_CAMERA, "source_type": "bluetooth"}
    with pytest.raises(ConfigValidationError):
        validate_camera_config(cfg)


def test_non_integer_webcam_source_value_rejected():
    cfg = {**BASE_CAMERA, "source_type": "webcam", "source_value": "not-a-number"}
    with pytest.raises(ConfigValidationError):
        validate_camera_config(cfg)


def test_empty_file_source_value_rejected():
    cfg = {**BASE_CAMERA, "source_type": "file", "source_value": ""}
    with pytest.raises(ConfigValidationError):
        validate_camera_config(cfg)


def test_zone_with_fewer_than_three_vertices_rejected():
    cfg = {
        **BASE_CAMERA,
        "zones": [{"id": "zone_a", "name": "Zone A", "polygon": [[0, 0], [10, 0]]}],
    }
    with pytest.raises(ConfigValidationError):
        validate_camera_config(cfg)


def test_rule_referencing_unknown_zone_rejected():
    cfg = {
        **BASE_CAMERA,
        "rules": [{"type": "zone_enter", "zone_id": "does_not_exist"}],
    }
    with pytest.raises(ConfigValidationError):
        validate_camera_config(cfg)


def test_loitering_rule_with_non_positive_threshold_rejected():
    cfg = {
        **BASE_CAMERA,
        "rules": [{"type": "loitering", "zone_id": "zone_a", "threshold_seconds": 0}],
    }
    with pytest.raises(ConfigValidationError):
        validate_camera_config(cfg)


def test_unknown_rule_type_rejected():
    cfg = {
        **BASE_CAMERA,
        "rules": [{"type": "backflip", "zone_id": "zone_a"}],
    }
    with pytest.raises(ConfigValidationError):
        validate_camera_config(cfg)
