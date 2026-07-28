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

class ZoneModel(BaseModel):
    id: str
    name: str
    polygon: List[List[int]]

class RuleModel(BaseModel):
    type: str
    zone_id: str
    threshold_seconds: Optional[float] = 30.0

class CameraWriteRequest(BaseModel):
    id: str
    name: str
    source_type: str
    source_value: Any
    enabled: bool = True
    zones: List[ZoneModel] = []
    rules: List[RuleModel] = []

class CameraDetailResponse(CameraResponse):
    zones: List[ZoneModel] = []
    rules: List[RuleModel] = []

class ReconcileError(BaseModel):
    camera_id: str
    error: str

class ReconcileResult(BaseModel):
    applied: List[str]
    errors: List[ReconcileError]
