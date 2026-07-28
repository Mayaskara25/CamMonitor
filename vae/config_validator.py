from vae.input.factory import SOURCE_TYPES

VALID_RULE_TYPES = ("zone_enter", "zone_exit", "loitering")


class ConfigValidationError(Exception):
    """Raised when a camera config entry fails validation."""


def validate_camera_config(cam_cfg: dict) -> None:
    """Validate a single camera config dict. Raises ConfigValidationError on
    the first problem found, with a message identifying the camera."""
    camera_id = cam_cfg.get("id")
    if not camera_id:
        raise ConfigValidationError("Camera entry is missing required field 'id'")

    source_type = cam_cfg.get("source_type")
    if source_type not in SOURCE_TYPES:
        raise ConfigValidationError(
            f"Camera '{camera_id}': source_type must be one of {SOURCE_TYPES}, got {source_type!r}"
        )

    source_value = cam_cfg.get("source_value")
    if source_type == "webcam":
        try:
            int(source_value)
        except (TypeError, ValueError):
            raise ConfigValidationError(
                f"Camera '{camera_id}': source_value must be an integer device index for webcam, got {source_value!r}"
            )
    else:
        if not source_value:
            raise ConfigValidationError(
                f"Camera '{camera_id}': source_value must be a non-empty path/URL for source_type '{source_type}'"
            )

    zone_ids = set()
    for zone in cam_cfg.get("zones", []):
        zone_id = zone.get("id")
        if not zone_id:
            raise ConfigValidationError(f"Camera '{camera_id}': zone entry is missing required field 'id'")
        polygon = zone.get("polygon", [])
        if len(polygon) < 3:
            raise ConfigValidationError(
                f"Camera '{camera_id}': zone '{zone_id}' has {len(polygon)} vertices, at least 3 are required"
            )
        zone_ids.add(zone_id)

    for rule in cam_cfg.get("rules", []):
        rule_type = rule.get("type")
        if rule_type not in VALID_RULE_TYPES:
            raise ConfigValidationError(
                f"Camera '{camera_id}': rule type must be one of {VALID_RULE_TYPES}, got {rule_type!r}"
            )
        rule_zone_id = rule.get("zone_id")
        if rule_zone_id not in zone_ids:
            raise ConfigValidationError(
                f"Camera '{camera_id}': rule references unknown zone_id '{rule_zone_id}'"
            )
        if rule_type == "loitering":
            threshold = rule.get("threshold_seconds", 30.0)
            try:
                threshold = float(threshold)
            except (TypeError, ValueError):
                threshold = None
            if threshold is None or threshold <= 0:
                raise ConfigValidationError(
                    f"Camera '{camera_id}': loitering rule for zone '{rule_zone_id}' must have a positive threshold_seconds"
                )
