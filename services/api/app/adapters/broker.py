from __future__ import annotations

import json

import aio_pika
from pydantic import BaseModel, ConfigDict, Field

from app.adapters.config import Settings


class ConversionJob(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(ge=1, le=1)
    conversion_id: str = Field(min_length=32, max_length=128)
    deployment_id: str = Field(pattern="^[a-z0-9][a-z0-9-]{0,62}$")
    source_object_ref: str = Field(min_length=1, max_length=512)
    config_version: str = Field(min_length=1, max_length=128)
    attempt: int = Field(ge=1, le=3)
    trace_id: str | None = Field(default=None, max_length=128)


class JobBroker:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._connection = None

    async def connect(self) -> None:
        if self._connection is None or self._connection.is_closed:
            self._connection = await aio_pika.connect_robust(self.settings.broker_url)

    async def publish(self, job: dict) -> None:
        validated = ConversionJob.model_validate(job).model_dump(exclude_none=True)
        await self.connect()
        channel = await self._connection.channel(publisher_confirms=True)
        queue_name = f"podpost.{self.settings.deployment_id}.conversions"
        queue = await channel.declare_queue(queue_name, durable=True)
        message = aio_pika.Message(
            body=json.dumps(validated, separators=(",", ":")).encode(),
            content_type="application/json",
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
            message_id=validated["conversion_id"],
        )
        await channel.default_exchange.publish(message, routing_key=queue.name, mandatory=True)
        await channel.close()

    async def check(self) -> bool:
        await self.connect()
        return self._connection is not None and not self._connection.is_closed

    async def close(self) -> None:
        if self._connection and not self._connection.is_closed:
            await self._connection.close()
