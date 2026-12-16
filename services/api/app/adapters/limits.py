"""Per-deployment request-rate and concurrent-conversion limits backed by PostgreSQL."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.config import Settings
from app.adapters.database import (
    RequestRateEvent,
    count_active_conversions,
    lock_deployment,
    utcnow,
)


class LimitExceeded(Exception):
    """A limit was reached; the message is the public problem code."""


async def check_request_rate(session: AsyncSession, deployment_id: str, maximum: int) -> None:
    """Enforce a one-minute sliding window of accepted uploads and record this request."""
    now = utcnow()
    await lock_deployment(session, deployment_id)
    await session.execute(
        delete(RequestRateEvent).where(
            RequestRateEvent.deployment_id == deployment_id,
            RequestRateEvent.created_at <= now - timedelta(minutes=1),
        )
    )
    count = await session.scalar(
        select(func.count(RequestRateEvent.id)).where(
            RequestRateEvent.deployment_id == deployment_id,
            RequestRateEvent.created_at > now - timedelta(minutes=1),
        )
    )
    if count >= maximum:
        raise LimitExceeded("request_limit")
    session.add(RequestRateEvent(deployment_id=deployment_id, created_at=now))
    await session.commit()


async def check_conversion_capacity(session: AsyncSession, settings: Settings) -> None:
    """Reject new work when queued plus processing conversions reach the configured limit."""
    await lock_deployment(session, settings.deployment_id)
    count = await count_active_conversions(session, settings.deployment_id)
    if count >= settings.max_concurrent_conversions:
        raise LimitExceeded("concurrency_limit")
