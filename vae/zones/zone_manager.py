from shapely.geometry import Polygon as ShapelyPolygon, Point as ShapelyPoint
from dataclasses import dataclass
from vae.tracking.tracker import TrackedObject

@dataclass
class ZoneConfig:
    id: str
    name: str
    polygon: list[list[int]]

class ZoneManager:
    def __init__(self, zones: list[ZoneConfig]):
        self.zones = zones
        self.zone_polygons = {}
        for zone in zones:
            if len(zone.polygon) >= 3:
                self.zone_polygons[zone.id] = ShapelyPolygon(zone.polygon)
            else:
                self.zone_polygons[zone.id] = None

    def get_zones_for_object(self, obj: TrackedObject) -> list[str]:
        cx, cy = obj.centroid
        point = ShapelyPoint(cx, cy)
        matching_zones = []
        for zone_id, poly in self.zone_polygons.items():
            if poly is not None and poly.covers(point):
                matching_zones.append(zone_id)
        return matching_zones
