from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models.agency import Agency
from ..db.models.fares import FareRule
from ..db.models.infrastructure import Frequency, Transfer
from ..db.models.late import Late
from ..db.models.misc import Attribution
from ..db.models.routes import Route
from ..db.models.stops import Stop
from ..db.models.trips import StopTime, Trip
from ..db.models.user import User
from ..db.session import get_session
from ..dependencies import get_current_user_optional

router = APIRouter()


class StopCreate(BaseModel):
    stop_id: str
    stop_name: str | None = None
    stop_desc: str | None = None
    stop_lat: float | None = None
    stop_lon: float | None = None


class StopResponse(BaseModel):
    stop_id: str
    stop_name: str | None = None
    stop_desc: str | None = None
    stop_lat: float | None = None
    stop_lon: float | None = None

    model_config = ConfigDict(from_attributes=True)


class TripCreate(BaseModel):
    trip_id: str
    route_id: str
    service_id: str
    trip_headsign: str | None = None


class TripResponse(BaseModel):
    trip_id: str
    route_id: str
    service_id: str
    trip_headsign: str | None = None

    model_config = ConfigDict(from_attributes=True)


class RouteCreate(BaseModel):
    route_id: str
    route_short_name: str | None = None
    route_long_name: str | None = None
    route_type: int


class RouteResponse(BaseModel):
    route_id: str
    route_short_name: str | None = None
    route_long_name: str | None = None
    route_type: int

    model_config = ConfigDict(from_attributes=True)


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

    model_config = ConfigDict(from_attributes=True)


async def require_admin(
    current_user: dict | None = Depends(get_current_user_optional),
    session: AsyncSession = Depends(get_session),
) -> AsyncSession:
    """401 without a valid token, 403 for a non-admin; yields the session."""
    if not current_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    result = await session.execute(select(User).where(User.email == current_user["email"]))
    user = result.scalars().first()
    if not user or not user.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin privileges required")
    return session


Admin = Depends(require_admin)


# Stops CRUD
@router.get("/stops/", response_model=list[StopResponse])
async def list_stops(session: AsyncSession = Admin):
    result = await session.execute(select(Stop))
    stops = result.scalars().all()
    return stops


@router.get("/stops/{stop_id}", response_model=StopResponse)
async def get_stop(stop_id: str, session: AsyncSession = Admin):
    result = await session.execute(select(Stop).where(Stop.stop_id == stop_id))
    stop = result.scalars().first()
    if not stop:
        raise HTTPException(status_code=404, detail="Stop not found")
    return stop


@router.post("/stops/", response_model=StopResponse, status_code=201)
async def create_stop(data: StopCreate, session: AsyncSession = Admin):
    new = Stop(**data.model_dump())
    session.add(new)
    await session.commit()
    await session.refresh(new)
    return new


@router.put("/stops/{stop_id}", response_model=StopResponse)
async def update_stop(stop_id: str, data: StopCreate, session: AsyncSession = Admin):
    result = await session.execute(select(Stop).where(Stop.stop_id == stop_id))
    stop = result.scalars().first()
    if not stop:
        raise HTTPException(status_code=404, detail="Stop not found")
    for k, v in data.model_dump().items():
        setattr(stop, k, v)
    session.add(stop)
    await session.commit()
    await session.refresh(stop)
    return stop


@router.delete("/stops/{stop_id}", status_code=204)
async def delete_stop(stop_id: str, session: AsyncSession = Admin):
    result = await session.execute(select(Stop).where(Stop.stop_id == stop_id))
    stop = result.scalars().first()
    if not stop:
        raise HTTPException(status_code=404, detail="Stop not found")
    await session.delete(stop)
    await session.commit()


# Routes CRUD
@router.get("/routes/", response_model=list[RouteResponse])
async def list_routes(session: AsyncSession = Admin):
    result = await session.execute(select(Route))
    items = result.scalars().all()
    return items


@router.post("/routes/", response_model=RouteResponse, status_code=201)
async def create_route(data: RouteCreate, session: AsyncSession = Admin):
    new = Route(**data.model_dump())
    session.add(new)
    await session.commit()
    await session.refresh(new)
    return new


@router.put("/routes/{route_id}", response_model=RouteResponse)
async def update_route(route_id: str, data: RouteCreate, session: AsyncSession = Admin):
    result = await session.execute(select(Route).where(Route.route_id == route_id))
    route = result.scalars().first()
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")
    for k, v in data.model_dump().items():
        setattr(route, k, v)
    session.add(route)
    await session.commit()
    await session.refresh(route)
    return route


@router.delete("/routes/{route_id}", status_code=204)
async def delete_route(route_id: str, session: AsyncSession = Admin):
    result = await session.execute(select(Route).where(Route.route_id == route_id))
    item = result.scalars().first()
    if not item:
        raise HTTPException(status_code=404, detail="Route not found")

    trip_ids = [
        trip_id
        for trip_id in (await session.execute(select(Trip.trip_id).where(Trip.route_id == route_id)))
        .scalars()
        .all()
    ]

    await session.execute(delete(Late).where(Late.route_id == route_id))
    await session.execute(delete(FareRule).where(FareRule.route_id == route_id))
    await session.execute(delete(Attribution).where(Attribution.route_id == route_id))
    await session.execute(
        delete(Transfer).where((Transfer.from_route_id == route_id) | (Transfer.to_route_id == route_id))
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


# Agencies CRUD
@router.get("/agencies/", response_model=list[AgencyResponse])
async def list_agencies(session: AsyncSession = Admin):
    result = await session.execute(select(Agency))
    items = result.scalars().all()
    return items


@router.post("/agencies/", response_model=AgencyResponse, status_code=201)
async def create_agency(data: AgencyCreate, session: AsyncSession = Admin):
    new = Agency(**data.model_dump())
    session.add(new)
    await session.commit()
    await session.refresh(new)
    return new


@router.put("/agencies/{agency_id}", response_model=AgencyResponse)
async def update_agency(agency_id: str, data: AgencyCreate, session: AsyncSession = Admin):
    result = await session.execute(select(Agency).where(Agency.agency_id == agency_id))
    agency = result.scalars().first()
    if not agency:
        raise HTTPException(status_code=404, detail="Agency not found")
    for k, v in data.model_dump().items():
        setattr(agency, k, v)
    session.add(agency)
    await session.commit()
    await session.refresh(agency)
    return agency


@router.delete("/agencies/{agency_id}", status_code=204)
async def delete_agency(agency_id: str, session: AsyncSession = Admin):
    result = await session.execute(select(Agency).where(Agency.agency_id == agency_id))
    item = result.scalars().first()
    if not item:
        raise HTTPException(status_code=404, detail="Agency not found")
    await session.delete(item)
    await session.commit()
