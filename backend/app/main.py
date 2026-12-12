import asyncio
import logging

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy.exc import IntegrityError

from .config import settings
from .db import session as db
from .observability import BUILD_INFO, DB_UP, RequestMetricsMiddleware, setup_logging
from .routers import admin as admin_router
from .routers import bus_management, late, users

setup_logging(settings.log_level, settings.log_json)
log = logging.getLogger("busplus")

app = FastAPI(title="BusPlus API", version=settings.app_version)

app.add_middleware(RequestMetricsMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

BUILD_INFO.labels(settings.app_version, settings.environment).set(1)

app.include_router(users.router)
app.include_router(bus_management.router)
app.include_router(late.router)
app.include_router(admin_router.router, prefix="/admin", tags=["admin"])


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError):
    """Like FastAPI's default 422, minus the submitted values: the default
    echoes `input` back, which for /register means the user's password."""
    errors = [
        {"loc": list(e.get("loc", ())), "msg": e.get("msg", ""), "type": e.get("type", "")}
        for e in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.exception_handler(IntegrityError)
async def integrity_error(_request: Request, exc: IntegrityError):
    """Duplicate keys or dangling references are a conflict, not a server error."""
    log.info("integrity error: %s", exc.orig.__class__.__name__ if exc.orig else "unknown")
    return JSONResponse(status_code=409, content={"detail": "Conflicts with existing data"})


@app.get("/healthz", tags=["ops"])
async def healthz():
    """Liveness: the process answers. Does not touch the database on purpose,
    so a database outage does not make Kubernetes restart healthy API pods."""
    return {"status": "ok", "version": settings.app_version}


@app.get("/readyz", tags=["ops"])
async def readyz(response: Response):
    """Readiness: can serve traffic, i.e. the database is reachable."""
    try:
        await asyncio.wait_for(db.ping(), timeout=2)
    except Exception as exc:  # noqa: BLE001 - any failure means not ready
        DB_UP.set(0)
        log.warning("readiness check failed: %s", exc.__class__.__name__)
        response.status_code = 503
        return {"status": "unavailable", "database": "down"}
    DB_UP.set(1)
    return {"status": "ready", "database": "up"}


@app.get("/metrics", include_in_schema=False)
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
