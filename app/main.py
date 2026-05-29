"""FastAPI application entry point.

Run locally with:
    uvicorn app.main:app --reload
Or via Docker Compose:
    docker compose up --build
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator

from app.config import settings
from app.db import init_db
from app.logging_setup import configure_logging, get_logger
from app.routes import events, incidents, migrations

configure_logging(settings.LOG_LEVEL)
log = get_logger("signalops.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("startup_begin")
    init_db()
    log.info("startup_complete")
    yield
    log.info("shutdown_complete")


app = FastAPI(
    title="SignalOps",
    description="A tiny observability and incident ingestion API.",
    version="0.1.0",
    lifespan=lifespan,
)

Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)


@app.get("/healthz", tags=["meta"])
def healthz() -> dict[str, str]:
    """Liveness probe. Returns 200 as long as the process is up."""
    return {"status": "ok"}


app.include_router(events.router, prefix="/api/v1", tags=["events"])
app.include_router(incidents.router, prefix="/api/v1", tags=["incidents"])
app.include_router(migrations.router, prefix="/api/v1", tags=["migrations"])
