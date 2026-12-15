from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy import select

from app.adapters.database import ConversionRecord, utcnow
from app.domain.conversion import ConversionState, transition


async def cleanup_expired(sessions, storage, logger: logging.Logger) -> int:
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
    while True:
        try:
            await cleanup_expired(sessions, storage, logger)
        except Exception as error:
            logger.warning("Retention sweep failed: %s", type(error).__name__)
        await asyncio.sleep(60)
