"""Test fixtures.

The tests run against a real PostgreSQL (the aggregates use array_agg, which
SQLite does not have). Locally: `docker compose up -d db`; in CI a postgres
service container. The database named in TEST_DB_URL is dropped and
re-created, so never point it at data you want to keep.
"""

import os
from datetime import date

# Must be set before the app (and its engine) is imported.
TEST_DB_URL = os.environ.get(
    "TEST_DB_URL", "postgresql+asyncpg://busplus:busplus@localhost:5432/busplus_test"
)
os.environ["DB_URL"] = TEST_DB_URL
os.environ["ENVIRONMENT"] = "test"
os.environ["SECRET_KEY"] = "test-only-key-0123456789abcdef0123456789"
os.environ["LOG_JSON"] = "false"

import asyncpg  # noqa: E402
import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import insert  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from backend.app.db.models import (  # noqa: E402
    Agency,
    Base,
    Calendar,
    CalendarDate,
    Route,
    Stop,
    StopTime,
    Trip,
    User,
)
from backend.app.db.session import engine  # noqa: E402
from backend.app.dependencies import get_password_hash  # noqa: E402
from backend.app.main import app  # noqa: E402

# A service date on which the "WK" service runs and one on which it is removed.
SERVICE_DAY = date(2030, 1, 2)
HOLIDAY = date(2030, 1, 1)
ADMIN_EMAIL = "admin@test.local"
ADMIN_PASSWORD = "admin-pass-123"


async def recreate_database(url: str) -> None:
    """DROP + CREATE the database in `url`, connecting to the `postgres` db."""
    u = make_url(url)
    conn = await asyncpg.connect(
        user=u.username, password=u.password, host=u.host, port=u.port or 5432, database="postgres"
    )
    try:
        await conn.execute(f'DROP DATABASE IF EXISTS "{u.database}" WITH (FORCE)')
        await conn.execute(f'CREATE DATABASE "{u.database}"')
    finally:
        await conn.close()


SEED = [
    (
        Agency,
        [
            {
                "agency_id": "A1",
                "agency_name": "Test Transit",
                "agency_url": "https://example.org",
                "agency_timezone": "Europe/Budapest",
            }
        ],
    ),
    (
        Calendar,
        [
            {
                "service_id": "WK",
                **dict.fromkeys(
                    ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"], 1
                ),
                "start_date": date(2020, 1, 1),
                "end_date": date(2099, 12, 31),
            }
        ],
    ),
    (CalendarDate, [{"service_id": "WK", "date": HOLIDAY, "exception_type": 2}]),
    (
        Route,
        [
            {
                "route_id": "R1",
                "agency_id": "A1",
                "route_short_name": "1",
                "route_long_name": "Depot - Center",
                "route_type": 3,
            },
            # A route without trips must not be listed on the home page.
            {"route_id": "R_EMPTY", "agency_id": "A1", "route_short_name": "99", "route_type": 3},
        ],
    ),
    (
        Stop,
        [
            {"stop_id": "S1", "stop_name": "Depot"},
            {"stop_id": "S2", "stop_name": "Market"},
            {"stop_id": "S3", "stop_name": "Center"},
        ],
    ),
    (
        Trip,
        [
            {
                "trip_id": "T1",
                "route_id": "R1",
                "service_id": "WK",
                "direction_id": "0",
                "trip_headsign": "Center",
            },
            {
                "trip_id": "T2",
                "route_id": "R1",
                "service_id": "WK",
                "direction_id": "0",
                "trip_headsign": "Center",
            },
            {
                "trip_id": "T3",
                "route_id": "R1",
                "service_id": "WK",
                "direction_id": "1",
                "trip_headsign": "Depot",
            },
        ],
    ),
    (
        StopTime,
        [
            {
                "trip_id": t,
                "stop_sequence": i + 1,
                "stop_id": s,
                "arrival_time": tm,
                "departure_time": tm,
                "shape_dist_traveled": float(i),
            }
            for t, stops in {
                "T1": [("S1", "08:00:00"), ("S2", "08:05:00"), ("S3", "08:10:00")],
                "T2": [("S1", "25:10:00"), ("S2", "25:15:00"), ("S3", "25:20:00")],
                "T3": [("S3", "09:00:00"), ("S2", "09:05:00"), ("S1", "09:10:00")],
            }.items()
            for i, (s, tm) in enumerate(stops)
        ],
    ),
]


@pytest.fixture(scope="session", autouse=True)
async def database():
    await engine.dispose()
    await recreate_database(TEST_DB_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        for model, rows in SEED:
            for row in rows:
                await conn.execute(insert(model).values(**row))
        await conn.execute(
            insert(User),
            [{"email": ADMIN_EMAIL, "password_hash": get_password_hash(ADMIN_PASSWORD), "admin": True}],
        )
    yield
    await engine.dispose()


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


_counter = 0


@pytest.fixture
async def user_token(client) -> str:
    """A freshly registered ordinary user's bearer token."""
    global _counter
    _counter += 1
    r = await client.post("/register", json={"email": f"user{_counter}@test.local", "password": "secret-123"})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.fixture
async def admin_token(client) -> str:
    r = await client.post("/login/json", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
