from fastapi import APIRouter, Request, HTTPException, Depends
from vae.api.models import CameraResponse, CameraDetailResponse, CameraWriteRequest, ReconcileResult, ReconcileError
from vae.api.auth import require_api_key
from vae.input.factory import create_source
from vae.config_validator import validate_camera_config, ConfigValidationError
from vae.pipeline import CameraPipeline

router = APIRouter()


def _camera_response(cfg: dict, engine) -> CameraResponse:
    cam_id = cfg["id"]
    pipeline = engine.get_pipeline(cam_id)
    is_running = pipeline is not None and pipeline.running
    return CameraResponse(
        id=cam_id,
        name=cfg.get("name", cam_id),
        source_type=cfg.get("source_type"),
        source_value=cfg.get("source_value"),
        enabled=cfg.get("enabled", True),
        is_running=is_running
    )


def _camera_detail_response(cfg: dict, engine) -> CameraDetailResponse:
    base = _camera_response(cfg, engine)
    return CameraDetailResponse(
        **base.model_dump(),
        zones=cfg.get("zones", []),
        rules=cfg.get("rules", []),
    )


def _reconcile_result(outcome) -> ReconcileResult:
    return ReconcileResult(
        applied=outcome.applied,
        errors=[ReconcileError(camera_id=cam_id, error=msg) for cam_id, msg in outcome.errors],
    )


@router.get("", response_model=list[CameraResponse])
async def list_cameras(request: Request):
    engine = request.app.state.engine
    return [_camera_response(cfg, engine) for cfg in engine.cameras_config]


@router.get("/{camera_id}", response_model=CameraDetailResponse)
async def get_camera(camera_id: str, request: Request):
    engine = request.app.state.engine
    cam_cfg = engine.get_camera_config(camera_id)
    if not cam_cfg:
        raise HTTPException(status_code=404, detail=f"Camera {camera_id} not found in configuration")
    return _camera_detail_response(cam_cfg, engine)


@router.post("", response_model=ReconcileResult, status_code=201, dependencies=[Depends(require_api_key)])
async def create_camera(body: CameraWriteRequest, request: Request):
    engine = request.app.state.engine
    try:
        outcome = await engine.create_camera(body.model_dump())
    except ConfigValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    return _reconcile_result(outcome)


@router.put("/{camera_id}", response_model=ReconcileResult, dependencies=[Depends(require_api_key)])
async def update_camera(camera_id: str, body: CameraWriteRequest, request: Request):
    engine = request.app.state.engine
    if body.id != camera_id:
        raise HTTPException(status_code=400, detail="Body 'id' must match the URL camera_id")
    try:
        outcome = await engine.update_camera(camera_id, body.model_dump())
    except ConfigValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return _reconcile_result(outcome)


@router.delete("/{camera_id}", status_code=204, dependencies=[Depends(require_api_key)])
async def delete_camera(camera_id: str, request: Request):
    engine = request.app.state.engine
    try:
        await engine.delete_camera(camera_id)
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{camera_id}/start", dependencies=[Depends(require_api_key)])
async def start_camera(camera_id: str, request: Request):
    # Ephemeral: starts the pipeline for this run without touching the
    # persisted 'enabled' flag in config/cameras.yaml. Use PUT to change
    # whether a camera auto-starts on the next engine restart.
    engine = request.app.state.engine
    pipeline = engine.get_pipeline(camera_id)
    if pipeline is not None:
        if pipeline.running:
            return {"status": "already running", "camera_id": camera_id}
        await pipeline.start()
        return {"status": "started", "camera_id": camera_id}

    cam_cfg = engine.get_camera_config(camera_id)
    if not cam_cfg:
        raise HTTPException(status_code=404, detail=f"Camera {camera_id} not found in configuration")

    try:
        validate_camera_config(cam_cfg)
    except ConfigValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))

    try:
        source = create_source(camera_id, cam_cfg.get("source_type"), cam_cfg.get("source_value"))
        pipeline = CameraPipeline(cam_cfg, source, engine.store)
        engine.pipelines[camera_id] = pipeline
        await pipeline.start()
        return {"status": "started", "camera_id": camera_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to start camera {camera_id}: {str(e)}")


@router.post("/{camera_id}/stop", dependencies=[Depends(require_api_key)])
async def stop_camera(camera_id: str, request: Request):
    # Ephemeral: stops the running pipeline without touching the persisted
    # 'enabled' flag - it will auto-start again on the next engine restart.
    engine = request.app.state.engine
    pipeline = engine.get_pipeline(camera_id)
    if pipeline is None or not pipeline.running:
        return {"status": "not running", "camera_id": camera_id}

    await pipeline.stop()
    return {"status": "stopped", "camera_id": camera_id}
