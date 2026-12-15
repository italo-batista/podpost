from __future__ import annotations

import asyncio
import json
import logging
from contextlib import suppress

import aio_pika

from app.config import get_settings
from app.logging import configure_logging
from app.pipeline.convert import convert_job

logger = logging.getLogger(__name__)
_broker_ready = False


async def _health_client(reader, writer) -> None:
    await reader.readline()
    ready = _broker_ready and not get_settings().validation_errors()
    status = "200 OK" if ready else "503 Service Unavailable"
    payload = b'{"status":"ready"}' if ready else b'{"status":"not_ready"}'
    writer.write(
        f"HTTP/1.1 {status}\r\nContent-Type: application/json\r\n"
        f"Content-Length: {len(payload)}\r\nConnection: close\r\n\r\n".encode()
        + payload
    )
    await writer.drain()
    writer.close()
    with suppress(ConnectionError):
        await writer.wait_closed()


async def main() -> None:
    global _broker_ready
    settings = get_settings()
    errors = settings.validation_errors()
    if errors:
        raise RuntimeError(f"Invalid worker configuration: {', '.join(errors)}")
    connection = await aio_pika.connect_robust(settings.broker_url)
    async with connection:
        _broker_ready = True
        server = await asyncio.start_server(_health_client, "0.0.0.0", 8001)
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=1)
        queue = await channel.declare_queue(
            f"podpost.{settings.deployment_id}.conversions", durable=True
        )
        try:
            async with server, queue.iterator() as messages:
                async for message in messages:
                    async with message.process(requeue=True):
                        try:
                            job = json.loads(message.body)
                            await convert_job(settings, job)
                        except (json.JSONDecodeError, TypeError, ValueError):
                            logger.warning("Discarded an invalid conversion job")
        finally:
            _broker_ready = False


if __name__ == "__main__":
    configure_logging()
    asyncio.run(main())
