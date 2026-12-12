"""The GTFS import (the system's data integration) on a tiny feed in its own
database, plus a parse check of the real Szeged feed shipped in the repo."""

import io
import zipfile
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import create_async_engine

from backend.app.db.models import Calendar, Route, StopTime, Trip
from backend.scripts import zip_to_db

from .conftest import TEST_DB_URL, recreate_database

FEED = {
    "agency.txt": "agency_id,agency_name,agency_url,agency_timezone\nA,Agency,https://a.example,Europe/Budapest\n",
    "calendar.txt": (
        "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
        "S,1,1,1,1,1,0,0,20300101,20301231\n"
    ),
    # A column the model does not know must be ignored, not crash the import.
    "routes.txt": "route_id,agency_id,route_short_name,route_type,unknown_col\nR,A,7,3,x\n",
    "stops.txt": "stop_id,stop_name,stop_lat,stop_lon\nP1,One,46.25,20.14\nP2,Two,46.26,20.15\n",
    "trips.txt": "trip_id,route_id,service_id,direction_id\nX,R,S,0\n",
    "stop_times.txt": (
        "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
        "X,08:00:00,08:00:00,P1,1\nX,24:05:00,24:05:00,P2,2\n"
    ),
}


def make_zip(path):
    with zipfile.ZipFile(path, "w") as zf:
        for name, content in FEED.items():
            zf.writestr(name, content)
    return path


async def test_import_loads_feed_and_is_idempotent(tmp_path, monkeypatch, capsys):
    url = TEST_DB_URL.rsplit("/", 1)[0] + "/busplus_test_import"
    await recreate_database(url)
    monkeypatch.setattr(zip_to_db.settings, "db_url", url)
    feed = make_zip(tmp_path / "feed.zip")

    await zip_to_db.load(feed, reset=False)
    await zip_to_db.load(feed, reset=False)  # second run: nothing to do
    assert "Nothing done" in capsys.readouterr().out

    await zip_to_db.load(feed, reset=True)  # reload: same row counts

    engine = create_async_engine(url)
    async with engine.connect() as conn:
        assert (await conn.execute(select(func.count()).select_from(Route))).scalar() == 1
        assert (await conn.execute(select(func.count()).select_from(StopTime))).scalar() == 2
        start = (await conn.execute(select(Calendar.start_date))).scalar()
        assert start == date(2030, 1, 1)
        times = (await conn.execute(select(StopTime.arrival_time).order_by(StopTime.stop_sequence))).all()
        assert [t[0] for t in times] == ["08:00:00", "24:05:00"]
    await engine.dispose()


def test_real_szeged_feed_parses():
    with zipfile.ZipFile(zip_to_db.DEFAULT_ZIP) as zf:
        routes = list(zip_to_db._rows(zf.read("routes.txt"), Route))
        trips = list(zip_to_db._rows(zf.read("trips.txt"), Trip))
    assert len(routes) > 10
    assert {t["route_id"] for t in trips} <= {r["route_id"] for r in routes}


def test_converter_handles_gtfs_types():
    raw = io.BytesIO("﻿service_id,monday,start_date\nS,1,20300105\n".encode()).getvalue()
    # Columns missing from the file are simply absent from the row.
    row = next(zip_to_db._rows(raw, Calendar))
    assert row == {"service_id": "S", "monday": 1, "start_date": date(2030, 1, 5)}
