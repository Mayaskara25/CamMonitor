import aiosqlite
import json
from vae.rules.rule_engine import Event

class EventStore:
    def __init__(self, db_path: str = "events.db"):
        self.db_path = db_path

    async def init_db(self) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    camera_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    person_id INTEGER,
                    zone_id TEXT,
                    zone_name TEXT,
                    timestamp TEXT NOT NULL,
                    metadata TEXT
                )
            """)
            await db.execute("CREATE INDEX IF NOT EXISTS idx_events_camera ON events(camera_id)")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_events_type ON events(event_type)")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp)")
            await db.commit()

    async def insert(self, event: Event) -> int:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                INSERT INTO events (camera_id, event_type, person_id, zone_id, zone_name, timestamp, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                event.camera_id,
                event.event_type,
                event.person_id,
                event.zone_id,
                event.zone_name,
                event.timestamp,
                json.dumps(event.metadata)
            ))
            row_id = cursor.lastrowid
            await db.commit()
            return row_id

    async def query(
        self,
        camera_id: str | None = None,
        event_type: str | None = None,
        since: str | None = None,
        limit: int = 50,
        offset: int = 0
    ) -> list[dict]:
        query_str = "SELECT id, camera_id, event_type, person_id, zone_id, zone_name, timestamp, metadata FROM events"
        conditions = []
        params = []

        if camera_id is not None:
            conditions.append("camera_id = ?")
            params.append(camera_id)
        if event_type is not None:
            conditions.append("event_type = ?")
            params.append(event_type)
        if since is not None:
            conditions.append("timestamp >= ?")
            params.append(since)

        if conditions:
            query_str += " WHERE " + " AND ".join(conditions)

        query_str += " ORDER BY id DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        results = []
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(query_str, params) as cursor:
                async for row in cursor:
                    results.append({
                        "id": row[0],
                        "camera_id": row[1],
                        "event": row[2],
                        "person_id": row[3],
                        "zone_id": row[4],
                        "zone": row[5],
                        "timestamp": row[6],
                        "metadata": json.loads(row[7]) if row[7] else {}
                    })
        return results
