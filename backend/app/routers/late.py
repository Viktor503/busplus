from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine, AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel
from datetime import datetime
from typing import Annotated

from ..dependencies import get_current_user, settings
from ..db.models.late import Late
from ..db.models.trips import Trip
from ..db.models.user import User

router = APIRouter(prefix="/delays", tags=["delays"])


# Pydantic Models
class DelayReport(BaseModel):
    trip_id: str
    route_id: str
    stop_id: str
    planned_arrival: datetime


class DelayResponse(BaseModel):
    id: int
    trip_id: str
    route_id: str
    stop_id: str
    planned_arrival: datetime
    delay_seconds: int
    reported_at: datetime

    class Config:
        from_attributes = True


class AggregationResponse(BaseModel):
    key: str
    count: int
    avg_delay: float | None
    min_delay: int | None
    max_delay: int | None
    all_delay_seconds: list[int] | None = None
    latest_reported_at: datetime | None

    class Config:
        from_attributes = True


class DelayReportWithTime(BaseModel):
    trip_id: str
    route_id: str
    stop_id: str
    planned_arrival: datetime
    current_time: datetime | None = None


@router.post("/report", response_model=DelayResponse, status_code=status.HTTP_201_CREATED)
async def report_delay(
    delay_data: DelayReport,
    current_user: Annotated[dict, Depends(get_current_user)],
):
    """
    Report a delay for a transit trip.
    
    Only authenticated users can report delays.
    The delay is calculated as the current time minus the planned arrival time.
    """
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    
    try:
        async with async_session() as session:
            # Get the current user's ID from email
            result = await session.execute(
                select(User).where(User.email == current_user["email"])
            )
            user = result.scalars().first()
            
            if not user:
                await engine.dispose()
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )

            trip_result = await session.execute(
                select(Trip.trip_id).where(Trip.trip_id == delay_data.trip_id)
            )
            trip_id = trip_result.scalar_one_or_none()

            if not trip_id:
                await engine.dispose()
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Trip not found"
                )
            
            # Calculate delay in seconds
            now = datetime.utcnow()
            delay_seconds = int((now - delay_data.planned_arrival).total_seconds())
            
            # Create and store the late report
            late_report = Late(
                trip_id=trip_id,
                route_id=delay_data.route_id,
                stop_id=delay_data.stop_id,
                planned_arrival=delay_data.planned_arrival,
                delay_seconds=delay_seconds,
                user_id=user.id,
                reported_at=now
            )
            
            session.add(late_report)
            await session.commit()
            await session.refresh(late_report)
            
            await engine.dispose()
            return late_report
    
    except HTTPException:
        await engine.dispose()
        raise
    except Exception as e:
        await engine.dispose()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error reporting delay: {str(e)}"
        )


@router.post("/report-with-time", response_model=DelayResponse, status_code=status.HTTP_201_CREATED)
async def report_delay_with_time(
    delay_data: DelayReportWithTime,
    current_user: Annotated[dict, Depends(get_current_user)],
):
    """
    Report a delay for a transit trip with a specified current time.
    
    Only authenticated users can report delays.
    The delay is calculated as the provided current_time minus the planned arrival time.
    If current_time is not provided, uses the current UTC time.
    """
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    
    try:
        async with async_session() as session:
            # Get the current user's ID from email
            result = await session.execute(
                select(User).where(User.email == current_user["email"])
            )
            user = result.scalars().first()
            
            if not user:
                await engine.dispose()
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )

            trip_result = await session.execute(
                select(Trip.trip_id).where(Trip.trip_id == delay_data.trip_id)
            )
            trip_id = trip_result.scalar_one_or_none()

            if not trip_id:
                await engine.dispose()
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Trip not found"
                )
            
            # Use provided current_time or default to now
            now = delay_data.current_time if delay_data.current_time else datetime.utcnow()
            planned_arrival = delay_data.planned_arrival
            
            # Convert timezone-aware datetimes to naive UTC
            if now.tzinfo is not None:
                now = now.replace(tzinfo=None)
            if planned_arrival.tzinfo is not None:
                planned_arrival = planned_arrival.replace(tzinfo=None)
            
            delay_seconds = int((now - planned_arrival).total_seconds())
            
            # Create and store the late report
            late_report = Late(
                trip_id=trip_id,
                route_id=delay_data.route_id,
                stop_id=delay_data.stop_id,
                planned_arrival=planned_arrival,
                delay_seconds=delay_seconds,
                user_id=user.id,
                reported_at=now
            )
            
            session.add(late_report)
            await session.commit()
            await session.refresh(late_report)
            
            await engine.dispose()
            return late_report
    
    except HTTPException:
        await engine.dispose()
        raise
    except Exception as e:
        await engine.dispose()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error reporting delay: {str(e)}"
        )


@router.get("/aggregate/trip/{trip_id}", response_model=AggregationResponse)
async def aggregate_by_trip(trip_id: str):
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with async_session() as session:
            stmt = select(
                func.count(Late.id),
                func.avg(Late.delay_seconds),
                func.min(Late.delay_seconds),
                func.max(Late.delay_seconds),
                func.max(Late.reported_at),
                func.array_agg(Late.delay_seconds)
            ).where(Late.trip_id == trip_id)

            result = await session.execute(stmt)
            cnt, avgd, mind, maxd, latest, all_delays = result.one()

            await engine.dispose()
            return AggregationResponse(
                key=trip_id,
                count=int(cnt),
                avg_delay=float(avgd) if avgd is not None else None,
                min_delay=int(mind) if mind is not None else None,
                max_delay=int(maxd) if maxd is not None else None,
                latest_reported_at=latest,
                all_delay_seconds=all_delays if all_delays is not None else None
            )
    except Exception as e:
        await engine.dispose()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/aggregate/route/{route_id}", response_model=AggregationResponse)
async def aggregate_by_route(route_id: str):
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with async_session() as session:
            stmt = select(
                func.count(Late.id),
                func.avg(Late.delay_seconds),
                func.min(Late.delay_seconds),
                func.max(Late.delay_seconds),
                func.max(Late.reported_at),
                func.array_agg(Late.delay_seconds)
            ).where(Late.route_id == route_id)

            result = await session.execute(stmt)
            cnt, avgd, mind, maxd, latest, all_delays = result.one()

            await engine.dispose()
            return AggregationResponse(
                key=route_id,
                count=int(cnt),
                avg_delay=float(avgd) if avgd is not None else None,
                min_delay=int(mind) if mind is not None else None,
                max_delay=int(maxd) if maxd is not None else None,
                latest_reported_at=latest,
                all_delay_seconds=all_delays if all_delays is not None else None
            )
    except Exception as e:
        await engine.dispose()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/aggregate/stop/{stop_id}", response_model=AggregationResponse)
async def aggregate_by_stop(stop_id: str):
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with async_session() as session:
            stmt = select(
                func.count(Late.id),
                func.avg(Late.delay_seconds),
                func.min(Late.delay_seconds),
                func.max(Late.delay_seconds),
                func.max(Late.reported_at),
                func.array_agg(Late.delay_seconds)
            ).where(Late.stop_id == stop_id)

            result = await session.execute(stmt)
            cnt, avgd, mind, maxd, latest, all_delays = result.one()

            await engine.dispose()
            return AggregationResponse(
                key=stop_id,
                count=int(cnt),
                avg_delay=float(avgd) if avgd is not None else None,
                min_delay=int(mind) if mind is not None else None,
                max_delay=int(maxd) if maxd is not None else None,
                latest_reported_at=latest,
                all_delay_seconds=all_delays if all_delays is not None else None
            )
    except Exception as e:
        await engine.dispose()
        raise HTTPException(status_code=500, detail=str(e))
