import aiosqlite
import json
from typing import Optional
from vae.rules.rule_engine import Event

_COLUMNS = "id, camera_id, event_type, person_id, zone_id, zone_name, timestamp, metadata"


def _row_to_dict(row) -> dict:
    return {
        "id": row[0],
        "camera_id": row[1],
        "event": row[2],
        "person_id": row[3],
        "zone_id": row[4],
        "zone": row[5],
        "timestamp": row[6],
        "metadata": json.loads(row[7]) if row[7] else {}
    }


class EventStore:
    def __init__(self, db_path: str = "events.db"):
        self.db_path = db_path
        self._db: Optional[aiosqlite.Connection] = None

    async def init_db(self) -> None:
        if self._db is not None:
            return
        self._db = await aiosqlite.connect(self.db_path)
        await self._db.execute("PRAGMA journal_mode=WAL")
        await self._db.execute("""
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
        await self._db.execute("CREATE INDEX IF NOT EXISTS idx_events_camera ON events(camera_id)")
        await self._db.execute("CREATE INDEX IF NOT EXISTS idx_events_type ON events(event_type)")
        await self._db.execute("CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp)")
        await self._db.commit()

    async def close(self) -> None:
        if self._db is not None:
            await self._db.close()
            self._db = None

    async def insert(self, event: Event) -> int:
        cursor = await self._db.execute("""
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
        await self._db.commit()
        return row_id

    async def get_by_id(self, event_id: int) -> Optional[dict]:
        async with self._db.execute(
            f"SELECT {_COLUMNS} FROM events WHERE id = ?", (event_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return _row_to_dict(row) if row else None

    async def query(
        self,
        camera_id: str | None = None,
        event_type: str | None = None,
        since: str | None = None,
        limit: int = 50,
        offset: int = 0
    ) -> list[dict]:
        query_str = f"SELECT {_COLUMNS} FROM events"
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
        async with self._db.execute(query_str, params) as cursor:
            async for row in cursor:
                results.append(_row_to_dict(row))
        return results
