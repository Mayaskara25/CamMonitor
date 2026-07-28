from fastapi import APIRouter, Request, HTTPException, Depends
from vae.api.models import ReconcileResult, ReconcileError
from vae.api.auth import require_api_key

router = APIRouter()


@router.post("/reload", response_model=ReconcileResult, dependencies=[Depends(require_api_key)])
async def reload_config(request: Request):
    """Re-read config/cameras.yaml from disk and reconcile running pipelines
    against it, without persisting anything back (the file is already the
    source of truth here - use this after editing it out-of-band)."""
    engine = request.app.state.engine
    try:
        outcome = await engine.reload_from_disk()
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return ReconcileResult(
        applied=outcome.applied,
        errors=[ReconcileError(camera_id=cam_id, error=msg) for cam_id, msg in outcome.errors],
    )
