"""Authenticated worker callbacks that drive conversion state transitions.

The API is the single owner of conversion state. Callbacks are idempotent: a repeated
completion with the same artifact, or a repeated failure, succeeds without changing state
or re-recording conversion metrics.
"""

from __future__ import annotations

import secrets
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.database import ConversionRecord, get_conversion, get_session
from app.adapters.object_storage import ObjectStorage
from app.api.errors import ApiProblem
from app.domain.conversion import ConversionState, transition
from app.observability import record_conversion_terminal

router = APIRouter(prefix="/internal/v1/conversions", tags=["internal"])


class StrictModel(BaseModel):
    """Base for callback bodies; unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid")


class ProgressUpdate(StrictModel):
    """Progress report; ``progress_percent`` must not decrease."""

    stage: str = Field(
        pattern="^(validating_pdf|extracting_text|preparing_audio|synthesizing_audio)$",
        max_length=64,
    )
    progress_percent: int | None = Field(default=None, ge=0, le=100)


class CompletedArtifact(StrictModel):
    """Completed MP3 reference, verified against stored object metadata before acceptance."""

    object_ref: str = Field(min_length=1, max_length=512)
    media_type: str = Field(pattern="^audio/mpeg$")
    size_bytes: int = Field(gt=0)
    checksum: str = Field(min_length=32, max_length=128)


class FailureReport(StrictModel):
    """Terminal failure using one of the safe, user-facing failure codes."""

    code: str = Field(
        pattern="^(unsupported_pdf|no_extractable_text|provider_unavailable|provider_rejected_request|synthesis_failed|processing_timeout)$"
    )


async def authorize_worker(request: Request, authorization: str | None = Header(default=None)):
    """Require the shared worker bearer token, compared in constant time."""
    token = request.app.state.settings.worker_token
    supplied = (
        authorization.removeprefix("Bearer ").strip()
        if authorization and authorization.startswith("Bearer ")
        else ""
    )
    if not token or not secrets.compare_digest(supplied, token):
        raise ApiProblem(
            status.HTTP_401_UNAUTHORIZED, "unauthorized", "Worker authentication failed."
        )


async def _load(session: AsyncSession, conversion_id: str) -> ConversionRecord:
    record = await get_conversion(session, conversion_id)
    if record is None:
        raise ApiProblem(status.HTTP_404_NOT_FOUND, "not_found", "Conversion not found.")
    return record


@router.post("/{conversion_id}/progress", status_code=204, dependencies=[Depends(authorize_worker)])
async def report_progress(
    conversion_id: str,
    update: ProgressUpdate,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_session),
):
    record = await _load(session, conversion_id)
    if record.deployment_id != request.app.state.settings.deployment_id:
        raise ApiProblem(status.HTTP_404_NOT_FOUND, "not_found", "Conversion not found.")
    state = ConversionState(record.state)
    if state in {ConversionState.COMPLETED, ConversionState.FAILED, ConversionState.EXPIRED}:
        raise ApiProblem(status.HTTP_409_CONFLICT, "terminal_conversion")
    if state is ConversionState.QUEUED:
        record.state = transition(state, ConversionState.PROCESSING).value
    if (
        update.progress_percent is not None
        and record.progress_percent is not None
        and update.progress_percent < record.progress_percent
    ):
        raise ApiProblem(status.HTTP_409_CONFLICT, "non_monotonic_progress")
    record.progress_stage = update.stage
    record.progress_percent = update.progress_percent
    record.updated_at = datetime.now(UTC)
    await session.commit()
    response.headers["Cache-Control"] = "no-store"


@router.post("/{conversion_id}/complete", status_code=204, dependencies=[Depends(authorize_worker)])
async def complete_conversion(
    conversion_id: str,
    artifact: CompletedArtifact,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    record = await _load(session, conversion_id)
    if record.deployment_id != request.app.state.settings.deployment_id:
        raise ApiProblem(status.HTTP_404_NOT_FOUND, "not_found", "Conversion not found.")
    state = ConversionState(record.state)
    if state is ConversionState.COMPLETED:
        if record.audio_object_ref == artifact.object_ref and record.checksum == artifact.checksum:
            return
        raise ApiProblem(status.HTTP_409_CONFLICT, "terminal_conversion")
    if state is not ConversionState.PROCESSING:
        raise ApiProblem(status.HTTP_409_CONFLICT, "invalid_conversion_state")
    expected = f"{record.deployment_id}/{record.id}/podpost_audio"
    storage: ObjectStorage = request.app.state.storage
    if artifact.object_ref != expected:
        raise ApiProblem(status.HTTP_409_CONFLICT, "invalid_artifact_scope")
    try:
        metadata = await storage.head(artifact.object_ref)
    except Exception:
        raise ApiProblem(status.HTTP_409_CONFLICT, "artifact_unavailable") from None
    if (
        metadata.get("ContentLength") != artifact.size_bytes
        or metadata.get("ContentType") != artifact.media_type
        or metadata.get("Metadata", {}).get("sha256") != artifact.checksum
    ):
        raise ApiProblem(status.HTTP_409_CONFLICT, "artifact_metadata_mismatch")
    record.state = transition(state, ConversionState.COMPLETED).value
    record.progress_stage = "completed"
    record.progress_percent = 100
    record.audio_object_ref = artifact.object_ref
    record.audio_size_bytes = artifact.size_bytes
    record.checksum = artifact.checksum
    record.updated_at = datetime.now(UTC)
    await session.commit()
    record_conversion_terminal(record.created_at, request.app.state.settings.speech_provider)
    try:
        await storage.delete(record.source_object_ref)
    except Exception:
        request.app.state.logger.warning("Temporary source cleanup failed")


@router.post("/{conversion_id}/fail", status_code=204, dependencies=[Depends(authorize_worker)])
async def fail_conversion(
    conversion_id: str,
    failure: FailureReport,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    record = await _load(session, conversion_id)
    if record.deployment_id != request.app.state.settings.deployment_id:
        raise ApiProblem(status.HTTP_404_NOT_FOUND, "not_found", "Conversion not found.")
    state = ConversionState(record.state)
    if state in {ConversionState.COMPLETED, ConversionState.EXPIRED}:
        raise ApiProblem(status.HTTP_409_CONFLICT, "terminal_conversion")
    if state is ConversionState.FAILED:
        return
    record.state = transition(state, ConversionState.FAILED).value
    record.failure_code = failure.code
    record.progress_stage = "failed"
    record.updated_at = datetime.now(UTC)
    await session.commit()
    record_conversion_terminal(
        record.created_at, request.app.state.settings.speech_provider, failure.code
    )
    storage: ObjectStorage = request.app.state.storage
    for key in (record.source_object_ref, record.audio_object_ref):
        if key:
            try:
                await storage.delete(key)
            except Exception:
                request.app.state.logger.warning("Temporary artifact cleanup failed")
    record.audio_object_ref = None
    record.audio_size_bytes = None
    await session.commit()
