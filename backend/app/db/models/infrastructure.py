from sqlalchemy import String, Integer, Float, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


class Shape(Base):
    """
    Represents a point in a vehicle's travel path.
    File: shapes.txt (Optional)
    Primary key: (shape_id, shape_pt_sequence)
    """
    __tablename__ = "shapes"

    shape_id: Mapped[str] = mapped_column(String, primary_key=True)
    shape_pt_sequence: Mapped[int] = mapped_column(Integer, primary_key=True)
    shape_pt_lat: Mapped[float] = mapped_column(Float, nullable=False)
    shape_pt_lon: Mapped[float] = mapped_column(Float, nullable=False)
    shape_dist_traveled: Mapped[float | None] = mapped_column(Float, nullable=True)


class Frequency(Base):
    """
    Represents a trip that operates on regular headways.
    File: frequencies.txt (Optional)
    Primary key: (trip_id, start_time)
    """
    __tablename__ = "frequencies"

    trip_id: Mapped[str] = mapped_column(
        String, ForeignKey("trips.trip_id"), primary_key=True
    )
    start_time: Mapped[str] = mapped_column(String, primary_key=True)
    end_time: Mapped[str] = mapped_column(String, nullable=False)
    headway_secs: Mapped[int] = mapped_column(Integer, nullable=False)
    # 0/None=frequency-based, 1=schedule-based
    exact_times: Mapped[int | None] = mapped_column(Integer, nullable=True)

    trip: Mapped["Trip"] = relationship("Trip", back_populates="frequencies")


class Transfer(Base):
    """
    Specifies transfer rules between stops/routes/trips.
    File: transfers.txt (Optional)
    Primary key: (from_stop_id, to_stop_id, from_trip_id, to_trip_id,
                  from_route_id, to_route_id)
    """
    __tablename__ = "transfers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    from_stop_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("stops.stop_id"), nullable=True
    )
    to_stop_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("stops.stop_id"), nullable=True
    )
    from_route_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("routes.route_id"), nullable=True
    )
    to_route_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("routes.route_id"), nullable=True
    )
    from_trip_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("trips.trip_id"), nullable=True
    )
    to_trip_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("trips.trip_id"), nullable=True
    )
    # 0/None=recommended, 1=timed, 2=min time required, 3=not possible,
    # 4=in-seat, 5=in-seat not allowed
    transfer_type: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    min_transfer_time: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Level(Base):
    """
    Describes a level within a station.
    File: levels.txt (Conditionally Required)
    Primary key: level_id
    """
    __tablename__ = "levels"

    level_id: Mapped[str] = mapped_column(String, primary_key=True)
    level_index: Mapped[float] = mapped_column(Float, nullable=False)
    level_name: Mapped[str | None] = mapped_column(String, nullable=True)

    stops: Mapped[list["Stop"]] = relationship("Stop", back_populates="level")


class Pathway(Base):
    """
    Describes a pathway connecting locations within a station.
    File: pathways.txt (Optional)
    Primary key: pathway_id
    """
    __tablename__ = "pathways"

    pathway_id: Mapped[str] = mapped_column(String, primary_key=True)
    from_stop_id: Mapped[str] = mapped_column(
        String, ForeignKey("stops.stop_id"), nullable=False
    )
    to_stop_id: Mapped[str] = mapped_column(
        String, ForeignKey("stops.stop_id"), nullable=False
    )
    # 1=walkway, 2=stairs, 3=moving sidewalk, 4=escalator, 5=elevator,
    # 6=fare gate, 7=exit gate
    pathway_mode: Mapped[int] = mapped_column(Integer, nullable=False)
    # 0=unidirectional, 1=bidirectional
    is_bidirectional: Mapped[int] = mapped_column(Integer, nullable=False)
    length: Mapped[float | None] = mapped_column(Float, nullable=True)
    traversal_time: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stair_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_slope: Mapped[float | None] = mapped_column(Float, nullable=True)
    min_width: Mapped[float | None] = mapped_column(Float, nullable=True)
    signposted_as: Mapped[str | None] = mapped_column(String, nullable=True)
    reversed_signposted_as: Mapped[str | None] = mapped_column(String, nullable=True)

    from_stop: Mapped["Stop"] = relationship(
        "Stop", back_populates="pathways_from", foreign_keys=[from_stop_id]
    )
    to_stop: Mapped["Stop"] = relationship(
        "Stop", back_populates="pathways_to", foreign_keys=[to_stop_id]
    )