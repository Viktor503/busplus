from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy import delete, select

from ..dependencies import get_current_user_optional, settings
from ..db.models.user import User
from ..db.models.stops import Stop
from ..db.models.trips import StopTime, Trip
from ..db.models.routes import Route
from ..db.models.agency import Agency
from ..db.models.late import Late
from ..db.models.infrastructure import Frequency, Transfer
from ..db.models.misc import Attribution
from ..db.models.fares import FareRule

router = APIRouter()


class StopCreate(BaseModel):
    stop_id: str
    stop_name: Optional[str] = None
    stop_desc: Optional[str] = None
    stop_lat: Optional[float] = None
    stop_lon: Optional[float] = None


class StopResponse(BaseModel):
    stop_id: str
    stop_name: Optional[str] = None
    stop_desc: Optional[str] = None
    stop_lat: Optional[float] = None
    stop_lon: Optional[float] = None

    class Config:
        from_attributes = True


class TripCreate(BaseModel):
    trip_id: str
    route_id: str
    service_id: str
    trip_headsign: Optional[str] = None


class TripResponse(BaseModel):
    trip_id: str
    route_id: str
    service_id: str
    trip_headsign: Optional[str] = None

    class Config:
        from_attributes = True


class RouteCreate(BaseModel):
    route_id: str
    route_short_name: Optional[str] = None
    route_long_name: Optional[str] = None
    route_type: int


class RouteResponse(BaseModel):
    route_id: str
    route_short_name: Optional[str] = None
    route_long_name: Optional[str] = None
    route_type: int

    class Config:
        from_attributes = True


class AgencyCreate(BaseModel):
    agency_id: str
    agency_name: str
    agency_url: str
    agency_timezone: str


class AgencyResponse(BaseModel):
    agency_id: str
    agency_name: str
    agency_url: str
    agency_timezone: str

    class Config:
        from_attributes = True


async def get_db_session():
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        yield session
    await engine.dispose()


async def ensure_admin(session, current_user: dict):
    if not current_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    result = await session.execute(select(User).where(User.email == current_user["email"]))
    user = result.scalars().first()
    if not user or not user.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin privileges required")


# Stops CRUD
@router.get("/stops/", response_model=List[StopResponse])
async def list_stops(current_user: dict = Depends(get_current_user_optional)):
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        await ensure_admin(session, current_user)
        result = await session.execute(select(Stop))
        stops = result.scalars().all()
    await engine.dispose()
    return stops


@router.get("/stops/{stop_id}", response_model=StopResponse)
async def get_stop(stop_id: str, current_user: dict = Depends(get_current_user_optional)):
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        await ensure_admin(session, current_user)
        result = await session.execute(select(Stop).where(Stop.stop_id == stop_id))
        stop = result.scalars().first()
        if not stop:
            raise HTTPException(status_code=404, detail="Stop not found")
    await engine.dispose()
    return stop


@router.post("/stops/", response_model=StopResponse, status_code=201)
async def create_stop(data: StopCreate, current_user: dict = Depends(get_current_user_optional)):
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        await ensure_admin(session, current_user)
        new = Stop(**data.dict())
        session.add(new)
        await session.commit()
        await session.refresh(new)
    await engine.dispose()
    return new


@router.put("/stops/{stop_id}", response_model=StopResponse)
async def update_stop(stop_id: str, data: StopCreate, current_user: dict = Depends(get_current_user_optional)):
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        await ensure_admin(session, current_user)
        result = await session.execute(select(Stop).where(Stop.stop_id == stop_id))
        stop = result.scalars().first()
        if not stop:
            raise HTTPException(status_code=404, detail="Stop not found")
        for k, v in data.dict().items():
            setattr(stop, k, v)
        session.add(stop)
        await session.commit()
        await session.refresh(stop)
    await engine.dispose()
    return stop


@router.delete("/stops/{stop_id}", status_code=204)
async def delete_stop(stop_id: str, current_user: dict = Depends(get_current_user_optional)):
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        await ensure_admin(session, current_user)
        result = await session.execute(select(Stop).where(Stop.stop_id == stop_id))
        stop = result.scalars().first()
        if not stop:
            raise HTTPException(status_code=404, detail="Stop not found")
        await session.delete(stop)
        await session.commit()
    await engine.dispose()

# Routes CRUD
@router.get("/routes/", response_model=List[RouteResponse])
async def list_routes(current_user: dict = Depends(get_current_user_optional)):
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        await ensure_admin(session, current_user)
        result = await session.execute(select(Route))
        items = result.scalars().all()
    await engine.dispose()
    return items


@router.post("/routes/", response_model=RouteResponse, status_code=201)
async def create_route(data: RouteCreate, current_user: dict = Depends(get_current_user_optional)):
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        await ensure_admin(session, current_user)
        new = Route(**data.dict())
        session.add(new)
        await session.commit()
        await session.refresh(new)
    await engine.dispose()
    return new


@router.put("/routes/{route_id}", response_model=RouteResponse)
async def update_route(route_id: str, data: RouteCreate, current_user: dict = Depends(get_current_user_optional)):
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        await ensure_admin(session, current_user)
        result = await session.execute(select(Route).where(Route.route_id == route_id))
        route = result.scalars().first()
        if not route:
            raise HTTPException(status_code=404, detail="Route not found")
        for k, v in data.dict().items():
            setattr(route, k, v)
        session.add(route)
        await session.commit()
        await session.refresh(route)
    await engine.dispose()
    return route


@router.delete("/routes/{route_id}", status_code=204)
async def delete_route(route_id: str, current_user: dict = Depends(get_current_user_optional)):
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        await ensure_admin(session, current_user)
        result = await session.execute(select(Route).where(Route.route_id == route_id))
        item = result.scalars().first()
        if not item:
            raise HTTPException(status_code=404, detail="Route not found")

        trip_ids = [
            trip_id
            for trip_id in (
                await session.execute(
                    select(Trip.trip_id).where(Trip.route_id == route_id)
                )
            ).scalars().all()
        ]

        await session.execute(delete(Late).where(Late.route_id == route_id))
        await session.execute(delete(FareRule).where(FareRule.route_id == route_id))
        await session.execute(
            delete(Attribution).where(Attribution.route_id == route_id)
        )
        await session.execute(
            delete(Transfer).where(
                (Transfer.from_route_id == route_id)
                | (Transfer.to_route_id == route_id)
            )
        )

        if trip_ids:
            await session.execute(delete(Late).where(Late.trip_id.in_(trip_ids)))
            await session.execute(delete(StopTime).where(StopTime.trip_id.in_(trip_ids)))
            await session.execute(delete(Frequency).where(Frequency.trip_id.in_(trip_ids)))
            await session.execute(delete(Transfer).where(Transfer.from_trip_id.in_(trip_ids)))
            await session.execute(delete(Transfer).where(Transfer.to_trip_id.in_(trip_ids)))
            await session.execute(delete(Attribution).where(Attribution.trip_id.in_(trip_ids)))
            await session.execute(delete(Trip).where(Trip.trip_id.in_(trip_ids)))

        await session.delete(item)
        await session.commit()
    await engine.dispose()


# Agencies CRUD
@router.get("/agencies/", response_model=List[AgencyResponse])
async def list_agencies(current_user: dict = Depends(get_current_user_optional)):
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        await ensure_admin(session, current_user)
        result = await session.execute(select(Agency))
        items = result.scalars().all()
    await engine.dispose()
    return items


@router.post("/agencies/", response_model=AgencyResponse, status_code=201)
async def create_agency(data: AgencyCreate, current_user: dict = Depends(get_current_user_optional)):
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        await ensure_admin(session, current_user)
        new = Agency(**data.dict())
        session.add(new)
        await session.commit()
        await session.refresh(new)
    await engine.dispose()
    return new


@router.put("/agencies/{agency_id}", response_model=AgencyResponse)
async def update_agency(agency_id: str, data: AgencyCreate, current_user: dict = Depends(get_current_user_optional)):
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        await ensure_admin(session, current_user)
        result = await session.execute(select(Agency).where(Agency.agency_id == agency_id))
        agency = result.scalars().first()
        if not agency:
            raise HTTPException(status_code=404, detail="Agency not found")
        for k, v in data.dict().items():
            setattr(agency, k, v)
        session.add(agency)
        await session.commit()
        await session.refresh(agency)
    await engine.dispose()
    return agency


@router.delete("/agencies/{agency_id}", status_code=204)
async def delete_agency(agency_id: str, current_user: dict = Depends(get_current_user_optional)):
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        await ensure_admin(session, current_user)
        result = await session.execute(select(Agency).where(Agency.agency_id == agency_id))
        item = result.scalars().first()
        if not item:
            raise HTTPException(status_code=404, detail="Agency not found")
        await session.delete(item)
        await session.commit()
    await engine.dispose()
