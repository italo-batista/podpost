from fastapi import APIRouter, Request, Response, status
from sqlalchemy import text

router = APIRouter(tags=["health"])


@router.get("/health/live")
async def liveness():
    return {"status": "alive"}


@router.get("/health/ready")
async def readiness(request: Request, response: Response):
    settings = request.app.state.settings
    errors = settings.validation_errors()
    if errors:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not_ready", "missing_configuration": errors}
    try:
        async with request.app.state.sessions() as session:
            await session.execute(text("SELECT 1"))
        await request.app.state.broker.check()
        async with request.app.state.storage._client() as client:
            await client.head_bucket(Bucket=settings.object_storage_bucket)
    except Exception as error:
        request.app.state.logger.warning(
            "Readiness dependency check failed: %s", type(error).__name__
        )
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not_ready", "dependencies": "unavailable"}
    return {"status": "ready", "host": settings.public_host}
