from vae.rules.rule_engine import RuleEngine, RuleConfig
from vae.tracking.tracker import TrackedObject

def test_rule_engine_enter_exit_loitering():
    rules = [
        RuleConfig(type="zone_enter", zone_id="zone_01"),
        RuleConfig(type="zone_exit", zone_id="zone_01"),
        RuleConfig(type="loitering", zone_id="zone_01", threshold_seconds=5.0)
    ]
    
    zone_names = {"zone_01": "Zone 1"}
    engine = RuleEngine(rules, zone_names)
    
    obj1 = TrackedObject(
        track_id=1,
        bbox=(10, 10, 20, 20),
        confidence=0.9,
        label="person",
        centroid=(15, 15)
    )
    
    timestamp_1 = "2026-07-04T22:00:00Z"
    zone_map_1 = {1: ["zone_01"]}
    events_1 = engine.process("cam_01", [obj1], zone_map_1, timestamp_1)
    
    assert len(events_1) == 1
    assert events_1[0].event_type == "zone_enter"
    assert events_1[0].person_id == 1
    assert events_1[0].zone_id == "zone_01"
    
    timestamp_2 = "2026-07-04T22:00:02Z"
    zone_map_2 = {1: ["zone_01"]}
    events_2 = engine.process("cam_01", [obj1], zone_map_2, timestamp_2)
    
    assert len(events_2) == 0
    
    timestamp_3 = "2026-07-04T22:00:06Z"
    zone_map_3 = {1: ["zone_01"]}
    events_3 = engine.process("cam_01", [obj1], zone_map_3, timestamp_3)
    
    assert len(events_3) == 1
    assert events_3[0].event_type == "loitering"
    assert events_3[0].person_id == 1
    assert events_3[0].metadata["duration_seconds"] == 6
    
    timestamp_4 = "2026-07-04T22:00:08Z"
    zone_map_4 = {1: ["zone_01"]}
    events_4 = engine.process("cam_01", [obj1], zone_map_4, timestamp_4)
    
    assert len(events_4) == 0
    
    timestamp_5 = "2026-07-04T22:00:10Z"
    zone_map_5 = {1: []}
    events_5 = engine.process("cam_01", [obj1], zone_map_5, timestamp_5)
    
    assert len(events_5) == 1
    assert events_5[0].event_type == "zone_exit"
    assert events_5[0].person_id == 1
