from vae.zones.zone_manager import ZoneManager, ZoneConfig
from vae.tracking.tracker import TrackedObject

def test_zone_manager_containment():
    zone_cfg = ZoneConfig(
        id="zone_01",
        name="Test Zone",
        polygon=[
            [100, 100],
            [200, 100],
            [200, 200],
            [100, 200]
        ]
    )
    
    manager = ZoneManager([zone_cfg])
    
    obj_inside = TrackedObject(
        track_id=1,
        bbox=(120, 120, 180, 180),
        confidence=0.9,
        label="person",
        centroid=(150, 150)
    )
    
    obj_outside = TrackedObject(
        track_id=2,
        bbox=(300, 300, 350, 350),
        confidence=0.9,
        label="person",
        centroid=(325, 325)
    )
    
    assert manager.get_zones_for_object(obj_inside) == ["zone_01"]
    assert manager.get_zones_for_object(obj_outside) == []

    # Test boundary point (should now be included with covers() instead of contains())
    obj_on_edge = TrackedObject(
        track_id=3,
        bbox=(95, 95, 105, 105),
        confidence=0.9,
        label="person",
        centroid=(100, 100)  # Exactly on vertex
    )
    assert manager.get_zones_for_object(obj_on_edge) == ["zone_01"]
