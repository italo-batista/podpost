"""Public, browser-safe instance configuration."""

from fastapi import APIRouter, Request

from app.api.errors import ApiProblem

router = APIRouter(prefix="/api/v1", tags=["public"])


@router.get("/config")
async def get_public_configuration(request: Request):
    """Return upload limits and provider disclosure, or 503 when unconfigured."""
    settings = request.app.state.settings
    if settings.validation_errors():
        raise ApiProblem(
            503, "configuration_unavailable", "Esta instância ainda não está configurada."
        )
    return settings.public_configuration()
