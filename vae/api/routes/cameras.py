from fastapi import APIRouter, Request, HTTPException
from vae.api.models import CameraResponse

router = APIRouter()

@router.get("", response_model=list[CameraResponse])
async def list_cameras(request: Request):
    engine = request.app.state.engine
    cameras_cfg = engine.cameras_config
    response = []

    for cfg in cameras_cfg:
        cam_id = cfg["id"]
        pipeline = engine.get_pipeline(cam_id)
        is_running = pipeline is not None and pipeline.running

        response.append(CameraResponse(
            id=cam_id,
            name=cfg.get("name", cam_id),
            source_type=cfg.get("source_type"),
            source_value=cfg.get("source_value"),
            enabled=cfg.get("enabled", True),
            is_running=is_running
        ))

    return response

@router.post("/{camera_id}/start")
async def start_camera(camera_id: str, request: Request):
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
        
    from vae.input.webcam import WebcamSource
    from vae.input.file import FileSource
    from vae.input.rtsp import RTSPSource
    from vae.pipeline import CameraPipeline
    
    source_type = cam_cfg.get("source_type")
    source_value = cam_cfg.get("source_value")
    
    try:
        if source_type == "webcam":
            source = WebcamSource(camera_id, int(source_value))
        elif source_type == "file":
            source = FileSource(camera_id, str(source_value))
        elif source_type == "rtsp":
            source = RTSPSource(camera_id, str(source_value))
        else:
            raise HTTPException(status_code=400, detail=f"Unknown source type '{source_type}'")
            
        pipeline = CameraPipeline(cam_cfg, source, engine.store)
        engine.pipelines[camera_id] = pipeline
        await pipeline.start()
        return {"status": "started", "camera_id": camera_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to start camera {camera_id}: {str(e)}")

@router.post("/{camera_id}/stop")
async def stop_camera(camera_id: str, request: Request):
    engine = request.app.state.engine
    pipeline = engine.get_pipeline(camera_id)
    if pipeline is None or not pipeline.running:
        return {"status": "not running", "camera_id": camera_id}
        
    await pipeline.stop()
    return {"status": "stopped", "camera_id": camera_id}
