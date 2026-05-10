from sqlalchemy import String, Integer, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from datetime import datetime
from .base import Base


class Late(Base):
    """
    Represents a delay report for a trip at a specific stop.
    """
    __tablename__ = "lates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[str] = mapped_column(
        String, ForeignKey("trips.trip_id"), nullable=False
    )
    route_id: Mapped[str] = mapped_column(
        String, ForeignKey("routes.route_id"), nullable=False
    )
    stop_id: Mapped[str] = mapped_column(
        String, ForeignKey("stops.stop_id"), nullable=False
    )
    planned_arrival: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    delay_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False
    )
    reported_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.utcnow
    )

    trip: Mapped["Trip"] = relationship("Trip")
    route: Mapped["Route"] = relationship("Route")
    stop: Mapped["Stop"] = relationship("Stop")
    user: Mapped["User"] = relationship("User")
