from dataclasses import dataclass, field
from datetime import datetime
from vae.tracking.tracker import TrackedObject

@dataclass
class RuleConfig:
    type: str  # zone_enter | zone_exit | loitering
    zone_id: str
    threshold_seconds: float = 30.0

@dataclass
class Event:
    camera_id: str
    event_type: str          # zone_enter | zone_exit | loitering
    person_id: int
    zone_id: str
    zone_name: str
    timestamp: str           # ISO 8601 UTC
    metadata: dict = field(default_factory=dict)

class RuleEngine:
    def __init__(self, rules: list[RuleConfig], zone_id_to_name: dict[str, str] = None):
        self.rules = rules
        self.zone_id_to_name = zone_id_to_name or {}
        self.prev_membership = {}  # track_id -> set of zone_ids
        self.entry_times = {}       # (track_id, zone_id) -> datetime
        self.loitering_triggered = {}  # (track_id, zone_id) -> bool

    def process(
        self,
        camera_id: str,
        objects: list[TrackedObject],
        zone_map: dict[int, list[str]],  # track_id -> [zone_ids]
        timestamp: str
    ) -> list[Event]:
        current_time = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
        events = []
        
        active_track_ids = {obj.track_id for obj in objects}
        
        stale_tracks = set(self.prev_membership.keys()) - active_track_ids
        for track_id in stale_tracks:
            self.prev_membership.pop(track_id, None)
            keys_to_remove = [k for k in self.entry_times.keys() if k[0] == track_id]
            for k in keys_to_remove:
                self.entry_times.pop(k, None)
                self.loitering_triggered.pop(k, None)
                
        for obj in objects:
            track_id = obj.track_id
            current_zones = set(zone_map.get(track_id, []))
            previous_zones = self.prev_membership.get(track_id, set())
            
            entered_zones = current_zones - previous_zones
            exited_zones = previous_zones - current_zones
            
            self.prev_membership[track_id] = current_zones
            
            for zone_id in entered_zones:
                self.entry_times[(track_id, zone_id)] = current_time
                self.loitering_triggered[(track_id, zone_id)] = False
                
                if any(r.type == 'zone_enter' and r.zone_id == zone_id for r in self.rules):
                    zone_name = self.zone_id_to_name.get(zone_id, zone_id)
                    events.append(Event(
                        camera_id=camera_id,
                        event_type='zone_enter',
                        person_id=track_id,
                        zone_id=zone_id,
                        zone_name=zone_name,
                        timestamp=timestamp
                    ))
                    
            for zone_id in exited_zones:
                self.entry_times.pop((track_id, zone_id), None)
                self.loitering_triggered.pop((track_id, zone_id), None)
                
                if any(r.type == 'zone_exit' and r.zone_id == zone_id for r in self.rules):
                    zone_name = self.zone_id_to_name.get(zone_id, zone_id)
                    events.append(Event(
                        camera_id=camera_id,
                        event_type='zone_exit',
                        person_id=track_id,
                        zone_id=zone_id,
                        zone_name=zone_name,
                        timestamp=timestamp
                    ))
                    
            still_in_zones = current_zones & previous_zones
            for zone_id in still_in_zones:
                entry_time = self.entry_times.get((track_id, zone_id))
                if entry_time is not None:
                    duration = (current_time - entry_time).total_seconds()
                    
                    loitering_rules = [r for r in self.rules if r.type == 'loitering' and r.zone_id == zone_id]
                    for rule in loitering_rules:
                        if duration >= rule.threshold_seconds and not self.loitering_triggered.get((track_id, zone_id), False):
                            self.loitering_triggered[(track_id, zone_id)] = True
                            zone_name = self.zone_id_to_name.get(zone_id, zone_id)
                            events.append(Event(
                                camera_id=camera_id,
                                event_type='loitering',
                                person_id=track_id,
                                zone_id=zone_id,
                                zone_name=zone_name,
                                timestamp=timestamp,
                                metadata={'duration_seconds': int(duration)}
                            ))
                            
        return events
