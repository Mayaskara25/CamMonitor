# Graph Report - .  (2026-07-13)

## Corpus Check
- Corpus is ~14,814 words - fits in a single context window. You may not need a graph.

## Summary
- 276 nodes · 468 edges · 43 communities (22 shown, 21 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 53 edges (avg confidence: 0.66)
- Token cost: 74,477 input · 0 output

## Community Hubs (Navigation)
- Rule/Tracker/Zone Tests
- Input Source Factory
- API Models & Auth
- UI Dashboard Frontend
- Analytics Engine Core
- API Endpoint Tests
- Config Validation Tests
- API/Stream Endpoints & Pipeline
- RTSP Reconnect Tests
- Camera/Zone Config
- Env Vars & CORS Security
- RTSP Known Limitations
- Event Polling & Frontend Bugs
- VAE Project Identity
- Resolved Tracker Bugs
- Dead Detection Code
- DB Connection Issues
- Thread Safety Bugs
- Env Read in Constructor
- External Admin UI
- Camera CRUD Endpoints
- Camera State Semantics
- Resolved Zone Bug
- Resolved Zone Boundary Bug
- Resolved Env Mutation Bug
- Resolved RTSP Silent Failure
- Resolved Dotenv Bug
- Resolved Config Reread Bug
- Event Dataclass Dual-Use
- Duplicated Source Mapping
- Bare Except Handlers
- Project Name
- FastAPI Framework

## God Nodes (most connected - your core abstractions)
1. `CameraPipeline` - 24 edges
2. `AnalyticsEngine` - 21 edges
3. `validate_camera_config()` - 19 edges
4. `FrameSource` - 18 edges
5. `TrackedObject` - 18 edges
6. `ConfigValidationError` - 17 edges
7. `EventStore` - 16 edges
8. `RTSPSource` - 14 edges
9. `ReconcileOutcome` - 9 edges
10. `create_source()` - 9 edges

## Surprising Connections (you probably didn't know these)
- `Zone & Rule Configuration` --semantically_similar_to--> `zone_paint_room zone`  [INFERRED] [semantically similar]
  README.md → config/cameras.yaml
- `VAE debug dashboard page (index.html)` --conceptually_related_to--> `/ui/ read-only debug dashboard`  [INFERRED]
  vae/ui/index.html → INTEGRATION.md
- `VAE debug dashboard page (index.html)` --conceptually_related_to--> `Debug dashboard (/ui/)`  [INFERRED]
  vae/ui/index.html → README.md
- `test_api_endpoints()` --calls--> `Event`  [EXTRACTED]
  tests/test_api.py → vae/rules/rule_engine.py
- `test_camera_crud_and_reload()` --calls--> `create_app()`  [EXTRACTED]
  tests/test_config_api.py → vae/api/app.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Critical bugs resolved in issues.txt (dead code, IOU env, silent insert errors)** — issues_bug1_dead_yolodetector, issues_bug2_yolo_iou_env, issues_bug3_event_insert_swallowed [EXTRACTED 1.00]
- **Critical severity issues in new_issues.txt (CORS, DB pooling, logging, Event coupling)** — new_issues_c1_cors_wildcard, new_issues_c2_db_connection_pooling, new_issues_c3_no_logging_config, new_issues_c4_event_dataclass_coupling [EXTRACTED 1.00]
- **README, INTEGRATION.md, and index.html jointly describe the VAE debug dashboard's role and limits** — readme_debug_dashboard, integration_debug_dashboard, vae_ui_index_dashboard [INFERRED 0.85]

## Communities (43 total, 21 thin omitted)

### Community 0 - "Rule/Tracker/Zone Tests"
Cohesion: 0.12
Nodes (15): Future, test_rule_engine_enter_exit_loitering(), test_byte_tracker(), test_zone_manager_containment(), CameraPipeline, ndarray, Event, RuleConfig (+7 more)

### Community 1 - "Input Source Factory"
Cohesion: 0.09
Nodes (13): ABC, create_source(), FileSource, ndarray, FrameSource, ndarray, Read a frame. Returns (success, frame)., Release the frame source. (+5 more)

### Community 2 - "API Models & Auth"
Cohesion: 0.17
Nodes (24): BaseModel, require_api_key(), CameraDetailResponse, CameraResponse, CameraWriteRequest, EventResponse, ReconcileError, ReconcileResult (+16 more)

### Community 3 - "UI Dashboard Frontend"
Cohesion: 0.09
Nodes (25): btnRefresh, btnStart, btnStop, cameraSelect, clockEl, connectWebSocket(), ctx, eventLogBody (+17 more)

### Community 4 - "Analytics Engine Core"
Cohesion: 0.15
Nodes (5): AnalyticsEngine, Public, lock-guarded entrypoint. Diffs new_cameras_cfg against the         curre, ReconcileOutcome, EventStore, _row_to_dict()

### Community 5 - "API Endpoint Tests"
Cohesion: 0.16
Nodes (13): FastAPI, test_api_endpoints(), test_camera_crud_and_reload(), test_mutating_routes_require_api_key_when_configured(), create_app(), lifespan(), get_event_by_id(), get_events() (+5 more)

### Community 6 - "Config Validation Tests"
Cohesion: 0.28
Nodes (14): Exception, test_empty_file_source_value_rejected(), test_loitering_rule_with_non_positive_threshold_rejected(), test_missing_id_rejected(), test_non_integer_webcam_source_value_rejected(), test_rule_referencing_unknown_zone_rejected(), test_unknown_rule_type_rejected(), test_unknown_source_type_rejected() (+6 more)

### Community 7 - "API/Stream Endpoints & Pipeline"
Cohesion: 0.12
Nodes (17): /ui/ read-only debug dashboard, GET /api/v1/events query endpoint, /stream and /ws live frame endpoints, N10: hardcoded cam_01 <option> in index.html, N9: index.html loads external Google Fonts CDN, ByteTrack object tracker, Frame acquisition -> detection -> zone -> rule -> persistence -> API pipeline, Debug dashboard (/ui/) (+9 more)

### Community 8 - "RTSP Reconnect Tests"
Cohesion: 0.19
Nodes (6): _AlwaysFailingCap, test_rtsp_backoff_wait_is_interrupted_by_stop_event(), test_rtsp_backoff_wait_without_stop_event_still_waits(), _mask_credentials(), ndarray, RTSPSource

### Community 9 - "Camera/Zone Config"
Cohesion: 0.38
Nodes (7): cam_01 (Entrance) camera entry, config/cameras.yaml camera config file, zone_paint_room zone, Camera document shape (id/zones/rules), POST /api/v1/config/reload, I2: no schema validation of cameras.yaml on startup, Zone & Rule Configuration

### Community 10 - "Env Vars & CORS Security"
Cohesion: 0.40
Nodes (5): ADMIN_API_KEY mutating-endpoint auth, CORS_ORIGINS configuration, C1: CORS allow_origins=['*'] with allow_credentials=True, C3: LOG_LEVEL read but never configured (logging.basicConfig missing), Environment variables (YOLO_*, LOG_LEVEL, CORS_ORIGINS, ADMIN_API_KEY)

### Community 11 - "RTSP Known Limitations"
Cohesion: 0.50
Nodes (4): I3: RTSP reconnect has no backoff/retry limit, N7: RTSP URL with credentials logged in error messages, Known Limitations & Future Work, RTSP input source (auto-reconnect)

## Knowledge Gaps
- **29 isolated node(s):** `video-analytics-engine`, `videoCanvas`, `ctx`, `streamPlaceholder`, `cameraSelect` (+24 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **21 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `CameraPipeline` connect `Rule/Tracker/Zone Tests` to `Input Source Factory`, `API Models & Auth`, `Analytics Engine Core`, `Config Validation Tests`?**
  _High betweenness centrality (0.103) - this node is a cross-community bridge._
- **Why does `FrameSource` connect `Input Source Factory` to `RTSP Reconnect Tests`, `Rule/Tracker/Zone Tests`?**
  _High betweenness centrality (0.096) - this node is a cross-community bridge._
- **Why does `RTSPSource` connect `RTSP Reconnect Tests` to `Input Source Factory`?**
  _High betweenness centrality (0.060) - this node is a cross-community bridge._
- **Are the 10 inferred relationships involving `CameraPipeline` (e.g. with `AnalyticsEngine` and `ReconcileOutcome`) actually correct?**
  _`CameraPipeline` has 10 INFERRED edges - model-reasoned connections that need verification._
- **Are the 3 inferred relationships involving `AnalyticsEngine` (e.g. with `ConfigValidationError` and `CameraPipeline`) actually correct?**
  _`AnalyticsEngine` has 3 INFERRED edges - model-reasoned connections that need verification._
- **Are the 4 inferred relationships involving `FrameSource` (e.g. with `FileSource` and `RTSPSource`) actually correct?**
  _`FrameSource` has 4 INFERRED edges - model-reasoned connections that need verification._
- **Are the 6 inferred relationships involving `TrackedObject` (e.g. with `CameraPipeline` and `Event`) actually correct?**
  _`TrackedObject` has 6 INFERRED edges - model-reasoned connections that need verification._