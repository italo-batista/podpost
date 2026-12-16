"""Kubernetes liveness and readiness probes."""

from fastapi import APIRouter, Request, Response, status
from sqlalchemy import text

router = APIRouter(tags=["health"])


@router.get("/health/live")
async def liveness():
    """Report that the process is running; never checks dependencies."""
    return {"status": "alive"}


@router.get("/health/ready")
async def readiness(request: Request, response: Response):
    """Report ready only when configuration is valid and all dependencies respond."""
    settings = request.app.state.settings
    errors = settings.validation_errors()
    if errors:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not_ready", "missing_configuration": errors}
    try:
        async with request.app.state.sessions() as session:
            await session.execute(text("SELECT 1"))
        await request.app.state.broker.check()
        await request.app.state.storage.check()
    except Exception as error:
        request.app.state.logger.warning(
            "Readiness dependency check failed: %s", type(error).__name__
        )
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not_ready", "dependencies": "unavailable"}
    return {"status": "ready", "host": settings.public_host}
