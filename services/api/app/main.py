from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.adapters.broker import JobBroker
from app.adapters.config import get_settings
from app.adapters.database import create_database, initialize_database
from app.adapters.logging import configure_logging
from app.adapters.object_storage import ObjectStorage
from app.adapters.retention import retention_loop
from app.api import conversions, health, internal_callbacks, public_config
from app.api.errors import ApiProblem

logger = logging.getLogger("podpost")


@asynccontextmanager
async def lifespan(application: FastAPI):
    configure_logging()
    settings = get_settings()
    application.state.settings = settings
    application.state.logger = logger
    application.state.startup_error = None
    application.state.engine = None
    application.state.sessions = None
    application.state.storage = None
    application.state.broker = None
    application.state.retention_task = None
    if not settings.validation_errors():
        try:
            engine, sessions = create_database(settings.database_url)
            application.state.engine = engine
            application.state.sessions = sessions
            await initialize_database(engine)
            application.state.storage = ObjectStorage(settings)
            application.state.broker = JobBroker(settings)
            application.state.retention_task = asyncio.create_task(
                retention_loop(sessions, application.state.storage, logger)
            )
        except Exception as error:
            application.state.startup_error = type(error).__name__
            logger.warning("Application dependency initialization failed: %s", type(error).__name__)
            if application.state.engine:
                await application.state.engine.dispose()
                application.state.engine = None
                application.state.sessions = None
    yield
    if application.state.retention_task:
        application.state.retention_task.cancel()
        try:
            await application.state.retention_task
        except asyncio.CancelledError:
            pass
    if application.state.broker:
        await application.state.broker.close()
    if application.state.engine:
        await application.state.engine.dispose()


app = FastAPI(title="PodPost API", version="1.0.0", lifespan=lifespan)
app.include_router(health.router)
app.include_router(public_config.router)
app.include_router(conversions.router)
app.include_router(internal_callbacks.router)


@app.exception_handler(ApiProblem)
async def problem_handler(request: Request, error: ApiProblem):
    return JSONResponse(
        status_code=error.status_code,
        content=error.detail,
        headers=error.headers,
    )


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response
