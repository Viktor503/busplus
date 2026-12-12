"""
Load a GTFS zip into the database.

Usage (from the project root):
    python -m backend.scripts.zip_to_db                 # load default zip
    python -m backend.scripts.zip_to_db path/to/gtfs.zip
    python -m backend.scripts.zip_to_db --reset         # wipe GTFS tables first

Tables are created if missing. DB URL comes from DB_URL / .env (see
backend.app.dependencies.Settings).
"""

import asyncio
import csv
import io
import sys
import zipfile
from datetime import date
from pathlib import Path

from sqlalchemy import Date, Float, Integer, func, insert, select, text
from sqlalchemy.ext.asyncio import create_async_engine

from ..app.db.models import (
    Agency,
    Base,
    Calendar,
    CalendarDate,
    Route,
    Shape,
    Stop,
    StopTime,
    Trip,
)
from ..app.dependencies import settings

DEFAULT_ZIP = Path(__file__).parent / "google_transit(1).zip"

# Load order matters because of foreign keys.
LOAD_ORDER = [
    ("agency.txt", Agency),
    ("calendar.txt", Calendar),
    ("calendar_dates.txt", CalendarDate),
    ("routes.txt", Route),
    ("stops.txt", Stop),
    ("trips.txt", Trip),
    ("stop_times.txt", StopTime),
    ("shapes.txt", Shape),
]

CHUNK = 5000


def _converter(col_type):
    if isinstance(col_type, Integer):
        return lambda v: int(float(v))
    if isinstance(col_type, Float):
        return float
    if isinstance(col_type, Date):
        return lambda v: date(int(v[:4]), int(v[4:6]), int(v[6:8]))
    return str


def _rows(raw: bytes, model):
    columns = {c.name: _converter(c.type) for c in model.__table__.columns}
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    unknown = set(reader.fieldnames or []) - set(columns)
    if unknown:
        print(f"  ignoring columns not in model: {sorted(unknown)}")
    for record in reader:
        row = {}
        for key, value in record.items():
            if key not in columns:
                continue
            value = (value or "").strip()
            row[key] = columns[key](value) if value != "" else None
        yield row


async def load(zip_path: Path, reset: bool):
    engine = create_async_engine(settings.db_url)
    print(f"Database: {engine.url.render_as_string(hide_password=True)}")
    print(f"GTFS zip: {zip_path}")

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with engine.begin() as conn:
        existing = (await conn.execute(select(func.count()).select_from(Route))).scalar()
        if existing and not reset:
            print(f"routes already has {existing} rows; use --reset to reload. Nothing done.")
            await engine.dispose()
            return
        if reset:
            tables = ", ".join(m.__tablename__ for _, m in LOAD_ORDER)
            print(f"Truncating: {tables} (and dependent delay reports)")
            await conn.execute(text(f"TRUNCATE {tables} CASCADE"))

    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
        for filename, model in LOAD_ORDER:
            if filename not in names:
                print(f"{filename}: not in zip, skipped")
                continue
            batch, total = [], 0
            async with engine.begin() as conn:
                for row in _rows(zf.read(filename), model):
                    batch.append(row)
                    if len(batch) >= CHUNK:
                        await conn.execute(insert(model), batch)
                        total += len(batch)
                        batch = []
                if batch:
                    await conn.execute(insert(model), batch)
                    total += len(batch)
            print(f"{filename}: {total} rows")
        extra = names - {f for f, _ in LOAD_ORDER}
        if extra:
            print(f"Not loaded (no model mapping): {sorted(extra)}")

    await engine.dispose()
    print("Done.")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--reset"]
    asyncio.run(load(Path(args[0]) if args else DEFAULT_ZIP, "--reset" in sys.argv))
