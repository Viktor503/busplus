from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, distinct
from ..db.models import Route,Trip,Stop,StopTime,Calendar
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy import and_, or_
from sqlalchemy import select, and_, or_, func

router = APIRouter()
import os
from ..dependencies import settings

@router.get("/bus-management/", tags=["bus-management"])
async def read_bus_management():
    print(settings.db_url)
    print(settings.model_config)
    engine = create_async_engine(settings.db_url, echo=True)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        result = await session.execute(select(Route))
    await engine.dispose()
    return result.scalars().all()

class ListofRoutes(BaseModel):
    ids: list[str]

def split_route_ids(route_ids: str) -> ListofRoutes:
    ids = route_ids.split(",")
    return ListofRoutes(ids=ids)

async def get_directions(route_ids: ListofRoutes = Depends(split_route_ids)):
    engine = create_async_engine(settings.db_url, echo=True)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        segment1 = func.split_part(Route.route_long_name, " / ", 1)
        segment2 = func.split_part(Route.route_long_name, " / ", 2)
        segment3 = func.split_part(Route.route_long_name, " / ", 3)

        result = await session.execute(
            select(Trip.direction_id, Trip.trip_headsign)
            .join(Route, Route.route_id == Trip.route_id)
            .where(
                Trip.route_id.in_(route_ids.ids),
                or_(
                    and_(segment1 != "", Trip.trip_headsign.op("LIKE")(func.concat(segment1, "%"))),
                    and_(segment2 != "", Trip.trip_headsign.op("LIKE")(func.concat(segment2, "%"))),
                    and_(segment3 != "", Trip.trip_headsign.op("LIKE")(func.concat(segment3, "%"))),
                )
            )
            .distinct()
        )
    await engine.dispose()
    return result.mappings().all()

async def get_stops(route_ids: ListofRoutes = Depends(split_route_ids), direction_id: str = '0'):
    print(settings.db_url)
    print(settings.model_config)
    engine = create_async_engine(settings.db_url, echo=True)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        result = await session.execute(
    select(
        StopTime.stop_id,
        Stop.stop_name,
        # shape_dist_traveled
        func.max(StopTime.shape_dist_traveled).label("shape_dist_traveled"),
        func.max(StopTime.stop_sequence).label("stop_sequence")
    )
    .join(Stop, StopTime.stop_id == Stop.stop_id)
    .join(Trip, StopTime.trip_id == Trip.trip_id)
    .where(
        Trip.route_id.in_(route_ids.ids),
        Trip.direction_id == direction_id
    )
    .group_by(StopTime.stop_id, Stop.stop_name)
    .order_by(func.max(StopTime.stop_sequence))
)
    await engine.dispose()
    return (result.mappings().all(),route_ids.ids)


async def get_trips_from_stop(route_ids: ListofRoutes, direction_id: str, stop_id: str):
    
    print(settings.db_url)
    print(settings.model_config)
    engine = create_async_engine(settings.db_url, echo=True)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        query = (
            select(StopTime.departure_time, Trip.route_id, Trip.trip_id)
            .join(Trip, StopTime.trip_id == Trip.trip_id)
            .join(Calendar, Trip.service_id == Calendar.service_id)
            .where(
                and_(
                    Trip.route_id.in_(route_ids.ids),
                    # Trip.direction_id == direction_id,
                    StopTime.stop_id == stop_id,
                    or_(
                        and_(Calendar.monday == 1,    func.to_char(func.current_date(), 'Day').ilike('Monday%')),
                        and_(Calendar.tuesday == 1,   func.to_char(func.current_date(), 'Day').ilike('Tuesday%')),
                        and_(Calendar.wednesday == 1, func.to_char(func.current_date(), 'Day').ilike('Wednesday%')),
                        and_(Calendar.thursday == 1,  func.to_char(func.current_date(), 'Day').ilike('Thursday%')),
                        and_(Calendar.friday == 1,    func.to_char(func.current_date(), 'Day').ilike('Friday%')),
                        and_(Calendar.saturday == 1,  func.to_char(func.current_date(), 'Day').ilike('Saturday%')),
                        and_(Calendar.sunday == 1,    func.to_char(func.current_date(), 'Day').ilike('Sunday%')),
                    ),
                    func.current_date().between(Calendar.start_date, Calendar.end_date)
                )
            )
            .order_by(StopTime.departure_time)
        )

        result = await session.execute(query)
    await engine.dispose()
    return result.mappings().all()

@router.get("/bus-management/{route_ids}", tags=["bus-management"])
async def bus_management(route_ids: ListofRoutes = Depends(split_route_ids), direction_id: str = '', stop_id: str = ''):
    if direction_id == '' and stop_id == '':
        return await get_directions(route_ids)
    elif direction_id != '' and stop_id == '':
        return await get_stops(route_ids, direction_id)
    elif direction_id != '' and stop_id != '':
        return await get_trips_from_stop(route_ids, direction_id, stop_id)