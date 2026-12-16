"""Background expiry of conversions and their temporary artifacts."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy import select

from app.adapters.database import ConversionRecord, utcnow
from app.domain.conversion import ConversionState, transition


async def cleanup_expired(sessions, storage, logger: logging.Logger) -> int:
    """Expire up to 100 past-retention conversions, deleting their objects; return the count."""
    async with sessions() as session:
        result = await session.execute(
            select(ConversionRecord)
            .where(
                ConversionRecord.expires_at <= datetime.now(UTC),
                ConversionRecord.state != ConversionState.EXPIRED.value,
            )
            .limit(100)
        )
        expired = result.scalars().all()
        for record in expired:
            record.state = transition(ConversionState(record.state), ConversionState.EXPIRED).value
            record.progress_stage = "expired"
            record.updated_at = utcnow()
            for key in (record.source_object_ref, record.audio_object_ref):
                if key:
                    try:
                        await storage.delete(key)
                    except Exception:
                        logger.warning("Expired artifact cleanup failed")
            record.audio_object_ref = None
            record.audio_size_bytes = None
        await session.commit()
        return len(expired)


async def retention_loop(sessions, storage, logger: logging.Logger) -> None:
    """Run :func:`cleanup_expired` every minute until cancelled, logging sweep failures."""
    while True:
        try:
            await cleanup_expired(sessions, storage, logger)
        except Exception as error:
            logger.warning("Retention sweep failed: %s", type(error).__name__)
        await asyncio.sleep(60)
