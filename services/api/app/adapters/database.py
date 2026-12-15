from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import DateTime, Integer, String, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from starlette.requests import Request

from app.domain.conversion import ConversionState


class Base(DeclarativeBase):
    pass


class ConversionRecord(Base):
    __tablename__ = "conversions"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    deployment_id: Mapped[str] = mapped_column(String(63), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    state: Mapped[str] = mapped_column(String(16), index=True)
    config_version: Mapped[str] = mapped_column(String(128))
    progress_stage: Mapped[str] = mapped_column(String(64), default="queued")
    progress_percent: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_filename: Mapped[str] = mapped_column(String(255))
    source_size_bytes: Mapped[int] = mapped_column(Integer)
    source_media_type: Mapped[str] = mapped_column(String(64), default="application/pdf")
    source_object_ref: Mapped[str] = mapped_column(String(512))
    audio_object_ref: Mapped[str | None] = mapped_column(String(512), nullable=True)
    audio_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    failure_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)


class RequestRateEvent(Base):
    __tablename__ = "request_rate_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deployment_id: Mapped[str] = mapped_column(String(63), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


def create_database(database_url: str):
    engine = create_async_engine(database_url, pool_pre_ping=True)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    return engine, sessions


async def get_session(request: Request):
    sessions = getattr(request.app.state, "sessions", None)
    if sessions is None:
        from app.api.errors import ApiProblem

        raise ApiProblem(503, "database_unavailable")
    async with sessions() as session:
        yield session


async def initialize_database(engine) -> None:
    from alembic import command
    from alembic.config import Config

    config_path = Path(__file__).resolve().parents[2] / "alembic.ini"
    config = Config(str(config_path))

    def upgrade(connection):
        config.attributes["connection"] = connection
        command.upgrade(config, "head")

    async with engine.begin() as connection:
        postgres_lock_key = 703_402_115
        if connection.dialect.name == "postgresql":
            await connection.execute(
                text("SELECT pg_advisory_lock(:lock_key)"),
                {"lock_key": postgres_lock_key},
            )
        try:
            await connection.run_sync(upgrade)
        finally:
            if connection.dialect.name == "postgresql":
                await connection.execute(
                    text("SELECT pg_advisory_unlock(:lock_key)"),
                    {"lock_key": postgres_lock_key},
                )


async def get_conversion(session: AsyncSession, conversion_id: str) -> ConversionRecord | None:
    return await session.get(ConversionRecord, conversion_id)


async def count_active_conversions(session: AsyncSession, deployment_id: str) -> int:
    result = await session.execute(
        select(func.count(ConversionRecord.id)).where(
            ConversionRecord.deployment_id == deployment_id,
            ConversionRecord.state.in_(
                [ConversionState.QUEUED.value, ConversionState.PROCESSING.value]
            ),
        )
    )
    return result.scalar_one()


async def lock_deployment(session: AsyncSession, deployment_id: str) -> None:
    if session.bind and session.bind.dialect.name == "postgresql":
        await session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:deployment_id))"),
            {"deployment_id": deployment_id},
        )


def utcnow() -> datetime:
    return datetime.now(UTC)
