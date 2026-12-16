"""RabbitMQ publisher for versioned conversion jobs."""

from __future__ import annotations

import json

import aio_pika
from pydantic import BaseModel, ConfigDict, Field

from app.adapters.config import Settings
from app.observability import observe_integration


class ConversionJob(BaseModel):
    """Job message contract (``contracts/conversion-job.schema.json``).

    Messages carry identifiers and references only, never document content.
    """

    model_config = ConfigDict(extra="forbid")

    schema_version: int = Field(ge=1, le=1)
    conversion_id: str = Field(min_length=32, max_length=128)
    deployment_id: str = Field(pattern="^[a-z0-9][a-z0-9-]{0,62}$")
    source_object_ref: str = Field(min_length=1, max_length=512)
    config_version: str = Field(min_length=1, max_length=128)
    attempt: int = Field(ge=1, le=3)
    trace_id: str | None = Field(default=None, max_length=128)


class JobBroker:
    """Publishes conversion jobs to the deployment-scoped durable queue."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._connection = None

    async def connect(self) -> None:
        """Open the robust connection if needed; only real connection attempts are measured."""
        if self._connection is None or self._connection.is_closed:
            with observe_integration("rabbitmq", "connect"):
                self._connection = await aio_pika.connect_robust(self.settings.broker_url)

    async def publish(self, job: dict) -> None:
        """Validate and publish one persistent job with publisher confirms.

        Raises ``pydantic.ValidationError`` for an invalid job before contacting RabbitMQ.
        """
        validated = ConversionJob.model_validate(job).model_dump(exclude_none=True)
        await self.connect()
        message = aio_pika.Message(
            body=json.dumps(validated, separators=(",", ":")).encode(),
            content_type="application/json",
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
            message_id=validated["conversion_id"],
        )
        with observe_integration("rabbitmq", "publish_job"):
            channel = await self._connection.channel(publisher_confirms=True)
            queue_name = f"podpost.{self.settings.deployment_id}.conversions"
            queue = await channel.declare_queue(queue_name, durable=True)
            await channel.default_exchange.publish(message, routing_key=queue.name, mandatory=True)
            await channel.close()

    async def check(self) -> bool:
        """Return whether the broker connection is open, connecting if necessary."""
        await self.connect()
        return self._connection is not None and not self._connection.is_closed

    async def close(self) -> None:
        """Close the connection if it is open."""
        if self._connection and not self._connection.is_closed:
            await self._connection.close()
