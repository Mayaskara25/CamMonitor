from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import logging
import os
from dotenv import load_dotenv

from vae.engine import AnalyticsEngine
from vae.api.routes import cameras, events, stream, config

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "info").upper(),
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    config_path = os.getenv("CAMERA_CONFIG", "config/cameras.yaml")
    engine = AnalyticsEngine(config_path)
    app.state.engine = engine
    await engine.start()
    yield
    await engine.stop()

def create_app() -> FastAPI:
    app = FastAPI(
        title="Video Analytics Engine API",
        description="Standalone Video Analytics Platform providing Real-Time Person Detection, Tracking, and Zone Rules",
        version="0.1.0",
        lifespan=lifespan
    )
    
    cors_origins = [
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "http://localhost:8000").split(",")
        if origin.strip()
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    app.include_router(cameras.router, prefix="/api/v1/cameras", tags=["Cameras"])
    app.include_router(events.router, prefix="/api/v1/events", tags=["Events"])
    app.include_router(stream.router, tags=["Streaming"])
    app.include_router(config.router, prefix="/api/v1/config", tags=["Config"])
    
    @app.get("/health", tags=["Health"])
    async def health():
        return {"status": "ok"}
        
    ui_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "ui")
    if os.path.exists(ui_dir):
        app.mount("/ui", StaticFiles(directory=ui_dir, html=True), name="ui")
        
    return app
