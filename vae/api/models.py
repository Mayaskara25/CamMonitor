from pydantic import BaseModel
from typing import Dict, Any, Optional, List

class CameraResponse(BaseModel):
    id: str
    name: str
    source_type: str
    source_value: Any
    enabled: bool
    is_running: bool

class EventResponse(BaseModel):
    id: int
    camera_id: str
    event: str
    person_id: Optional[int]
    zone: Optional[str]
    zone_id: Optional[str]
    timestamp: str
    metadata: Dict[str, Any]
