"""PostgreSQL persistence: ORM models, session wiring, migrations, and query helpers."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from sqlalchemy import DateTime, Integer, String, event, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from starlette.requests import Request

from app.domain.conversion import ConversionState
from app.observability import record_integration

_STARTED_AT = "podpost_started_at"


class Base(DeclarativeBase):
    """Declarative base for API-owned tables."""


class ConversionRecord(Base):
    """Persisted conversion lifecycle state; the API is the only writer."""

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
    """One accepted upload request, used for the per-deployment sliding rate limit."""

    __tablename__ = "request_rate_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deployment_id: Mapped[str] = mapped_column(String(63), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


def create_database(database_url: str):
    """Create the async engine and session factory, with query metrics attached."""
    engine = create_async_engine(database_url, pool_pre_ping=True)
    instrument_engine(engine.sync_engine)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    return engine, sessions


def instrument_engine(engine) -> None:
    """Record every SQL execution as a ``postgresql``/``query`` integration attempt.

    Engine events cover ORM and Core calls across the API without per-route code. Only the
    outcome and timing are recorded; statement text and parameters are never labeled.
    Connection failures raised before a statement starts are counted without a duration
    and classified as ``transport_error`` using SQLAlchemy's disconnect detection.
    """

    @event.listens_for(engine, "before_cursor_execute")
    def _before(conn, cursor, statement, parameters, context, executemany):
        if context is not None:
            setattr(context, _STARTED_AT, perf_counter())

    @event.listens_for(engine, "after_cursor_execute")
    def _after(conn, cursor, statement, parameters, context, executemany):
        started = getattr(context, _STARTED_AT, None) if context is not None else None
        duration = perf_counter() - started if started is not None else None
        record_integration("postgresql", "query", duration)

    @event.listens_for(engine, "handle_error")
    def _error(exception_context):
        context = exception_context.execution_context
        started = getattr(context, _STARTED_AT, None) if context is not None else None
        duration = perf_counter() - started if started is not None else None
        error = exception_context.sqlalchemy_exception or exception_context.original_exception
        if exception_context.is_disconnect or exception_context.connection is None:
            # Lost or failed connections are transport problems, whatever DBAPI class the
            # driver raised; other DBAPI errors stay database_error.
            error = ConnectionError()
        record_integration("postgresql", "query", duration, error)


async def get_session(request: Request):
    """FastAPI dependency yielding a session, or a 503 problem when the database is absent."""
    sessions = getattr(request.app.state, "sessions", None)
    if sessions is None:
        from app.api.errors import ApiProblem

        raise ApiProblem(503, "database_unavailable")
    async with sessions() as session:
        yield session


async def initialize_database(engine) -> None:
    """Apply Alembic migrations, serialized across replicas with a PostgreSQL advisory lock."""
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
    """Serialize limit checks for one deployment within the current transaction."""
    if session.bind and session.bind.dialect.name == "postgresql":
        await session.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:deployment_id))"),
            {"deployment_id": deployment_id},
        )


def utcnow() -> datetime:
    return datetime.now(UTC)
