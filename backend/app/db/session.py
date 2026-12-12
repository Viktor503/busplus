"""One engine and connection pool per process, shared by all requests.

Before this module every request created (and disposed) its own engine, which
opened a fresh TCP connection to Postgres per request.
"""

from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from ..config import settings

engine = create_async_engine(
    settings.db_url,
    pool_size=settings.db_pool_size,
    pool_pre_ping=True,  # survive a database restart without failing the next request
    # Fail fast while the database is down instead of holding the user for asyncpg's
    # default 60 s connect timeout (seen in docs/evidence/load-test-db-outage.txt).
    pool_timeout=5,
    connect_args={"timeout": 3},
)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session


async def ping() -> None:
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
