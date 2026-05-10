from sqlalchemy import String, Integer, Float, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


class Trip(Base):
    """
    Represents a trip along a route.
    File: trips.txt (Required)
    Primary key: trip_id
    """
    __tablename__ = "trips"

    trip_id: Mapped[str] = mapped_column(String, primary_key=True)
    route_id: Mapped[str] = mapped_column(
        String, ForeignKey("routes.route_id"), nullable=False
    )
    service_id: Mapped[str] = mapped_column(String, nullable=False)
    trip_headsign: Mapped[str | None] = mapped_column(String, nullable=True)
    trip_short_name: Mapped[str | None] = mapped_column(String, nullable=True)
    # 0=outbound, 1=inbound
    direction_id: Mapped[str | None] = mapped_column(String, nullable=True)
    block_id: Mapped[str | None] = mapped_column(String, nullable=True)
    # Not a FK — shape_id references multiple rows in shapes (one per point)
    shape_id: Mapped[str | None] = mapped_column(String, nullable=True)
    # 0/None=no info, 1=accessible, 2=not accessible
    wheelchair_accessible: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # 0/None=no info, 1=allowed, 2=not allowed
    bikes_allowed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cars_allowed: Mapped[int | None] = mapped_column(Integer, nullable=True)

    route: Mapped["Route"] = relationship("Route", back_populates="trips")
    stop_times: Mapped[list["StopTime"]] = relationship(
        "StopTime", back_populates="trip", order_by="StopTime.stop_sequence"
    )
    frequencies: Mapped[list["Frequency"]] = relationship("Frequency", back_populates="trip")


class StopTime(Base):
    """
    Represents a time that a vehicle arrives at and departs from a stop.
    File: stop_times.txt (Required)
    Primary key: (trip_id, stop_sequence)
    """
    __tablename__ = "stop_times"

    trip_id: Mapped[str] = mapped_column(
        String, ForeignKey("trips.trip_id"), primary_key=True
    )
    stop_sequence: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Stored as HH:MM:SS strings to support times >= 24:00:00
    arrival_time: Mapped[str | None] = mapped_column(String, nullable=True)
    departure_time: Mapped[str | None] = mapped_column(String, nullable=True)
    stop_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("stops.stop_id"), nullable=True
    )
    location_group_id: Mapped[str | None] = mapped_column(String, nullable=True)
    location_id: Mapped[str | None] = mapped_column(String, nullable=True)
    stop_headsign: Mapped[str | None] = mapped_column(String, nullable=True)
    start_pickup_drop_off_window: Mapped[str | None] = mapped_column(String, nullable=True)
    end_pickup_drop_off_window: Mapped[str | None] = mapped_column(String, nullable=True)
    # 0/None=scheduled, 1=no pickup, 2=phone agency, 3=coordinate with driver
    pickup_type: Mapped[int | None] = mapped_column(Integer, nullable=True)
    drop_off_type: Mapped[int | None] = mapped_column(Integer, nullable=True)
    continuous_pickup: Mapped[int | None] = mapped_column(Integer, nullable=True)
    continuous_drop_off: Mapped[int | None] = mapped_column(Integer, nullable=True)
    shape_dist_traveled: Mapped[float | None] = mapped_column(Float, nullable=True)
    # 0=approximate, 1=exact
    timepoint: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pickup_booking_rule_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("booking_rules.booking_rule_id"), nullable=True
    )
    drop_off_booking_rule_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("booking_rules.booking_rule_id"), nullable=True
    )

    trip: Mapped["Trip"] = relationship("Trip", back_populates="stop_times")
    stop: Mapped["Stop | None"] = relationship("Stop", back_populates="stop_times")