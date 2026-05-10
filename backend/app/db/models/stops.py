from sqlalchemy import String, Integer, Float, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


class Stop(Base):
    """
    Represents a stop, station, entrance/exit, generic node, or boarding area.
    File: stops.txt (Conditionally Required)
    Primary key: stop_id
    """
    __tablename__ = "stops"

    stop_id: Mapped[str] = mapped_column(String, primary_key=True)
    stop_code: Mapped[str | None] = mapped_column(String, nullable=True)
    stop_name: Mapped[str | None] = mapped_column(String, nullable=True)
    tts_stop_name: Mapped[str | None] = mapped_column(String, nullable=True)
    stop_desc: Mapped[str | None] = mapped_column(String, nullable=True)
    stop_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    stop_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    zone_id: Mapped[str | None] = mapped_column(String, nullable=True)
    stop_url: Mapped[str | None] = mapped_column(String, nullable=True)
    # 0/None=Stop, 1=Station, 2=Entrance/Exit, 3=Generic Node, 4=Boarding Area
    location_type: Mapped[int | None] = mapped_column(Integer, nullable=True, default=0)
    parent_station: Mapped[str | None] = mapped_column(
        String, ForeignKey("stops.stop_id"), nullable=True
    )
    stop_timezone: Mapped[str | None] = mapped_column(String, nullable=True)
    # 0/None=no info, 1=some accessible, 2=not accessible
    wheelchair_boarding: Mapped[int | None] = mapped_column(Integer, nullable=True)
    level_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("levels.level_id"), nullable=True
    )
    platform_code: Mapped[str | None] = mapped_column(String, nullable=True)
    # 0=via station pathways, 1=direct street access
    stop_access: Mapped[int | None] = mapped_column(Integer, nullable=True)

    children: Mapped[list["Stop"]] = relationship("Stop", back_populates="parent")
    parent: Mapped["Stop | None"] = relationship(
        "Stop", back_populates="children", remote_side="Stop.stop_id"
    )
    level: Mapped["Level | None"] = relationship("Level", back_populates="stops")
    stop_times: Mapped[list["StopTime"]] = relationship("StopTime", back_populates="stop")
    pathways_from: Mapped[list["Pathway"]] = relationship(
        "Pathway", back_populates="from_stop", foreign_keys="Pathway.from_stop_id"
    )
    pathways_to: Mapped[list["Pathway"]] = relationship(
        "Pathway", back_populates="to_stop", foreign_keys="Pathway.to_stop_id"
    )
