import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.adapters.database import Base
from app.adapters.limits import LimitExceeded, check_request_rate


@pytest.mark.asyncio
async def test_request_limit_is_deployment_scoped_and_windowed():
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async with sessions() as session:
        await check_request_rate(session, "podpost-one", 1)
    async with sessions() as session:
        with pytest.raises(LimitExceeded, match="request_limit"):
            await check_request_rate(session, "podpost-one", 1)
    async with sessions() as session:
        await check_request_rate(session, "podpost-two", 1)

    await engine.dispose()
