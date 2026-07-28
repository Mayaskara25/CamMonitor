from fastapi import APIRouter, Request, HTTPException, Query
from vae.api.models import EventResponse
from typing import Optional

router = APIRouter()

@router.get("", response_model=list[EventResponse])
async def get_events(
    request: Request,
    camera_id: Optional[str] = Query(None, description="Filter by camera ID"),
    event_type: Optional[str] = Query(None, alias="event_type", description="Filter by event type"),
    since: Optional[str] = Query(None, description="ISO timestamp to filter events starting from"),
    limit: int = Query(50, ge=1, le=1000, description="Max number of records to return"),
    offset: int = Query(0, ge=0, description="Offset for pagination")
):
    engine = request.app.state.engine
    events = await engine.store.query(
        camera_id=camera_id,
        event_type=event_type,
        since=since,
        limit=limit,
        offset=offset
    )
    return events

@router.get("/{event_id}", response_model=EventResponse)
async def get_event_by_id(event_id: int, request: Request):
    engine = request.app.state.engine
    event = await engine.store.get_by_id(event_id)
    if event is None:
        raise HTTPException(status_code=404, detail=f"Event {event_id} not found")
    return event
