"""Public conversion API: upload, status, SSE progress, and audio download.

Conversion IDs are unguessable capabilities; possession of an ID grants access to that
conversion within the current deployment.
"""

from __future__ import annotations

import asyncio
import json
import re
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import PurePath

from fastapi import APIRouter, Depends, Request, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.config import Settings
from app.adapters.database import (
    ConversionRecord,
    get_session,
    utcnow,
)
from app.adapters.database import get_conversion as fetch_conversion
from app.adapters.limits import LimitExceeded, check_conversion_capacity, check_request_rate
from app.adapters.object_storage import ObjectStorage
from app.api.errors import ApiProblem, rate_limit_problem
from app.application.pdf_validation import UploadValidationError, validate_upload_pdf
from app.domain.conversion import ConversionState, can_download, transition

router = APIRouter(prefix="/api/v1/conversions", tags=["conversions"])
MAX_FILENAME_LENGTH = 255


def _failure_message(code: str | None) -> str:
    messages = {
        "unsupported_pdf": "Este PDF não é compatível. Envie um PDF válido e sem senha.",
        "no_extractable_text": "Não encontramos texto selecionável neste PDF.",
        "provider_unavailable": (
            "O serviço de áudio está temporariamente indisponível. Tente novamente."
        ),
        "provider_rejected_request": (
            "O serviço de áudio não aceitou este documento. Tente outro PDF."
        ),
        "synthesis_failed": "Não foi possível concluir o áudio. Tente novamente.",
        "processing_timeout": "A conversão demorou mais que o esperado. Tente novamente.",
    }
    return messages.get(code or "", "Não foi possível concluir esta conversão. Tente novamente.")


def _safe_filename(filename: str | None) -> str:
    name = PurePath((filename or "documento.pdf").replace("\\", "/")).name
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    return (name or "documento.pdf")[:MAX_FILENAME_LENGTH]


def _public_conversion(record: ConversionRecord) -> dict:
    body = {
        "id": record.id,
        "state": record.state,
        "stage": record.progress_stage,
        "progress_percent": record.progress_percent,
        "created_at": record.created_at.isoformat(),
        "updated_at": record.updated_at.isoformat(),
        "expires_at": record.expires_at.isoformat(),
        "failure": (
            {"code": record.failure_code, "message": _failure_message(record.failure_code)}
            if record.failure_code
            else None
        ),
        "events_url": f"/api/v1/conversions/{record.id}/events",
        "audio_url": f"/api/v1/conversions/{record.id}/audio"
        if can_download(ConversionState(record.state))
        else None,
    }
    return body


async def _expire_if_needed(
    record: ConversionRecord, session: AsyncSession, storage: ObjectStorage, logger
) -> bool:
    """Expire a past-retention conversion and delete its artifacts; return whether it expired."""
    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if datetime.now(UTC) < expires_at:
        return False
    state = ConversionState(record.state)
    if state is not ConversionState.EXPIRED:
        record.state = transition(state, ConversionState.EXPIRED).value
        record.progress_stage = "expired"
        record.updated_at = utcnow()
        await session.commit()
    for key in (record.source_object_ref, record.audio_object_ref):
        if key:
            try:
                await storage.delete(key)
            except Exception:
                logger.warning("Expired artifact cleanup failed")
    record.audio_object_ref = None
    record.audio_size_bytes = None
    await session.commit()
    return True


async def _load_conversion(
    conversion_id: str, session: AsyncSession, request: Request
) -> ConversionRecord:
    record = await fetch_conversion(session, conversion_id)
    if record is None or record.deployment_id != request.app.state.settings.deployment_id:
        raise ApiProblem(status.HTTP_404_NOT_FOUND, "not_found", "Conversion not found.")
    if await _expire_if_needed(
        record, session, request.app.state.storage, request.app.state.logger
    ):
        raise ApiProblem(status.HTTP_404_NOT_FOUND, "expired", "This conversion has expired.")
    return record


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def create_conversion(
    request: Request,
    file: UploadFile,
    session: AsyncSession = Depends(get_session),
):
    """Validate and accept a PDF, store it, and queue a conversion job.

    Limits and PDF checks run before anything is stored. If storage, persistence, or
    queueing fails, the source object is removed and 503 is returned.
    """
    settings: Settings = request.app.state.settings
    if settings.validation_errors():
        raise ApiProblem(
            503, "configuration_unavailable", "Esta instância ainda não está configurada."
        )
    try:
        await check_request_rate(session, settings.deployment_id, settings.max_requests)
    except LimitExceeded as error:
        raise rate_limit_problem(str(error)) from None

    content = await file.read(settings.max_upload_bytes + 1)
    await file.close()
    if len(content) > settings.max_upload_bytes:
        raise ApiProblem(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            "upload_too_large",
            f"O arquivo excede o limite de {settings.max_upload_bytes} bytes.",
        )
    try:
        validate_upload_pdf(content, settings.max_pdf_pages)
    except UploadValidationError as error:
        raise ApiProblem(error.status_code, error.code, str(error)) from None

    try:
        await check_conversion_capacity(session, settings)
    except LimitExceeded as error:
        raise rate_limit_problem(str(error)) from None

    conversion_id = secrets.token_urlsafe(32)
    now = utcnow()
    object_ref = request.app.state.storage.object_key(conversion_id, "source_pdf")
    safe_name = _safe_filename(file.filename)
    record = ConversionRecord(
        id=conversion_id,
        deployment_id=settings.deployment_id,
        created_at=now,
        updated_at=now,
        state=ConversionState.QUEUED.value,
        config_version=settings.config_version(),
        progress_stage="queued",
        progress_percent=0,
        source_filename=safe_name,
        source_size_bytes=len(content),
        source_media_type="application/pdf",
        source_object_ref=object_ref,
        expires_at=now + timedelta(seconds=settings.artifact_retention_seconds),
    )
    storage: ObjectStorage = request.app.state.storage
    record_saved = False
    try:
        await storage.put(object_ref, content, "application/pdf")
        session.add(record)
        await session.commit()
        record_saved = True
        await request.app.state.broker.publish(
            {
                "schema_version": 1,
                "conversion_id": conversion_id,
                "deployment_id": settings.deployment_id,
                "source_object_ref": object_ref,
                "config_version": record.config_version,
                "attempt": 1,
            }
        )
    except Exception as error:
        await session.rollback()
        if record_saved:
            try:
                record.state = ConversionState.FAILED.value
                record.failure_code = "provider_unavailable"
                record.progress_stage = "failed"
                record.updated_at = utcnow()
                session.add(record)
                await session.commit()
            except Exception:
                await session.rollback()
                request.app.state.logger.warning("Unable to record a failed queue operation")
        try:
            await storage.delete(object_ref)
        except Exception:
            request.app.state.logger.warning("Failed to clean up an unqueued source object")
        request.app.state.logger.warning(
            "Conversion intake dependency failed: %s", type(error).__name__
        )
        raise ApiProblem(
            503, "conversion_unavailable", "Não foi possível iniciar a conversão. Tente novamente."
        ) from None
    return _public_conversion(record)


@router.get("/{conversion_id}")
async def get_conversion(
    conversion_id: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """Return the public conversion snapshot, expiring it first if past retention."""
    record = await _load_conversion(conversion_id, session, request)
    return _public_conversion(record)


@router.get("/{conversion_id}/events")
async def stream_conversion_events(
    conversion_id: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """Stream conversion snapshots as SSE until a terminal state is reached."""
    record = await _load_conversion(conversion_id, session, request)
    initial = _public_conversion(record)

    async def events():
        previous = None
        current = initial
        while True:
            payload = json.dumps(current, separators=(",", ":"))
            if payload != previous:
                yield f"id: {current['updated_at']}\nevent: conversion\ndata: {payload}\n\n"
                previous = payload
            if current["state"] in {"completed", "failed", "expired"}:
                return
            await asyncio.sleep(1)
            async with request.app.state.sessions() as polling_session:
                polled = await fetch_conversion(polling_session, conversion_id)
                if (
                    polled is None
                    or polled.deployment_id != request.app.state.settings.deployment_id
                ):
                    return
                current = _public_conversion(polled)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-store",
            "X-Accel-Buffering": "no",
            "Referrer-Policy": "no-referrer",
        },
    )


@router.get("/{conversion_id}/audio")
async def download_audio(
    conversion_id: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """Return the completed MP3 as an attachment."""
    record = await _load_conversion(conversion_id, session, request)
    if not can_download(ConversionState(record.state)) or not record.audio_object_ref:
        raise ApiProblem(
            status.HTTP_409_CONFLICT,
            "conversion_not_complete",
            "O áudio ainda não está pronto para download.",
        )
    try:
        content = await request.app.state.storage.read(record.audio_object_ref)
    except Exception:
        raise ApiProblem(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "audio_unavailable",
            "O áudio está temporariamente indisponível. Tente novamente.",
        ) from None
    return Response(
        content=content,
        media_type="audio/mpeg",
        headers={
            "Content-Disposition": 'attachment; filename="podpost.mp3"',
            "Content-Length": str(len(content)),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
        },
    )
