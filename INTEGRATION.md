# Integrating with the Video Analytics Engine

This document is for whoever builds the **other application** that talks to this
engine — e.g. an admin UI where PCB stakeholders view cameras and configure zones.
It describes the API surface as it exists today, and is explicit about what is
**not** built yet so you don't assume more than is there.

---

## 1. What this service is / isn't

The Video Analytics Engine (VAE) is a standalone, headless backend. It:

- captures frames from webcam/file/RTSP sources,
- detects and tracks people (YOLO11n + ByteTrack),
- evaluates zone rules (enter/exit/loitering),
- persists events to SQLite,
- exposes all of the above over HTTP, WebSocket, and MJPEG.

It is **not**:

- an admin UI — `/ui/` is a read-only demo/monitoring dashboard, not a
  configuration tool. Camera/zone configuration is done entirely through the API
  described in §5, and your admin app is expected to be the UI for it.
- authenticated by default — there is no login or user model. Mutating
  endpoints (create/update/delete camera, start/stop, config reload) can
  optionally be gated with a shared API key (see §5.4); read endpoints
  (`GET /cameras`, `GET /events`, `/stream`, `/ws`) are always open. If you
  don't set an API key, put the service behind your own gateway/network
  boundary before exposing it beyond a trusted network.

## 2. Network & CORS

- Base URL: `http://<host>:<API_PORT>` (default `http://localhost:8000`).
- If your admin app calls this API directly from browser JavaScript, its origin
  must be added to `CORS_ORIGINS` in `.env` (comma-separated), e.g.:
  ```ini
  CORS_ORIGINS=http://localhost:8000,https://admin.yourcompany.internal
  ```
  If your admin app calls this API from a backend/server process instead (no
  browser involved), CORS doesn't apply and this step isn't needed.

## 3. Endpoint reference

All REST endpoints return JSON. Endpoints marked 🔑 require the `X-API-Key`
header when `ADMIN_API_KEY` is configured (see §5.4); all others are always open.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness check → `{"status": "ok"}` |
| `GET` | `/api/v1/cameras` | List configured cameras and their running state |
| `GET` | `/api/v1/cameras/{camera_id}` | Full camera detail, including zones and rules |
| `POST` 🔑 | `/api/v1/cameras` | Create a camera (with its zones/rules) |
| `PUT` 🔑 | `/api/v1/cameras/{camera_id}` | Replace a camera's full config (zones/rules included) |
| `DELETE` 🔑 | `/api/v1/cameras/{camera_id}` | Remove a camera |
| `POST` 🔑 | `/api/v1/cameras/{camera_id}/start` | Start a camera's pipeline (ephemeral - doesn't change `enabled`) |
| `POST` 🔑 | `/api/v1/cameras/{camera_id}/stop` | Stop a camera's pipeline (ephemeral - doesn't change `enabled`) |
| `POST` 🔑 | `/api/v1/config/reload` | Re-read `config/cameras.yaml` from disk and apply changes |
| `GET` | `/api/v1/events` | Query events (filters below) |
| `GET` | `/api/v1/events/{event_id}` | Get a single event by id |
| `GET` | `/stream/{camera_id}` | MJPEG live feed (`<img src="...">`-compatible) |
| `WS` | `/ws/{camera_id}` | Live annotated JPEG frames, one binary message per frame |

### `GET /api/v1/cameras`

```json
[
  {
    "id": "entrance_cam",
    "name": "Entrance Door",
    "source_type": "webcam",
    "source_value": 0,
    "enabled": true,
    "is_running": true
  }
]
```

### `POST /api/v1/cameras/{camera_id}/start` / `/stop` 🔑

```json
{ "status": "started", "camera_id": "entrance_cam" }
```

`status` is one of `started`, `already running`, `stopped`, `not running`.
These are ephemeral - see [§5.3](#53-startstop-vs-enabled--two-different-things)
for how this differs from `enabled` in the camera document. Returns `404` if
`camera_id` isn't configured, `400` if the camera's config fails validation,
`500` if the source fails to open (e.g. webcam busy, file missing, RTSP
unreachable).

### `GET /api/v1/events`

Query params (all optional): `camera_id`, `event_type` (`zone_enter` | `zone_exit`
| `loitering`), `since` (ISO 8601 timestamp), `limit` (1–1000, default 50),
`offset` (default 0). Results are newest-first.

```json
[
  {
    "id": 42,
    "camera_id": "entrance_cam",
    "event": "loitering",
    "person_id": 5,
    "zone": "Lobby Area",
    "zone_id": "zone_lobby",
    "timestamp": "2026-07-13T10:32:18.123456Z",
    "metadata": { "duration_seconds": 35 }
  }
]
```

### `GET /api/v1/events/{event_id}`

Same shape as one item above. `404` if the id doesn't exist.

### `GET /stream/{camera_id}` and `WS /ws/{camera_id}`

Both stream annotated JPEG frames (bounding boxes, track IDs, zone overlays
already drawn in) for a running camera. Use MJPEG for a simple `<img>` tag; use
the WebSocket for lower latency / binary frame handling in a custom client.
`404`/close-code `1008` if the camera pipeline isn't running.

## 4. Event polling pattern

There's no push/webhook mechanism yet — poll `GET /api/v1/events`. Recommended
pattern (this is exactly what `vae/ui/app.js` does):

1. Keep track of the last event `id` or `timestamp` you've seen.
2. Poll `GET /api/v1/events?since=<last_seen_timestamp>&limit=50` every 1-2s.
3. Track seen event `id`s in a set to avoid double-processing on overlapping polls.

## 5. Camera & zone configuration

**This is the part to read carefully if your app's job is to let PCB
stakeholders configure zones.**

Cameras, zones, and rules are managed entirely through the API below.
`config/cameras.yaml` is still the on-disk source of truth (git-diffable,
human-editable if you ever need to), but you no longer need to touch it or
restart the process — writes through the API persist to it and take effect on
the running engine immediately.

### 5.1 Camera document shape

Used as the request body for create/update and returned by
`GET /api/v1/cameras/{camera_id}`:

```json
{
  "id": "entrance_cam",
  "name": "Entrance Door",
  "source_type": "webcam",
  "source_value": 0,
  "enabled": true,
  "zones": [
    {
      "id": "zone_lobby",
      "name": "Lobby Area",
      "polygon": [[320, 100], [800, 100], [800, 600], [320, 600]]
    }
  ],
  "rules": [
    { "type": "zone_enter", "zone_id": "zone_lobby" },
    { "type": "loitering", "zone_id": "zone_lobby", "threshold_seconds": 30 }
  ]
}
```

- `source_type` is `webcam` | `file` | `rtsp`; `source_value` is a device index
  (webcam), file path (file), or URL (rtsp).
- `enabled: false` keeps the camera in the list but never starts its pipeline
  (distinct from calling `/stop`, which is ephemeral — see 5.3).
- Each zone's `polygon` needs ≥3 `[x, y]` vertices in the camera's **raw source
  pixel space**, not normalized 0-1. If your admin app lets someone draw a zone
  over the live feed, derive this mapping from the actual received frame's
  pixel dimensions (e.g. the `<img>`/`<canvas>` element's natural width/height
  once a frame has loaded from `/stream/{camera_id}` or `/ws/{camera_id}`) —
  don't assume a fixed resolution, webcams/RTSP sources vary.
- Every rule's `zone_id` must reference a zone in the same document; `loitering`
  rules require a positive `threshold_seconds`.

### 5.2 Create / update / delete

```
POST   /api/v1/cameras                  body: camera document above → 201
PUT    /api/v1/cameras/{camera_id}      body: full replacement document → 200
DELETE /api/v1/cameras/{camera_id}                                     → 204
```

- `POST` returns `409` if the id already exists, `400` if the document fails
  validation (bad `source_type`, <3-vertex zone, rule referencing an unknown
  zone, non-positive loitering threshold, etc.) — nothing is written on `400`.
- `PUT` replaces the *entire* camera document (zones and rules included) —
  it's not a partial patch. Submit the full document, including zones you
  don't want changed. Returns `404` if the camera doesn't exist, `400` if
  invalid.
- If the camera was running and the update actually changes its config, the
  engine stops the old pipeline and starts a new one with the new zones/rules
  (a brief gap in the video stream, generally sub-second locally). If nothing
  changed, the running pipeline is left untouched — you can safely `PUT` the
  same document repeatedly without interrupting the stream.
- `DELETE` stops the pipeline (if running) and removes the camera from
  `config/cameras.yaml`.
- All three respond with (or, for `POST`/`PUT`) include a reconcile summary:
  `{"applied": ["entrance_cam"], "errors": []}` — `errors` is normally empty
  for a single-camera call (invalid input is rejected with `400` before
  anything is touched); it's more relevant for `/config/reload` below, which
  processes a whole file that could contain multiple bad entries.

### 5.3 Start/stop vs. enabled — two different things

`POST .../start` and `.../stop` are **ephemeral**: they start or stop a
camera's pipeline for the current process lifetime without changing its
persisted `enabled` flag. Use them for "pause this camera for a bit."

`PUT` with `enabled: false` is **persistent**: the camera won't auto-start on
the next engine restart until you `PUT` it back to `enabled: true`. Use this
for "this camera is decommissioned" or "not installed yet."

### 5.4 Reload from disk

```
POST /api/v1/config/reload
```

Re-reads `config/cameras.yaml` and reconciles the running engine against it,
without persisting anything back (the file is already the source of truth).
Useful if you edit the file directly (deploy tooling, backup restore, a human
with SSH access) instead of going through the write API. Returns the same
`{"applied": [...], "errors": [...]}` shape — here `errors` can be non-empty
per-camera without failing the whole reload, matching the "skip the bad
camera, keep the rest running" behavior used at startup.

### 5.5 Auth for mutating endpoints

Set `ADMIN_API_KEY` in `.env` to require an `X-API-Key: <value>` header on
every 🔑-marked endpoint in §3 (create/update/delete camera, start/stop,
config reload). If `ADMIN_API_KEY` is unset, these endpoints stay open — this
is a deliberate default so a local/demo deployment doesn't require extra setup,
but **set it before exposing this service beyond a trusted network**, since
`DELETE /api/v1/cameras/{id}` and arbitrary `source_value` (RTSP URL, file
path) are real capabilities once reachable. Read endpoints are never gated.

## 6. Error handling summary

| Situation | Response |
|---|---|
| Unknown `camera_id` on start/stop/update/delete | `404` |
| Camera id already exists on create | `409` |
| Camera document fails validation (bad `source_type`, <3-vertex zone, rule referencing unknown zone, non-positive loitering threshold, etc.) | `400` on create/update; on `/start` (legacy path) or `/config/reload`, that camera is skipped and reported in `errors`, others keep running |
| Missing/invalid `X-API-Key` (when `ADMIN_API_KEY` is set) | `401` |
| Source fails to open (webcam busy, file missing, RTSP unreachable) | `500` on `/start`; at engine startup/reload, logged and reported, other cameras keep running |
| Unknown `event_id` | `404` |
| Camera pipeline not running | `/stream` and `/ws` return `404` / close code `1008` |
