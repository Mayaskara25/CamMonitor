from fastapi import APIRouter, Request, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
import asyncio
import logging

logger = logging.getLogger("vae.api.stream")

router = APIRouter()

@router.get("/stream/{camera_id}")
async def video_feed(camera_id: str, request: Request):
    engine = request.app.state.engine
    pipeline = engine.get_pipeline(camera_id)
    if pipeline is None:
        raise HTTPException(status_code=404, detail="Camera pipeline not found")
        
    async def event_generator():
        while True:
            frame_bytes = pipeline.get_latest_frame()
            if frame_bytes is not None:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
            await asyncio.sleep(0.04)
            
    return StreamingResponse(
        event_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )

@router.websocket("/ws/{camera_id}")
async def websocket_endpoint(websocket: WebSocket, camera_id: str):
    await websocket.accept()
    engine = websocket.app.state.engine
    pipeline = engine.get_pipeline(camera_id)
    if pipeline is None:
        await websocket.close(code=1008, reason="Camera pipeline not found or not initialized")
        return
        
    try:
        last_frame = None
        while True:
            frame_bytes = pipeline.get_latest_frame()
            if frame_bytes is not None and frame_bytes != last_frame:
                await websocket.send_bytes(frame_bytes)
                last_frame = frame_bytes
            await asyncio.sleep(0.04)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.warning(f"WebSocket error for camera {camera_id}: {e}")
