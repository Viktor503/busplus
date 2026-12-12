from datetime import date, datetime, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..db.models.late import Late
from ..db.models.routes import Route
from ..db.models.stops import Stop
from ..db.models.trips import Trip
from ..db.models.user import User
from ..db.session import get_session
from ..dependencies import get_current_user
from ..observability import DELAY_REPORTS, REPORTED_DELAY

router = APIRouter(prefix="/delays", tags=["delays"])

# Planned times come from the GTFS timetable, which is local Budapest time.
FEED_TZ = ZoneInfo("Europe/Budapest")

# A bus may arrive early, so a negative delay is valid (-180 = 3 minutes
# early). Outside this window the report is almost certainly for the wrong
# departure (e.g. a later one, or one that already left long ago) and is
# refused. A city bus more than 20 minutes late is rare enough to distrust.
MAX_EARLY_SECONDS = 15 * 60
MAX_LATE_SECONDS = 20 * 60


def to_feed_local(dt: datetime) -> datetime:
    """Naive datetimes are taken as Budapest local; aware ones are converted."""
    if dt.tzinfo is not None:
        dt = dt.astimezone(FEED_TZ).replace(tzinfo=None)
    return dt


def now_feed_local() -> datetime:
    return datetime.now(FEED_TZ).replace(tzinfo=None)


class DelayReport(BaseModel):
    trip_id: str
    route_id: str
    stop_id: str
    planned_arrival: datetime


class DelayReportWithTime(DelayReport):
    current_time: datetime | None = None


class DelayResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trip_id: str
    route_id: str
    stop_id: str
    planned_arrival: datetime
    delay_seconds: int
    reported_at: datetime


class AggregationResponse(BaseModel):
    key: str
    count: int
    avg_delay: float | None
    min_delay: int | None
    max_delay: int | None
    all_delay_seconds: list[int] | None = None
    latest_reported_at: datetime | None


async def _store_report(session: AsyncSession, email: str, data: DelayReport, now: datetime) -> Late:
    user = (await session.execute(select(User).where(User.email == email))).scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    # Validate every reference up front: a bad id is the client's mistake (404),
    # not a foreign-key violation surfacing as a 500.
    trip = await session.get(Trip, data.trip_id)
    if trip is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    if trip.route_id != data.route_id or await session.get(Route, data.route_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Route not found for trip")
    if await session.get(Stop, data.stop_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stop not found")

    planned = to_feed_local(data.planned_arrival)
    delay_seconds = int((now - planned).total_seconds())
    if delay_seconds < -MAX_EARLY_SECONDS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Departure is more than {MAX_EARLY_SECONDS // 60} minutes away",
        )
    if delay_seconds > MAX_LATE_SECONDS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Departure was more than {MAX_LATE_SECONDS // 60} minutes ago",
        )
    report = Late(
        trip_id=trip.trip_id,
        route_id=data.route_id,
        stop_id=data.stop_id,
        planned_arrival=planned,
        delay_seconds=delay_seconds,
        user_id=user.id,
        reported_at=now,
    )
    session.add(report)
    await session.commit()
    await session.refresh(report)
    DELAY_REPORTS.inc()
    REPORTED_DELAY.observe(report.delay_seconds)
    return report


@router.post("/report", response_model=DelayResponse, status_code=status.HTTP_201_CREATED)
async def report_delay(
    delay_data: DelayReport,
    current_user: Annotated[dict, Depends(get_current_user)],
    session: AsyncSession = Depends(get_session),
):
    """Report that the bus arrives now: delay = now - planned arrival (both in
    Europe/Budapest local time). Negative = early, allowed up to 15 minutes.
    Authenticated users only."""
    return await _store_report(session, current_user["email"], delay_data, now_feed_local())


@router.post("/report-with-time", response_model=DelayResponse, status_code=status.HTTP_201_CREATED)
async def report_delay_with_time(
    delay_data: DelayReportWithTime,
    current_user: Annotated[dict, Depends(get_current_user)],
    session: AsyncSession = Depends(get_session),
):
    """Like /report but the client supplies "now". Disabled in production
    (ALLOW_BACKDATED_REPORTS=false): it exists for load generation and tests."""
    if not settings.allow_backdated_reports:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Disabled in this environment")
    now = to_feed_local(delay_data.current_time) if delay_data.current_time else now_feed_local()
    return await _store_report(session, current_user["email"], delay_data, now)


@router.get("/stop/{stop_id:path}", response_model=list[DelayResponse])
async def delays_at_stop(
    stop_id: str,
    route_ids: str = "",
    service_date: date | None = None,
    session: AsyncSession = Depends(get_session),
):
    """Delay reports for a stop whose planned time falls on `service_date`
    (default: today in Europe/Budapest), optionally limited to some routes.
    Used by the timetable to mark reported departures."""
    day = service_date or now_feed_local().date()
    start = datetime.combine(day, datetime.min.time())
    # GTFS service days can run past midnight (times like 25:10:00).
    end = start + timedelta(days=1, hours=6)
    stmt = select(Late).where(
        Late.stop_id == stop_id, Late.planned_arrival >= start, Late.planned_arrival < end
    )
    ids = [r for r in route_ids.split(",") if r]
    if ids:
        stmt = stmt.where(Late.route_id.in_(ids))
    result = await session.execute(stmt.order_by(Late.reported_at))
    return result.scalars().all()


async def _aggregate(session: AsyncSession, column, key: str) -> AggregationResponse:
    stmt = select(
        func.count(Late.id),
        func.avg(Late.delay_seconds),
        func.min(Late.delay_seconds),
        func.max(Late.delay_seconds),
        func.max(Late.reported_at),
        func.array_agg(Late.delay_seconds),
    ).where(column == key)
    cnt, avgd, mind, maxd, latest, all_delays = (await session.execute(stmt)).one()
    return AggregationResponse(
        key=key,
        count=int(cnt),
        avg_delay=float(avgd) if avgd is not None else None,
        min_delay=mind,
        max_delay=maxd,
        latest_reported_at=latest,
        all_delay_seconds=all_delays,
    )


@router.get("/aggregate/trip/{trip_id:path}", response_model=AggregationResponse)
async def aggregate_by_trip(trip_id: str, session: AsyncSession = Depends(get_session)):
    return await _aggregate(session, Late.trip_id, trip_id)


@router.get("/aggregate/route/{route_id:path}", response_model=AggregationResponse)
async def aggregate_by_route(route_id: str, session: AsyncSession = Depends(get_session)):
    return await _aggregate(session, Late.route_id, route_id)


@router.get("/aggregate/stop/{stop_id:path}", response_model=AggregationResponse)
async def aggregate_by_stop(stop_id: str, session: AsyncSession = Depends(get_session)):
    return await _aggregate(session, Late.stop_id, stop_id)
