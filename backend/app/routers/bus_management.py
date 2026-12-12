from collections import defaultdict
from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from ..db.models import Calendar, CalendarDate, Route, Stop, StopTime, Trip
from ..dependencies import settings

router = APIRouter()

# The GTFS feed (Szeged) is in this timezone; "today" must be computed here,
# not from the DB server clock (the postgres container runs in UTC).
FEED_TZ = ZoneInfo("Europe/Budapest")
WEEKDAY_COLUMNS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

engine = create_async_engine(settings.db_url, echo=False)
async_session = async_sessionmaker(engine, expire_on_commit=False)


def today_in_feed_tz() -> date:
    return datetime.now(FEED_TZ).date()


@router.get("/bus-management/", tags=["bus-management"])
async def read_bus_management():
    """Routes that have at least one trip (the feed lists some with none)."""
    async with async_session() as session:
        has_trips = select(Trip.trip_id).where(Trip.route_id == Route.route_id).exists()
        result = await session.execute(select(Route).where(has_trips))
        return result.scalars().all()


class ListofRoutes(BaseModel):
    ids: list[str]


def split_route_ids(route_ids: str) -> ListofRoutes:
    return ListofRoutes(ids=[r for r in route_ids.split(",") if r])


async def get_directions(route_ids: ListofRoutes):
    """One entry per direction_id, labelled with the most common headsign."""
    async with async_session() as session:
        result = await session.execute(
            select(Trip.direction_id, Trip.trip_headsign, func.count().label("n"))
            .where(Trip.route_id.in_(route_ids.ids))
            .group_by(Trip.direction_id, Trip.trip_headsign)
        )
        rows = result.all()

    best: dict[str, tuple[int, str]] = {}
    for direction_id, headsign, n in rows:
        key = direction_id if direction_id is not None else "0"
        if key not in best or n > best[key][0]:
            best[key] = (n, headsign or f"Irány {key}")
    return [
        {"direction_id": d, "trip_headsign": best[d][1]}
        for d in sorted(best)
    ]


async def get_stops(route_ids: ListofRoutes, direction_id: str):
    async with async_session() as session:
        result = await session.execute(
            select(
                StopTime.stop_id,
                Stop.stop_name,
                func.max(StopTime.shape_dist_traveled).label("shape_dist_traveled"),
                func.max(StopTime.stop_sequence).label("stop_sequence"),
            )
            .join(Stop, StopTime.stop_id == Stop.stop_id)
            .join(Trip, StopTime.trip_id == Trip.trip_id)
            .where(Trip.route_id.in_(route_ids.ids), Trip.direction_id == direction_id)
            .group_by(StopTime.stop_id, Stop.stop_name)
            .order_by(func.max(StopTime.stop_sequence))
        )
        return (result.mappings().all(), route_ids.ids)


async def active_service_ids(session, day: date) -> set[str]:
    """service_ids running on `day` per calendar.txt + calendar_dates.txt."""
    weekday_col = getattr(Calendar, WEEKDAY_COLUMNS[day.weekday()])
    base = await session.execute(
        select(Calendar.service_id).where(
            and_(weekday_col == 1, Calendar.start_date <= day, Calendar.end_date >= day)
        )
    )
    services = set(base.scalars().all())

    exceptions = await session.execute(
        select(CalendarDate.service_id, CalendarDate.exception_type).where(CalendarDate.date == day)
    )
    for service_id, exception_type in exceptions.all():
        if exception_type == 1:
            services.add(service_id)
        elif exception_type == 2:
            services.discard(service_id)
    return services


async def get_trips_from_stop(route_ids: ListofRoutes, direction_id: str, stop_id: str, day: date):
    async with async_session() as session:
        services = await active_service_ids(session, day)
        if not services:
            return []
        result = await session.execute(
            select(StopTime.departure_time, Trip.route_id, Trip.trip_id, Trip.trip_headsign)
            .join(Trip, StopTime.trip_id == Trip.trip_id)
            .where(
                Trip.route_id.in_(route_ids.ids),
                Trip.direction_id == direction_id,
                StopTime.stop_id == stop_id,
                Trip.service_id.in_(services),
            )
            .order_by(StopTime.departure_time)
        )
        return result.mappings().all()


@router.get("/bus-management/{route_ids}", tags=["bus-management"])
async def bus_management(
    route_ids: ListofRoutes = Depends(split_route_ids),
    direction_id: str = "",
    stop_id: str = "",
    service_date: date | None = None,
):
    """
    - no params: directions of the given routes
    - direction_id: stops in that direction
    - direction_id + stop_id: departures from that stop on `service_date`
      (default: today in Europe/Budapest)
    """
    if direction_id == "" and stop_id == "":
        return await get_directions(route_ids)
    if direction_id != "" and stop_id == "":
        return await get_stops(route_ids, direction_id)
    if direction_id != "" and stop_id != "":
        return await get_trips_from_stop(
            route_ids, direction_id, stop_id, service_date or today_in_feed_tz()
        )
    raise HTTPException(status_code=400, detail="stop_id requires direction_id")
