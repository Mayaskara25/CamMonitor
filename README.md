# Video Analytics Engine (VAE)

A standalone, high-performance video analytics platform designed to capture frames, detect and track people, evaluate zone rules, and persist/publish events.

It runs independently of the main ERP application, exposing HTTP and WebSocket APIs.

---

## Table of Contents

1. [Quick Start](#quick-start)
2. [Technical Stack](#technical-stack)
3. [Architecture & Workflow](#architecture--workflow)
4. [Installation & Setup](#installation--setup)
5. [Input Sources](#input-sources)
6. [Zone & Rule Configuration](#zone--rule-configuration)
7. [API Endpoints](#api-endpoints)
8. [WebSocket Streaming](#websocket-streaming)
9. [Debug Dashboard](#debug-dashboard)
10. [Database Schema](#database-schema)
11. [Environment Variables](#environment-variables)
12. [Troubleshooting](#troubleshooting)

---

## Quick Start

```bash
# 1. Install dependencies
uv sync

# 2. Configure environment (optional — defaults provided)
# Edit .env to customize YOLO_IOU, YOLO_DEVICE, camera sources, etc.
cat .env

# 3. Define cameras and zones
# Edit config/cameras.yaml to add/modify input sources, zones, and rules

# 4. Start the application
uv run python app.py

# 5. Access the API
# Health check: http://localhost:8000/health
# OpenAPI docs: http://localhost:8000/docs
# Debug dashboard: http://localhost:8000/ui/
# List cameras: curl http://localhost:8000/api/v1/cameras
# List events: curl http://localhost:8000/api/v1/events
```

---

## Technical Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **Runtime** | Python 3.11 | Modern async/await support |
| **Package Manager** | `uv` | Fast, deterministic dependency resolution |
| **API Framework** | FastAPI + Uvicorn | Async HTTP/WebSocket with auto-generated docs |
| **Detection** | YOLO11n (Ultralytics) | Real-time person detection |
| **Tracking** | ByteTrack (Ultralytics) | Persistent object IDs across frames |
| **Geometry** | Shapely | Polygon zone containment, boundary operations |
| **Database** | SQLite + aiosqlite | Async event persistence, zero infra |
| **Debug UI** | Vanilla HTML/CSS/JS | Live feed, bounding boxes, zone overlays, event log |

---

## Architecture & Workflow

### Data Flow

```
┌──────────────────────────────────────────────────────────────┐
│ FRAME ACQUISITION (Phase 0)                                  │
│ - Webcam (cv2 device index)                                  │
│ - File (MP4, AVI, etc.)                                      │
│ - RTSP (IP cameras, network streams)                         │
└──────────────┬───────────────────────────────────────────────┘
               │ Frames @ ~25 fps
               ▼
┌──────────────────────────────────────────────────────────────┐
│ DETECTION (Phase 1)                                          │
│ - YOLO11n model.track() (detects + tracks in one pass)      │
│ - Filters for 'person' class (class 0 in COCO)              │
│ - Returns: bboxes, confidence, track IDs                    │
└──────────────┬───────────────────────────────────────────────┘
               │ TrackedObject[] (id, bbox, centroid, conf)
               ▼
┌──────────────────────────────────────────────────────────────┐
│ ZONE CHECKING (Phase 2-3)                                    │
│ - For each person, check if centroid is inside zone polygon  │
│ - Uses Shapely.covers() for boundary-inclusive containment   │
│ - Returns: zone_map[track_id] → [zone_ids]                 │
└──────────────┬───────────────────────────────────────────────┘
               │ zone_map dict
               ▼
┌──────────────────────────────────────────────────────────────┐
│ RULE EVALUATION (Phase 4)                                    │
│ - zone_enter: person crosses boundary (first frame inside)   │
│ - zone_exit: person crosses boundary (first frame outside)   │
│ - loitering: person stays in zone ≥ threshold_seconds       │
│ - Returns: Event[] (camera_id, person_id, zone, timestamp)  │
└──────────────┬───────────────────────────────────────────────┘
               │ Event[]
               ▼
┌──────────────────────────────────────────────────────────────┐
│ PERSISTENCE (Phase 5)                                        │
│ - Async insert to SQLite                                     │
│ - Errors logged (not silent)                                │
│ - Returns: event_id                                         │
└──────────────┬───────────────────────────────────────────────┘
               │ Persisted in DB
               ▼
┌──────────────────────────────────────────────────────────────┐
│ API EXPOSURE (Phase 6)                                       │
│ - REST endpoints: /api/v1/cameras, /api/v1/events           │
│ - WebSocket: /ws/{camera_id} (live annotated frames)        │
│ - MJPEG: /stream/{camera_id} (browser-compatible)           │
└──────────────┬───────────────────────────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────────────────────────┐
│ DEBUG DASHBOARD & EXTERNAL CONSUMERS (Phase 7)               │
│ - Live feed with person boxes, tracking IDs, zone overlays   │
│ - Event log table with timestamps and metadata               │
│ - ERP/Firebase integration points                            │
└──────────────────────────────────────────────────────────────┘
```

### Per-Frame Processing Timeline

For each frame from each camera:

1. **~0ms** — Read frame (OpenCV, non-blocking)
2. **~5–10ms** — YOLO11n inference + ByteTrack (GPU/CPU depending on config)
3. **~1ms** — Zone containment checks (Shapely polygon ops)
4. **~1ms** — Rule engine (enter/exit/loitering state machine)
5. **~1ms** — SQLite insert (async, non-blocking on main loop)
6. **~10ms** — Frame annotation (draw boxes, zone overlays, centroids)
7. **~5ms** — JPEG encode + broadcast to WebSocket clients

**Total: ~25–35ms per frame @ 25 fps** (configurable via YOLO_CONFIDENCE, YOLO_IOU, number of zones/rules)

---

## Installation & Setup

### 1. Verify Python 3.11

```bash
python --version  # Must be 3.11.x
# If not: install via pyenv, conda, or OS package manager
```

### 2. Sync Dependencies

```bash
uv sync
```

This installs:
- Core: `fastapi`, `uvicorn`, `ultralytics`, `opencv-python-headless`, `shapely`, `aiosqlite`, `pyyaml`, `python-dotenv`
- Dev: `pytest`, `pytest-asyncio`, `httpx`

### 3. Configure Environment

Copy `.env.example` and customize:

```bash
cp .env.example .env
```

Edit `.env`:

```ini
# Input sources
CAMERA_CONFIG=config/cameras.yaml

# YOLO model & inference
YOLO_MODEL=yolo11n.pt              # Ultralytics model (yolo11n is ~2.6M params)
YOLO_CONFIDENCE=0.4                # Detection confidence threshold [0.0–1.0]
YOLO_IOU=0.5                       # Intersection-over-Union threshold for NMS [0.0–1.0]
YOLO_DEVICE=cpu                    # 'cpu' or 'cuda' (requires NVIDIA GPU + CUDA 12.x)

# Database
DB_PATH=events.db                  # SQLite file path (relative or absolute)

# API server
API_HOST=0.0.0.0                   # Bind to all interfaces (0.0.0.0) or localhost (127.0.0.1)
API_PORT=8000                      # Port for Uvicorn

# Logging
LOG_LEVEL=info                     # 'debug', 'info', 'warning', 'error', 'critical'
```

### 4. Define Cameras & Zones

Edit `config/cameras.yaml`:

```yaml
cameras:
  - id: entrance_cam
    name: "Entrance Door"
    source_type: webcam             # 'webcam', 'file', or 'rtsp'
    source_value: 0                 # Device index for webcam, file path, or RTSP URL
    enabled: true
    zones:
      - id: zone_door_frame
        name: "Door Frame"
        polygon:                    # [x, y] pixel coordinates, counterclockwise order
          - [100, 150]              # Top-left
          - [300, 150]              # Top-right
          - [300, 400]              # Bottom-right
          - [100, 400]              # Bottom-left
      
      - id: zone_lobby
        name: "Lobby Area"
        polygon:
          - [320, 100]
          - [800, 100]
          - [800, 600]
          - [320, 600]
    
    rules:
      # Entrance detection
      - type: zone_enter
        zone_id: zone_door_frame
      
      - type: zone_exit
        zone_id: zone_door_frame
      
      # Loitering detection
      - type: loitering
        zone_id: zone_lobby
        threshold_seconds: 30       # Trigger event after 30 sec in zone
      
      - type: loitering
        zone_id: zone_door_frame
        threshold_seconds: 60

  - id: back_cam
    name: "Back Room"
    source_type: file
    source_value: /path/to/video.mp4
    enabled: false                  # Disabled cameras are skipped
    zones: []
    rules: []
```

---

## Input Sources

### Webcam

Capture from a local camera device:

```yaml
source_type: webcam
source_value: 0                     # 0 = default device, 1 = second device, etc.
```

Enumerate devices:

```bash
uv run python -c "
import cv2
for i in range(5):
    cap = cv2.VideoCapture(i)
    if cap.isOpened():
        print(f'Device {i}: available')
        cap.release()
    else:
        print(f'Device {i}: not found')
"
```

### File (Pre-recorded Video)

Play a video file frame-by-frame:

```yaml
source_type: file
source_value: /path/to/video.mp4    # MP4, AVI, MKV, WebM, etc.
```

When the file ends, the camera pipeline stops gracefully. Useful for testing zone rules on fixed video.

### RTSP (IP Cameras)

Connect to a network camera stream:

```yaml
source_type: rtsp
source_value: rtsp://username:password@192.168.1.100:554/stream
```

The engine will:
- Connect via OpenCV's FFmpeg backend
- Use UDP transport for low-latency (can be overridden via `.env`)
- Auto-reconnect if the stream drops
- Log reconnect failures (no silent drops)

**Note:** All RTSP cameras share one FFmpeg transport setting (set once at module import). To use different transports per camera, a future update is needed.

---

## Zone & Rule Configuration

### Zone Definition

A zone is a polygon in pixel coordinates. The engine checks if a person's centroid falls within the polygon.

**Coordinate System:**
- **X-axis:** 0 = left edge, max = right edge of frame
- **Y-axis:** 0 = top edge, max = bottom edge of frame
- **Order:** List vertices counterclockwise for correct winding

**Boundary Behavior:**
- Persons whose centroid is exactly on the zone boundary ARE counted as inside (uses `Polygon.covers()`, not `contains()`).
- Minimum 3 vertices required (triangle); polygons with <3 vertices are skipped with a warning.

### Rule Types

| Rule Type | Trigger Condition | Use Case |
|-----------|-------------------|----------|
| `zone_enter` | Person's centroid crosses boundary (first frame inside) | Door entry, turnstile |
| `zone_exit` | Person's centroid crosses boundary (first frame outside) | Door exit, aisle departure |
| `loitering` | Person stays in zone ≥ `threshold_seconds` | Security, floor analytics |

**Example:**

```yaml
rules:
  - type: zone_enter
    zone_id: zone_door_frame
  
  - type: loitering
    zone_id: zone_lobby
    threshold_seconds: 30          # After 30 sec in zone, fire event
```

### Event Payload

When a rule fires, an `Event` is created and stored:

```json
{
  "id": 1,                          // Auto-increment event ID
  "camera_id": "entrance_cam",      // Source camera
  "event": "zone_enter",            // Rule type: zone_enter, zone_exit, loitering
  "person_id": 42,                  // Persistent track ID across frames
  "zone": "Door Frame",             // Zone name
  "zone_id": "zone_door_frame",     // Zone ID from config
  "timestamp": "2026-07-05T10:32:18.123456Z",  // ISO 8601 UTC
  "metadata": {
    "duration_seconds": 30          // Only for loitering: how long in zone
  }
}
```

---

## API Endpoints

### Health Check

```bash
curl http://localhost:8000/health
# Response: {"status": "ok"}
```

### List Cameras

```bash
curl http://localhost:8000/api/v1/cameras
```

**Response:**

```json
[
  {
    "id": "entrance_cam",
    "name": "Entrance Door",
    "source_type": "webcam",
    "source_value": 0,
    "enabled": true,
    "is_running": true              // Pipeline actively capturing frames
  },
  {
    "id": "back_cam",
    "name": "Back Room",
    "source_type": "file",
    "source_value": "/path/to/video.mp4",
    "enabled": false,
    "is_running": false             // Camera is disabled
  }
]
```

### Start Camera

```bash
curl -X POST http://localhost:8000/api/v1/cameras/entrance_cam/start
```

**Response:**

```json
{
  "status": "started",
  "camera_id": "entrance_cam"
}
```

Returns `"already running"` if the camera is already active. Returns HTTP 404 if the camera ID doesn't exist in config.

### Stop Camera

```bash
curl -X POST http://localhost:8000/api/v1/cameras/entrance_cam/stop
```

**Response:**

```json
{
  "status": "stopped",
  "camera_id": "entrance_cam"
}
```

Returns `"not running"` if the camera is already stopped.

### Query Events

```bash
curl "http://localhost:8000/api/v1/events"
```

**Query Parameters:**

| Param | Type | Description | Example |
|-------|------|-------------|---------|
| `camera_id` | string | Filter by camera | `?camera_id=entrance_cam` |
| `event_type` | string | Filter by rule type | `?event_type=zone_enter` |
| `since` | ISO timestamp | Events after this timestamp | `?since=2026-07-05T10:00:00Z` |
| `limit` | int | Max results (1–1000, default 50) | `?limit=100` |
| `offset` | int | Pagination offset (default 0) | `?offset=50` |

**Examples:**

```bash
# All events
curl http://localhost:8000/api/v1/events

# Loitering events from last 2 hours
curl "http://localhost:8000/api/v1/events?event_type=loitering&since=2026-07-05T08:00:00Z"

# Entrance door, last 200 events
curl "http://localhost:8000/api/v1/events?camera_id=entrance_cam&limit=200"

# Pagination: retrieve events 51–100
curl "http://localhost:8000/api/v1/events?limit=50&offset=50"
```

**Response:**

```json
[
  {
    "id": 42,
    "camera_id": "entrance_cam",
    "event": "loitering",
    "person_id": 5,
    "zone": "Lobby Area",
    "zone_id": "zone_lobby",
    "timestamp": "2026-07-05T10:32:18.123456Z",
    "metadata": {
      "duration_seconds": 35
    }
  },
  {
    "id": 41,
    "camera_id": "entrance_cam",
    "event": "zone_enter",
    "person_id": 5,
    "zone": "Door Frame",
    "zone_id": "zone_door_frame",
    "timestamp": "2026-07-05T10:31:43.654321Z",
    "metadata": {}
  }
]
```

### Get Event by ID

```bash
curl http://localhost:8000/api/v1/events/42
```

**Response:** Same as a single event in the list above. Returns HTTP 404 if event doesn't exist.

---

## WebSocket Streaming

### Live Annotated Frames

Connect a WebSocket client to receive annotated JPEG frames in real-time:

```
ws://localhost:8000/ws/{camera_id}
```

**Client Example (Node.js/Browser):**

```javascript
const ws = new WebSocket('ws://localhost:8000/ws/entrance_cam');

ws.onmessage = (event) => {
  const jpegBytes = event.data;  // Binary JPEG data
  
  // Convert to blob and display in <img>
  const blob = new Blob([jpegBytes], { type: 'image/jpeg' });
  const url = URL.createObjectURL(blob);
  document.getElementById('video').src = url;
};

ws.onerror = (error) => {
  console.error('WebSocket error:', error);
};
```

**Features:**
- Sends one frame per ~40ms (configurable)
- Only sends unique frames (skips if frame hasn't changed)
- Binary JPEG encoding (compact, browser-ready)
- Gracefully closes if camera pipeline stops

### MJPEG Stream (Browser-Compatible)

For simpler clients that don't support WebSocket:

```
GET http://localhost:8000/stream/{camera_id}
```

Returns `multipart/x-mixed-replace` stream (works in `<img>` tag):

```html
<img src="http://localhost:8000/stream/entrance_cam" />
```

**Limitations vs. WebSocket:**
- Slightly higher latency (separate HTTP requests per frame)
- Less bandwidth-efficient (full HTTP headers per chunk)
- Works in older browsers

---

## Debug Dashboard

The debug dashboard provides a visual interface for development and testing.

**URL:** `http://localhost:8000/ui/`

**Features:**
- Live video feed (selectable camera)
- Real-time bounding boxes (person detection)
- Tracking IDs (cyan text in top-left of box)
- Zone overlays (green = unoccupied, red = occupied)
- Zone names (labeled at top-left of polygon)
- Event log (table of recent events with timestamps)
- Confidence scores (displayed with bounding boxes)

**Design:**
- Styled as an industrial control-room monitor — nameplate header, instrument-style
  telemetry gauges, bracket-cornered video viewport, ticker-style event log — rather
  than a generic SaaS dashboard template.
- Vanilla HTML/CSS/JS, system font stack only (no external CDN, works air-gapped).
- Single dark theme by deliberate design (this is a monitoring surface meant to be
  glanced at, like a CCTV control room, not a document that should follow OS light/dark).
- Responsive (works on desktop and tablet).

This dashboard is a **read-only demo/monitoring view** — it does not let you create or
edit cameras/zones. Configuration is done via `config/cameras.yaml` (see
[Zone & Rule Configuration](#zone--rule-configuration)). If you're building an app that
lets end users configure zones through a UI, see `INTEGRATION.md`.

---

## Database Schema

SQLite database at `events.db` (configurable via `DB_PATH`):

### Table: `events`

| Column | Type | Description |
|--------|------|-------------|
| `id` | INTEGER PRIMARY KEY | Auto-increment event ID |
| `camera_id` | TEXT NOT NULL | Source camera ID |
| `event_type` | TEXT NOT NULL | 'zone_enter', 'zone_exit', or 'loitering' |
| `person_id` | INTEGER | Track ID of detected person |
| `zone_id` | TEXT | Zone ID from config |
| `zone_name` | TEXT | Zone display name |
| `timestamp` | TEXT NOT NULL | ISO 8601 UTC timestamp (YYYY-MM-DDTHH:MM:SS.ffffffZ) |
| `metadata` | TEXT | JSON object (e.g., `{"duration_seconds": 30}`) |

### Indexes

- `idx_events_camera` on `camera_id` (fast camera-specific queries)
- `idx_events_type` on `event_type` (fast rule-type filtering)
- `idx_events_timestamp` on `timestamp` (fast time-range queries)

### Querying the Database

```bash
# Open SQLite CLI
sqlite3 events.db

# List all events
SELECT * FROM events;

# Count events by camera
SELECT camera_id, COUNT(*) as count FROM events GROUP BY camera_id;

# Count loitering events
SELECT COUNT(*) FROM events WHERE event_type = 'loitering';

# Events in the last hour
SELECT * FROM events WHERE timestamp >= datetime('now', '-1 hour');

# Export to CSV
.mode csv
.output events.csv
SELECT * FROM events;
.quit
```

---

## Environment Variables

### Configuration Variables

| Variable | Default | Type | Description |
|----------|---------|------|-------------|
| `CAMERA_CONFIG` | `config/cameras.yaml` | Path | YAML file defining cameras, zones, rules |
| `YOLO_MODEL` | `yolo11n.pt` | Path | Ultralytics YOLO model file |
| `YOLO_CONFIDENCE` | `0.4` | Float [0–1] | Detection confidence threshold |
| `YOLO_IOU` | `0.5` | Float [0–1] | Intersection-over-Union for NMS |
| `YOLO_DEVICE` | `cpu` | 'cpu' or 'cuda' | Hardware accelerator |
| `DB_PATH` | `events.db` | Path | SQLite database file |
| `API_HOST` | `0.0.0.0` | IP | Bind address for Uvicorn |
| `API_PORT` | `8000` | Int | Port for HTTP/WebSocket |
| `LOG_LEVEL` | `info` | String | Logging verbosity (debug, info, warning, error, critical) |
| `CORS_ORIGINS` | `http://localhost:8000` | Comma-separated list | Allowed browser origins for the API (add the admin/ERP app's origin here) |
| `ADMIN_API_KEY` | *(unset)* | String | If set, required as `X-API-Key` on mutating config endpoints (create/update/delete camera, start/stop, config reload). Unset = open. See `INTEGRATION.md` |

### Setting Variables

**Method 1: `.env` File (Recommended)**

```bash
# .env file in project root
YOLO_DEVICE=cuda
YOLO_CONFIDENCE=0.6
API_PORT=9000
```

**Method 2: Environment Export**

```bash
export YOLO_DEVICE=cuda
export API_PORT=9000
uv run python app.py
```

**Method 3: Command-Line (for uvicorn direct)**

```bash
YOLO_DEVICE=cuda uv run uvicorn vae.api.app:create_app --factory --port 9000
```

---

## Troubleshooting

### App Won't Start

**Error:** `FileNotFoundError: [Errno 2] No such file or directory: 'yolo11n.pt'`

**Solution:** Download the YOLO model:

```bash
uv run python -c "
from ultralytics import YOLO
model = YOLO('yolo11n.pt')  # Downloads if not present
"
# Should see: Downloaded yolo11n.pt to /path/to/.../yolo11n.pt
```

---

### High CPU/Memory Usage

**Symptom:** App consumes 80–100% CPU even with 1 camera.

**Causes & Solutions:**

1. **YOLO_CONFIDENCE too low** — Lowers detection threshold, increases compute.
   ```ini
   YOLO_CONFIDENCE=0.5  # was 0.2; fewer detections = faster
   ```

2. **YOLO_DEVICE=cpu on weak CPU** — Use GPU if available.
   ```ini
   YOLO_DEVICE=cuda     # requires NVIDIA GPU + CUDA
   ```

3. **Large frame resolution** — Resize source video or reduce capture resolution.

4. **Too many zones/rules** — Simplify polygon definitions (fewer vertices).

---

### No Events Detected

**Symptom:** Camera runs, but no events appear in `/api/v1/events`.

**Checks:**

1. **Is the camera running?**
   ```bash
   curl http://localhost:8000/api/v1/cameras | grep -o 'entrance_cam\|is_running'
   ```
   If `is_running: false`, POST to `/start`:
   ```bash
   curl -X POST http://localhost:8000/api/v1/cameras/entrance_cam/start
   ```

2. **Are zone polygons correct?**
   - Open the debug dashboard at `/ui/` and confirm zone overlays appear.
   - If not visible, check polygon coordinates in `cameras.yaml`.

3. **Is YOLO_CONFIDENCE too high?**
   - Lower it to detect more people:
   ```ini
   YOLO_CONFIDENCE=0.3
   ```
   Then restart the app.

4. **Are rules configured?**
   - Ensure `rules:` section in `cameras.yaml` includes at least one rule type.

5. **Check logs:**
   ```bash
   # Restart with debug logging
   LOG_LEVEL=debug uv run python app.py
   ```

---

### RTSP Stream Disconnects

**Symptom:** RTSP camera logs errors, then stops streaming.

**Causes & Solutions:**

1. **Invalid URL** — Test with `ffmpeg`:
   ```bash
   ffplay rtsp://user:pass@192.168.1.100:554/stream
   ```

2. **Firewall blocking RTSP port** — Check port 554 (or custom port) is reachable.

3. **Camera credentials expired** — Reconnect with correct username/password.

4. **Network timeout** — Increase timeout in OpenCV (future enhancement).

Errors are logged; check `LOG_LEVEL=info` output.

---

### WebSocket Connection Drops

**Symptom:** WebSocket client disconnects when camera stops.

**Expected Behavior:** WebSocket closes gracefully with code 1000 (normal closure).

**Solution:** Implement reconnect logic in your client:

```javascript
function connectWebSocket(cameraId, maxRetries = 5) {
  let retries = 0;
  
  function connect() {
    const ws = new WebSocket(`ws://localhost:8000/ws/${cameraId}`);
    
    ws.onmessage = (event) => {
      // Handle frame
    };
    
    ws.onclose = () => {
      if (retries < maxRetries) {
        retries++;
        console.log(`Reconnecting (attempt ${retries}/${maxRetries})...`);
        setTimeout(connect, 2000);  // Retry after 2s
      }
    };
  }
  
  connect();
}

connectWebSocket('entrance_cam');
```

---

### Tests Failing

**Run Tests:**

```bash
uv run pytest tests/ -v
```

**Common Failures:**

1. **ModuleNotFoundError** — Ensure `.env` and `config/cameras.yaml` exist or test fixture mocks them.

2. **Async timeout** — Increase pytest timeout:
   ```bash
   uv run pytest tests/ -v --timeout=10
   ```

3. **Database locked** — Kill any other process using `test_events.db`:
   ```bash
   rm test_events.db 2>/dev/null && uv run pytest tests/ -v
   ```

---

## Running Tests

```bash
# Full test suite
uv run pytest tests/ -v

# Specific test file
uv run pytest tests/test_zones.py -v

# Specific test
uv run pytest tests/test_zones.py::test_zone_manager_containment -v

# With coverage
uv run pytest tests/ --cov=vae --cov-report=term-missing
```

**Test Files:**

- `test_api.py` — REST endpoints, event queries
- `test_tracker.py` — ByteTrack integration, IOU parameter
- `test_zones.py` — Zone containment (including boundary cases)
- `test_rules.py` — Rule engine (enter, exit, loitering state machine)

---

## Known Limitations & Future Work

### Current Limitations

1. **Single FFmpeg transport option** — All RTSP cameras must use the same transport (UDP/TCP). Per-camera config coming in v0.2. (RTSP reconnects do use exponential backoff on failure, so a down camera no longer floods logs.)
2. **No persistent credentials** — RTSP username/password must be in URL (not in secure vault). URLs are masked before being logged.
3. **Single-machine deployment** — No built-in clustering or multi-node federation.
4. **Requires local YOLO model** — Model must be downloaded before first run (no streaming inference).
5. **Cameras/zones/rules are managed via API, not this dashboard** — `config/cameras.yaml` is still the on-disk source of truth, but it's created/updated through `POST`/`PUT`/`DELETE /api/v1/cameras` (with validation and hot-reload — changes to a running camera apply immediately, no restart needed). The `/ui/` debug dashboard here doesn't expose any of this; it's read-only. See `INTEGRATION.md` for the full API and the intended flow for an admin app that lets stakeholders configure zones.

### Planned Enhancements (Phase 9+)

- Configurable tracker (not just ByteTrack)
- Per-camera model/confidence overrides
- Event webhooks (POST to external endpoints)
- MQTT integration (publish events to broker)
- Multi-zone complex rules (AND, OR logic)
- Cloud video ingestion (Azure Blob, S3)
- GPU sharing for multi-camera setups

---

## Support & Contributing

For issues, questions, or contributions:

1. If you're building another application against this engine's API (e.g. an admin
   UI for configuring cameras/zones), read `INTEGRATION.md` first.
2. Run tests locally before proposing changes: `uv run pytest tests/ -v`.

---

## License

Internal use only (PCB ERP integration).
