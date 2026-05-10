
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
import os

from ..app.db.models.base import Base

import asyncio

def create_all_tables():

    # Load database URL from environment variable
    DATABASE_URL = os.getenv("DB_URL")

    print("------------------------------")
    print(f"Using database URL: {DATABASE_URL}")
    print("------------------------------")
    if not DATABASE_URL:
        raise ValueError("DB_URL environment variable not set")
    # Create an asynchronous engine
    engine = create_async_engine(DATABASE_URL, echo=True)
    # Create all tables in the database

    async def create_tables():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(create_tables())

def nuke_all_tables():
    # Load database URL from environment variable
    DATABASE_URL = os.getenv("DB_URL")

    print("------------------------------")
    print(f"Using database URL: {DATABASE_URL}")
    print("------------------------------")
    if not DATABASE_URL:
        raise ValueError("DB_URL environment variable not set")
    # Create an asynchronous engine
    engine = create_async_engine(DATABASE_URL, echo=True)
    # Drop all tables in the database

    async def drop_tables():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)

    asyncio.run(drop_tables())

if __name__ == "__main__":
    nuke_all_tables()
    create_all_tables()
    